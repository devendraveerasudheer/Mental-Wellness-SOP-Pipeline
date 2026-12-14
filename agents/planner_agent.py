"""PlannerAgent: Designs chapter execution plans and assigns authoritative sources."""

from __future__ import annotations

import json
from typing import Any, Callable

from config import ChapterPlan, ChapterSpec, PipelineConfig, SourceRegistry
from prompts import load_prompt
from providers.base_provider import BaseProvider, LLMRequest

TraceCallback = Callable[[dict[str, Any]], None]


class PlannerAgent:
    """Assigns verified sources and defines operational controls per chapter."""

    role_name = "planner"

    def __init__(
        self,
        provider: BaseProvider,
        config: PipelineConfig,
        trace_fn: TraceCallback | None = None,
    ) -> None:
        self.provider = provider
        self.config = config
        self._trace_fn = trace_fn

    def plan_chapter(self, spec: ChapterSpec, registry: SourceRegistry) -> ChapterPlan:
        sources = registry.select_for_chapter(spec, self.config.jurisdiction)
        source_ids = [s.source_id for s in sources]
        extra_requirements = self.config.additional_requirements.strip()
        requirements_section = (
            f"\nAdditional user-provided SOP considerations:\n{extra_requirements}\n"
            if extra_requirements
            else ""
        )

        request = LLMRequest(
            system_prompt=load_prompt("planner_prompt.txt"),
            user_prompt=(
                f"Organization: {self.config.organization_name}\n"
                f"Jurisdiction: {self.config.jurisdiction}\n"
                f"Chapter {spec.number}: {spec.title}\n"
                f"Purpose: {spec.purpose}\n"
                f"Assigned Sources: {', '.join(source_ids)}\n"
                f"Target Roles: {', '.join(spec.target_roles)}"
                f"{requirements_section}"
            ),
            task_type="planner",
            chapter_id=spec.chapter_id,
            temperature=self.config.temperature,
            metadata={
                "chapter_id": spec.chapter_id,
                "jurisdiction": self.config.jurisdiction,
                "purpose": spec.purpose,
                "source_ids": source_ids,
            },
        )
        response = self.provider.generate(request)

        objective = spec.purpose
        controls = [
            f"Implement {spec.title} controls across {', '.join(spec.target_roles)}",
            "Enforce measurable response SLAs and clinical escalation triggers",
            "Ground all legal/clinical claims in verified [SRC:...] citations",
        ]
        try:
            parsed = json.loads(self._strip_json_fence(response.content))
            if isinstance(parsed, dict):
                objective = str(parsed.get("objective") or objective)
                raw_controls = parsed.get("key_operational_controls")
                if isinstance(raw_controls, list) and raw_controls:
                    controls = [str(item) for item in raw_controls]
        except json.JSONDecodeError:
            pass

        plan = ChapterPlan(
            chapter_id=spec.chapter_id,
            number=spec.number,
            title=spec.title,
            objective=objective,
            assigned_source_ids=source_ids,
            key_operational_controls=controls,
            required_sections=list(spec.required_sections),
            target_roles=list(spec.target_roles),
        )
        if self._trace_fn:
            self._trace_fn(
                {
                    "agent": self.role_name,
                    "event": "planned",
                    "chapter_id": spec.chapter_id,
                    "assigned_sources": source_ids,
                    "controls_count": len(controls),
                }
            )
        return plan

    @staticmethod
    def _strip_json_fence(text: str) -> str:
        stripped = text.strip()
        if stripped.startswith("```"):
            lines = stripped.splitlines()
            if len(lines) >= 3:
                return "\n".join(lines[1:-1]).strip()
        return stripped
