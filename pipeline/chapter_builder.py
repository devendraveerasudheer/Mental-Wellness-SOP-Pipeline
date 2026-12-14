"""Single-chapter closed-loop builder and SOP artifact publisher."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from config import PipelineConfig, SourceRegistry
from pipeline.evaluator import RubricEvaluator
from pipeline.models import (
    ChapterResult,
    ChapterSpec,
    PipelineResult,
    ScenarioValidationResult,
)

if TYPE_CHECKING:
    from agents import (
        DraftingAgent,
        PlannerAgent,
        ResearchAgent,
        ReviewAgent,
        SafetyAgent,
    )

TraceCallback = Callable[[dict[str, Any]], None]


class ChapterBuilder:
    """Executes Planner -> Research -> Drafting -> Review -> Safety -> Evaluator for one chapter."""

    def __init__(
        self,
        planner: PlannerAgent,
        researcher: ResearchAgent,
        drafter: DraftingAgent,
        reviewer: ReviewAgent,
        safety: SafetyAgent,
        evaluator: RubricEvaluator,
        registry: SourceRegistry,
        config: PipelineConfig,
        trace_fn: TraceCallback | None = None,
    ) -> None:
        self.planner = planner
        self.researcher = researcher
        self.drafter = drafter
        self.reviewer = reviewer
        self.safety = safety
        self.evaluator = evaluator
        self.registry = registry
        self.config = config
        self._trace_fn = trace_fn

    def build(self, spec: ChapterSpec) -> ChapterResult:
        plan = self.planner.plan_chapter(spec, self.registry)
        research = self.researcher.gather(plan, self.registry)

        revision_instructions: list[str] | None = None
        max_attempts = 1 + max(0, self.config.max_revisions)
        draft = None
        review_report = None
        safety_report = None
        evaluation = None
        attempts = 0

        for attempt in range(1, max_attempts + 1):
            attempts = attempt
            draft = self.drafter.draft_chapter(
                spec=spec,
                plan=plan,
                research=research,
                revision=attempt,
                revision_instructions=revision_instructions,
            )
            review_report = self.reviewer.review(
                spec=spec,
                draft=draft,
                required_source_ids=research.required_citation_ids,
            )
            safety_report = self.safety.audit(
                spec=spec,
                draft=draft,
                citation_check=review_report.citation_check,
            )
            evaluation = self.evaluator.score_chapter(
                spec=spec,
                draft=draft,
                review=review_report,
                safety=safety_report,
                threshold=self.config.pass_threshold,
            )

            if self._trace_fn:
                self._trace_fn(
                    {
                        "agent": "evaluator",
                        "event": "evaluated",
                        "chapter_id": spec.chapter_id,
                        "revision": attempt,
                        "total_score": evaluation.total_score,
                        "passed": evaluation.passed,
                    }
                )

            if evaluation.passed and safety_report.passed and review_report.passed:
                break

            feedback = list(evaluation.revision_instructions)
            for finding in safety_report.findings:
                if finding.severity == "CRITICAL":
                    feedback.append(f"[{finding.rule_id}] {finding.message}")
            revision_instructions = feedback or ["Improve completeness, SLA clarity, and citations."]
            if self._trace_fn:
                self._trace_fn(
                    {
                        "agent": "orchestrator",
                        "event": "revision_requested",
                        "chapter_id": spec.chapter_id,
                        "failed_revision": attempt,
                        "score": evaluation.total_score,
                        "feedback_count": len(revision_instructions),
                    }
                )

        assert draft is not None
        assert review_report is not None
        assert safety_report is not None
        assert evaluation is not None

        return ChapterResult(
            spec=spec,
            plan=plan,
            research=research,
            draft=draft,
            review=review_report,
            safety=safety_report,
            evaluation=evaluation,
            revisions_attempted=attempts,
        )


class SOPPublisher:
    """Writes compiled SOP manual, chapter files, verification ledgers, and trace logs."""

    def __init__(self, registry: SourceRegistry) -> None:
        self.registry = registry

    def publish(
        self,
        run_id: str,
        config: PipelineConfig,
        chapter_results: list[ChapterResult],
        scenario_results: list[ScenarioValidationResult],
        trace_events: list[dict[str, Any]],
    ) -> PipelineResult:
        out_dir = Path(config.output_dir)
        chapters_dir = out_dir / "chapters"
        chapters_dir.mkdir(parents=True, exist_ok=True)
        artifacts: dict[str, str] = {}

        for res in chapter_results:
            ch_path = chapters_dir / f"{res.spec.chapter_id}.md"
            ch_path.write_text(res.draft.content_markdown + "\n", encoding="utf-8")
            artifacts[f"chapter:{res.spec.chapter_id}"] = str(ch_path)

        overall_score = (
            round(
                sum(r.evaluation.total_score for r in chapter_results) / len(chapter_results),
                2,
            )
            if chapter_results
            else 0.0
        )
        chapters_passed = all(
            r.evaluation.passed and r.safety.passed and r.review.citation_check.is_valid
            for r in chapter_results
        )
        scenarios_passed = all(s.passed for s in scenario_results)
        overall_passed = chapters_passed and scenarios_passed

        master_path = out_dir / "SOP_MASTER.md"
        master_path.write_text(
            self._render_master_sop(
                run_id=run_id,
                config=config,
                chapter_results=chapter_results,
                overall_score=overall_score,
                overall_passed=overall_passed,
            ),
            encoding="utf-8",
        )
        artifacts["sop_master"] = str(master_path)

        citations_path = out_dir / "citations_verified.json"
        citations_path.write_text(
            json.dumps(self._build_citations_ledger(chapter_results), indent=2),
            encoding="utf-8",
        )
        artifacts["citations_verified"] = str(citations_path)

        eval_json_path = out_dir / "evaluation_report.json"
        eval_payload = {
            "run_id": run_id,
            "provider": config.provider,
            "jurisdiction": config.jurisdiction,
            "organization_name": config.organization_name,
            "pass_threshold": config.pass_threshold,
            "overall_score": overall_score,
            "overall_passed": overall_passed,
            "chapters": [
                {
                    "chapter_id": r.spec.chapter_id,
                    "title": r.spec.title,
                    "revisions_attempted": r.revisions_attempted,
                    "evaluation": r.evaluation.to_dict(),
                    "safety": r.safety.to_dict(),
                    "citation_check": r.review.citation_check.to_dict(),
                }
                for r in chapter_results
            ],
            "synthetic_scenarios": [s.to_dict() for s in scenario_results],
        }
        eval_json_path.write_text(json.dumps(eval_payload, indent=2), encoding="utf-8")
        artifacts["evaluation_report_json"] = str(eval_json_path)

        eval_md_path = out_dir / "evaluation_report.md"
        eval_md_path.write_text(
            self._render_evaluation_markdown(
                run_id=run_id,
                config=config,
                chapter_results=chapter_results,
                scenario_results=scenario_results,
                overall_score=overall_score,
                overall_passed=overall_passed,
            ),
            encoding="utf-8",
        )
        artifacts["evaluation_report_md"] = str(eval_md_path)

        trace_path = out_dir / "pipeline_trace.jsonl"
        trace_path.write_text(
            "\n".join(json.dumps(ev, sort_keys=True) for ev in trace_events) + "\n",
            encoding="utf-8",
        )
        artifacts["pipeline_trace"] = str(trace_path)

        return PipelineResult(
            run_id=run_id,
            provider=config.provider,
            jurisdiction=config.jurisdiction,
            organization_name=config.organization_name,
            overall_score=overall_score,
            passed=overall_passed,
            chapters=chapter_results,
            scenario_results=scenario_results,
            output_dir=str(out_dir),
            artifacts=artifacts,
        )

    def _build_citations_ledger(self, chapter_results: list[ChapterResult]) -> dict[str, Any]:
        used_ids: set[str] = set()
        per_chapter = []
        for res in chapter_results:
            used_ids.update(res.review.citation_check.verified_ids)
            per_chapter.append(res.review.citation_check.to_dict())

        catalog_entries = {}
        for sid in sorted(used_ids):
            rec = self.registry.get(sid)
            if rec is not None:
                catalog_entries[sid] = rec.to_dict()

        return {
            "total_unique_verified_sources": len(catalog_entries),
            "all_chapters_valid": all(r.review.citation_check.is_valid for r in chapter_results),
            "per_chapter": per_chapter,
            "verified_sources": catalog_entries,
        }

    def _render_master_sop(
        self,
        run_id: str,
        config: PipelineConfig,
        chapter_results: list[ChapterResult],
        overall_score: float,
        overall_passed: bool,
    ) -> str:
        status_badge = "APPROVED (PASS)" if overall_passed else "NEEDS REVIEW"
        toc = "\n".join(
            f"{res.spec.number}. [Chapter {res.spec.number}: {res.spec.title}](chapters/{res.spec.chapter_id}.md) "
            f"— Rubric: `{res.evaluation.total_score}/100` (Rev {res.revisions_attempted})"
            for res in chapter_results
        )
        body = "\n\n---\n\n".join(res.draft.content_markdown for res in chapter_results)

        used_ids: set[str] = set()
        for res in chapter_results:
            used_ids.update(res.review.citation_check.verified_ids)

        bib_lines = []
        for sid in sorted(used_ids):
            rec = self.registry.get(sid)
            if rec is not None:
                bib_lines.append(rec.format_citation_entry())

        return f"""# Mental Wellness Crisis Response Standard Operating Procedure (SOP)

