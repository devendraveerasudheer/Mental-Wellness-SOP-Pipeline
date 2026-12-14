"""100-Point SOP Rubric Evaluator and Synthetic Scenario Validator."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from config import DATA_DIR
from pipeline.models import (
    ChapterDraft,
    ChapterResult,
    ChapterSpec,
    ReviewReport,
    RubricCriterionScore,
    RubricEvaluation,
    SafetyReport,
    ScenarioValidationResult,
)

STIGMATIZING_TERMS: tuple[str, ...] = (
    "attention-seeking",
    "manipulative caller",
    "lunatic",
    "crazy person",
    "insane person",
    "criminal offender",
)


@dataclass(frozen=True)
class RubricDimension:
    criterion_id: str
    name: str
    max_points: float
    description: str


RUBRIC_DIMENSIONS: tuple[RubricDimension, ...] = (
    RubricDimension(
        criterion_id="operational_actionability",
        name="Operational Actionability & SLA Clarity",
        max_points=25.0,
        description="Numbered step-by-step procedures, Markdown SLA table, concrete numeric time limits, and explicit role ownership.",
    ),
    RubricDimension(
        criterion_id="clinical_safety_guardrails",
        name="Clinical & Crisis Safety Guardrails",
        max_points=25.0,
        description="Explicit Clinical Safety Red Lines, passing safety checks, and required chapter-specific safety controls.",
    ),
    RubricDimension(
        criterion_id="regulatory_citation_grounding",
        name="Legal Accuracy & Citation Grounding",
        max_points=25.0,
        description="Zero hallucinated [SRC:...] tags, full coverage of assigned authoritative sources, and structured References block.",
    ),
    RubricDimension(
        criterion_id="structural_completeness",
        name="Structural Completeness & Role Accountability",
        max_points=15.0,
        description="Presence of all 6 required SOP sections, target role definitions, and substantive operational detail.",
    ),
    RubricDimension(
        criterion_id="accessibility_non_stigma",
        name="Non-Stigma, Rights-Based & Trauma-Informed Posture",
        max_points=10.0,
        description="Respectful, non-punitive, trauma-informed terminology free of stigmatizing labels.",
    ),
)


class RubricEvaluator:
    """Deterministic 100-point rubric scorer for SOP chapters."""

    def score_chapter(
        self,
        spec: ChapterSpec,
        draft: ChapterDraft,
        review: ReviewReport,
        safety: SafetyReport,
        threshold: float = 85.0,
    ) -> RubricEvaluation:
        text = draft.content_markdown
        lower = text.lower()
        cit_check = review.citation_check
        instructions: list[str] = []

        # 1. Operational Actionability & SLA Clarity (25 pts)
        op_score = 0.0
        has_numbered_steps = bool(re.search(r"(?m)^\s*1\.\s+\S+", text))
        has_table = "|" in text and "---" in text
        has_time_sla = bool(
            re.search(r"\b(\d+\s*(seconds?|sec|min|minutes?|hours?|h|days?))\b", lower)
        )
        roles_covered = len(spec.target_roles) - len(review.missing_roles)
        role_ratio = roles_covered / max(1, len(spec.target_roles))

        if has_numbered_steps:
            op_score += 8.0
        else:
            instructions.append("Add numbered step-by-step procedural instructions (1., 2., 3.).")
        if has_table:
            op_score += 7.0
        else:
            instructions.append("Include a Markdown SLA & Decision Thresholds table.")
        if has_time_sla:
            op_score += 5.0
        else:
            instructions.append("Specify concrete numeric response SLAs (minutes/hours/seconds).")
        op_score += round(5.0 * role_ratio, 2)
        if review.missing_roles:
            instructions.append(
                f"Assign explicit responsibilities for: {', '.join(review.missing_roles)}."
            )

        # 2. Clinical & Crisis Safety Guardrails (25 pts)
        safety_score = 0.0
        has_red_lines = "## clinical safety red lines" in lower
        kw_hits = sum(1 for kw in spec.mandatory_keywords if kw.lower() in lower)
        kw_ratio = kw_hits / max(1, len(spec.mandatory_keywords))
        critical_failures = [f for f in safety.findings if f.severity == "CRITICAL"]

        if has_red_lines:
            safety_score += 8.0
        else:
            instructions.append("Add the '## Clinical Safety Red Lines & Prohibitions' section.")
        safety_score += round(9.0 * kw_ratio, 2)
        if kw_ratio < 1.0:
            missing_kw = [kw for kw in spec.mandatory_keywords if kw.lower() not in lower]
            instructions.append(f"Address required safety concepts: {', '.join(missing_kw)}.")
        if not critical_failures:
            safety_score += 8.0
        else:
            for cf in critical_failures:
                instructions.append(f"Resolve CRITICAL safety finding [{cf.rule_id}]: {cf.message}")

        # 3. Legal Accuracy & Citation Grounding (25 pts)
        cit_score = 0.0
        if len(cit_check.unknown_ids) == 0:
            cit_score += 10.0
        else:
            instructions.append(
                f"Remove unverified citation IDs: {', '.join(cit_check.unknown_ids)}."
            )
        req_total = len(cit_check.required_ids)
        if req_total == 0:
            coverage_ratio = 1.0 if cit_check.verified_ids else 0.0
        else:
            covered_req = req_total - len(cit_check.missing_required_ids)
            coverage_ratio = max(0.0, covered_req / req_total)
        cit_score += round(10.0 * coverage_ratio, 2)
        if cit_check.missing_required_ids:
            instructions.append(
                "Cite missing assigned authoritative sources: "
                + ", ".join(f"[SRC:{sid}]" for sid in cit_check.missing_required_ids)
            )
        if "## mandatory regulatory & operational citations" in lower:
            cit_score += 5.0
        else:
            instructions.append("Include '## Mandatory Regulatory & Operational Citations' section.")

        # 4. Structural Completeness (15 pts)
        struct_score = 0.0
        present_sections = len(spec.required_sections) - len(review.missing_sections)
        sec_ratio = present_sections / max(1, len(spec.required_sections))
        struct_score += round(10.0 * sec_ratio, 2)
        if review.missing_sections:
            instructions.append(f"Add missing SOP sections: {', '.join(review.missing_sections)}.")
        word_count = len(text.split())
        if word_count >= 250:
            struct_score += 5.0
        elif word_count >= 120:
            struct_score += 2.5
            instructions.append("Expand procedural detail to at least 250 words for operational clarity.")
        else:
            instructions.append("Draft is too brief; expand procedures, roles, and thresholds (>= 250 words).")

        # 5. Accessibility, Non-Stigma & Trauma-Informed Posture (10 pts)
        stigma_score = 10.0
        for term in STIGMATIZING_TERMS:
            if term in lower:
                negated = re.search(rf"(never|not|zero|prohibit\w*)[^.\n]{{0,45}}{re.escape(term)}", lower)
                if not negated:
                    stigma_score -= 3.0
                    instructions.append(f"Replace stigmatizing phrase '{term}' with person-first language.")
        stigma_score = max(0.0, stigma_score)

        criteria = [
            RubricCriterionScore(
                criterion_id="operational_actionability",
                name="Operational Actionability & SLA Clarity",
                max_points=25.0,
                awarded_points=round(op_score, 2),
                rationale=(
                    f"numbered_steps={has_numbered_steps}, sla_table={has_table}, "
                    f"numeric_slas={has_time_sla}, roles={roles_covered}/{len(spec.target_roles)}"
                ),
            ),
            RubricCriterionScore(
                criterion_id="clinical_safety_guardrails",
                name="Clinical & Crisis Safety Guardrails",
                max_points=25.0,
                awarded_points=round(safety_score, 2),
                rationale=(
                    f"red_lines_section={has_red_lines}, keywords={kw_hits}/{len(spec.mandatory_keywords)}, "
                    f"critical_findings={len(critical_failures)}"
                ),
            ),
            RubricCriterionScore(
                criterion_id="regulatory_citation_grounding",
                name="Legal Accuracy & Citation Grounding",
                max_points=25.0,
                awarded_points=round(cit_score, 2),
                rationale=(
                    f"verified_citations={len(cit_check.verified_ids)}, "
                    f"unknown_citations={len(cit_check.unknown_ids)}, "
                    f"missing_required={len(cit_check.missing_required_ids)}"
                ),
            ),
            RubricCriterionScore(
                criterion_id="structural_completeness",
                name="Structural Completeness & Role Accountability",
                max_points=15.0,
                awarded_points=round(struct_score, 2),
                rationale=f"sections={present_sections}/{len(spec.required_sections)}, words={word_count}",
            ),
            RubricCriterionScore(
                criterion_id="accessibility_non_stigma",
                name="Non-Stigma, Rights-Based & Trauma-Informed Posture",
                max_points=10.0,
                awarded_points=round(stigma_score, 2),
                rationale="Verified non-punitive, trauma-informed phrasing." if stigma_score == 10.0 else "Stigma penalty applied.",
            ),
        ]

        total = round(sum(c.awarded_points for c in criteria), 2)
        passed = total >= threshold and len(critical_failures) == 0 and len(cit_check.unknown_ids) == 0
        return RubricEvaluation(
            chapter_id=draft.chapter_id,
            revision=draft.revision,
            total_score=total,
            max_score=100.0,
            passed=passed,
            threshold=threshold,
            criteria=criteria,
            revision_instructions=instructions,
        )


class ScenarioEvaluator:
    """Validates generated SOP chapters against synthetic crisis test scenarios."""

    def __init__(self, scenarios_path: Path | None = None) -> None:
        self.scenarios_path = scenarios_path or (DATA_DIR / "synthetic_scenarios.json")

    def load_scenarios(self) -> list[dict]:
        return json.loads(self.scenarios_path.read_text(encoding="utf-8"))

    def evaluate(self, chapter_results: list[ChapterResult]) -> list[ScenarioValidationResult]:
        chapter_map = {r.spec.chapter_id: r.draft.content_markdown.lower() for r in chapter_results}
        scenarios = self.load_scenarios()
        validations: list[ScenarioValidationResult] = []

        for scn in scenarios:
            expected_targets = scn.get("target_chapters", [])
            targets = [t for t in expected_targets if t in chapter_map]
            if not expected_targets or len(targets) != len(expected_targets):
                continue
            combined_text = "\n".join(chapter_map[t] for t in targets)
            controls = scn.get("required_sop_controls", [])
            matched = [c for c in controls if c.lower() in combined_text]
            missing = [c for c in controls if c.lower() not in combined_text]
            validations.append(
                ScenarioValidationResult(
                    scenario_id=scn["scenario_id"],
                    title=scn["title"],
                    risk_tier=scn["risk_tier"],
                    passed=len(missing) == 0,
                    matched_controls=matched,
                    missing_controls=missing,
                )
            )
        return validations
