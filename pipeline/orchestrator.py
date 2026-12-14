"""Multi-agent SOP pipeline orchestrator."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from agents import (
    DraftingAgent,
    PlannerAgent,
    ResearchAgent,
    ReviewAgent,
    SafetyAgent,
)
from config import CHAPTER_SPECS, PipelineConfig, SourceRegistry
from pipeline.chapter_builder import ChapterBuilder, SOPPublisher
from pipeline.evaluator import RubricEvaluator, ScenarioEvaluator
from pipeline.models import ChapterResult, ChapterSpec, PipelineResult
from providers import BaseProvider, create_provider


class SOPOrchestrator:
    """Coordinates the 5-agent SOP generation, verification, scenario validation, and publishing workflow."""

    def __init__(
        self,
        config: PipelineConfig,
        provider: BaseProvider | None = None,
        registry: SourceRegistry | None = None,
    ) -> None:
        self.config = config
        self.registry = registry or SourceRegistry.load_default()
        self.provider = provider or create_provider(
            provider_name=config.provider,
            model_name=config.model_name,
            seed=config.seed,
            simulate_revision=config.simulate_revision,
        )
        self.trace_events: list[dict[str, Any]] = []

        self.planner = PlannerAgent(self.provider, config, trace_fn=self._record_trace)
        self.researcher = ResearchAgent(self.provider, config, trace_fn=self._record_trace)
        self.drafter = DraftingAgent(self.provider, config, trace_fn=self._record_trace)
        self.reviewer = ReviewAgent(self.provider, config, self.registry, trace_fn=self._record_trace)
        self.safety = SafetyAgent(self.provider, config, trace_fn=self._record_trace)
        self.evaluator = RubricEvaluator()
        self.scenario_evaluator = ScenarioEvaluator()
        self.builder = ChapterBuilder(
            planner=self.planner,
            researcher=self.researcher,
            drafter=self.drafter,
            reviewer=self.reviewer,
            safety=self.safety,
            evaluator=self.evaluator,
            registry=self.registry,
            config=config,
            trace_fn=self._record_trace,
        )
        self.publisher = SOPPublisher(self.registry)

    def _record_trace(self, event: dict[str, Any]) -> None:
        if self.config.provider == "mock":
            ts = f"step-{len(self.trace_events) + 1:03d}"
        else:
            ts = datetime.now(timezone.utc).isoformat()
        self.trace_events.append({"seq": len(self.trace_events) + 1, "timestamp": ts, **event})

    def _select_chapters(self) -> list[ChapterSpec]:
        if not self.config.chapter_filter:
            return list(CHAPTER_SPECS)
        wanted = {item.strip().lower() for item in self.config.chapter_filter}
        selected = [
            spec
            for spec in CHAPTER_SPECS
            if spec.chapter_id.lower() in wanted or str(spec.number) in wanted
        ]
        if not selected:
            raise ValueError(
                f"No chapters matched filter {self.config.chapter_filter!r}. "
                f"Available IDs: {[s.chapter_id for s in CHAPTER_SPECS]}"
            )
        return selected

    def _compute_run_id(self) -> str:
        if self.config.provider == "mock":
            fingerprint = json.dumps(
                {
                    "provider": self.config.provider,
                    "jurisdiction": self.config.jurisdiction,
                    "org": self.config.organization_name,
                    "seed": self.config.seed,
                    "simulate_revision": self.config.simulate_revision,
                    "chapters": self.config.chapter_filter or "all",
                },
                sort_keys=True,
            )
            return f"mock-{hashlib.sha256(fingerprint.encode('utf-8')).hexdigest()[:10]}"
        return datetime.now(timezone.utc).strftime("run-%Y%m%dT%H%M%SZ")

    def run(self) -> PipelineResult:
        self.trace_events = []
        run_id = self._compute_run_id()
        specs = self._select_chapters()

        self._record_trace(
            {
                "agent": "orchestrator",
                "event": "pipeline_started",
                "run_id": run_id,
                "provider": self.provider.provider_name,
                "jurisdiction": self.config.jurisdiction,
                "chapters": [s.chapter_id for s in specs],
            }
        )

        results: list[ChapterResult] = [self.builder.build(spec) for spec in specs]
        scenario_results = self.scenario_evaluator.evaluate(results)

        pipeline_result = self.publisher.publish(
            run_id=run_id,
            config=self.config,
            chapter_results=results,
            scenario_results=scenario_results,
            trace_events=self.trace_events,
        )
        self._record_trace(
            {
                "agent": "orchestrator",
                "event": "pipeline_completed",
                "run_id": run_id,
                "overall_score": pipeline_result.overall_score,
                "passed": pipeline_result.passed,
            }
        )
        trace_path = self.config.output_dir / "pipeline_trace.jsonl"
        trace_path.write_text(
            "\n".join(json.dumps(ev, sort_keys=True) for ev in self.trace_events) + "\n",
            encoding="utf-8",
        )
        return pipeline_result