| Document Control Field | Value |
| :--- | :--- |
| **Organization** | {config.organization_name} |
| **Jurisdiction Alignment** | `{config.jurisdiction}` |
| **Pipeline Run ID** | `{run_id}` |
| **LLM Provider** | `{config.provider}` |
| **Overall Quality Score** | **{overall_score}/100** |
| **Compliance & QA Gate** | **{status_badge}** |

## Table of Contents
{toc}

---

{body}

---

## Appendix A: Master Authoritative Source Ledger
All legal, regulatory, and clinical claims in this manual trace directly to the verified sources below:

{chr(10).join(bib_lines)}
"""

    def _render_evaluation_markdown(
        self,
        run_id: str,
        config: PipelineConfig,
        chapter_results: list[ChapterResult],
        scenario_results: list[ScenarioValidationResult],
        overall_score: float,
        overall_passed: bool,
    ) -> str:
        rows = "\n".join(
            f"| {r.spec.number}. {r.spec.title} | {r.revisions_attempted} | "
            f"**{r.evaluation.total_score}/100** | {'PASS' if r.safety.passed else 'FAIL'} | "
            f"{'VALID' if r.review.citation_check.is_valid else 'INVALID'} | "
            f"{'PASS' if r.evaluation.passed else 'FAIL'} |"
            for r in chapter_results
        )
        scn_rows = "\n".join(
            f"| {s.scenario_id} | {s.title} | {s.risk_tier} | {', '.join(s.matched_controls)} | "
            f"{'PASS' if s.passed else 'FAIL'} |"
            for s in scenario_results
        )

        details_blocks = []
        for res in chapter_results:
            c_rows = "\n".join(
                f"  - **{c.name}**: `{c.awarded_points}/{c.max_points}` ({c.rationale})"
                for c in res.evaluation.criteria
            )
            details_blocks.append(
                f"### Chapter {res.spec.number}: {res.spec.title}\n"
                f"- **Score:** {res.evaluation.total_score}/100 (Revisions: {res.revisions_attempted})\n"
                f"- **Safety Notes:** {res.safety.llm_review_notes}\n"
                f"{c_rows}"
            )

        return f"""# SOP Pipeline Rubric, Safety & Scenario Evaluation Report

- **Run ID:** `{run_id}`
- **Organization:** {config.organization_name}
- **Provider:** `{config.provider}`
- **Jurisdiction:** `{config.jurisdiction}`
- **Pass Threshold:** `{config.pass_threshold}/100`
- **Overall Average Score:** **{overall_score}/100**
- **Overall Status:** **{"PASS" if overall_passed else "FAIL"}**

## Chapter Scorecard Summary

| Chapter | Revisions | Score | Safety | Citations | Gate |
| :--- | :---: | :---: | :---: | :---: | :---: |
{rows}

## Synthetic Scenario Validation (`data/synthetic_scenarios.json`)

| ID | Scenario | Risk Tier | Verified Controls | Status |
| :--- | :--- | :---: | :--- | :---: |
{scn_rows}

## Detailed Criterion Breakdown

{chr(10).join(details_blocks)}
"""
