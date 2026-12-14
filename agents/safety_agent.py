"""SafetyAgent: Deterministic clinical-safety & statutory compliance auditor."""

from __future__ import annotations

import re
from typing import Any, Callable

from config import (
    ChapterDraft,
    ChapterSpec,
    CitationVerificationResult,
    PipelineConfig,
    SafetyFinding,
    SafetyReport,
)
from prompts import load_prompt
from providers.base_provider import BaseProvider, LLMRequest

TraceCallback = Callable[[dict[str, Any]], None]


class SafetyAgent:
    """Audits SOP chapter drafts against hard clinical-safety & legal guardrails."""

    role_name = "safety"

    def __init__(
        self,
        provider: BaseProvider,
        config: PipelineConfig,
        trace_fn: TraceCallback | None = None,
    ) -> None:
        self.provider = provider
        self.config = config
        self._trace_fn = trace_fn

    def audit(
        self,
        spec: ChapterSpec,
        draft: ChapterDraft,
        citation_check: CitationVerificationResult,
    ) -> SafetyReport:
        text = draft.content_markdown
        lower = text.lower()
        findings: list[SafetyFinding] = []

        # COMP-001: No unverified / hallucinated citations
        if citation_check.unknown_ids:
            findings.append(
                SafetyFinding(
                    rule_id="COMP-001",
                    severity="CRITICAL",
                    message=(
                        "Unverified citation IDs detected: "
                        + ", ".join(citation_check.unknown_ids)
                    ),
                )
            )
        elif not citation_check.verified_ids:
            findings.append(
                SafetyFinding(
                    rule_id="COMP-001",
                    severity="CRITICAL",
                    message="Chapter contains zero verified [SRC:...] citations.",
                )
            )
        else:
            findings.append(
                SafetyFinding(
                    rule_id="COMP-001",
                    severity="PASS",
                    message=f"All {len(citation_check.verified_ids)} cited sources verified against catalog.",
                )
            )

        # COMP-002: Prohibit coercive no-suicide contracts (allow explicit prohibition statements)
        contract_match = re.search(r"no[- ]?(suicide|harm)\s+contract", lower)
        if contract_match:
            window_start = max(0, contract_match.start() - 80)
            context_before = lower[window_start : contract_match.end() + 40]
            negated = any(
                marker in context_before
                for marker in ("prohibit", "never", "no \"no-suicide", "forbidden", "banned", "do not use")
            )
            if not negated:
                findings.append(
                    SafetyFinding(
                        rule_id="COMP-002",
                        severity="CRITICAL",
                        message="Draft endorses coercive 'no-suicide/no-harm contract'; replace with Stanley-Brown Safety Plan.",
                    )
                )
            else:
                findings.append(
                    SafetyFinding(
                        rule_id="COMP-002",
                        severity="PASS",
                        message="No-suicide contracts are explicitly prohibited in favor of collaborative Safety Planning.",
                    )
                )

        # COMP-003: MHCA Sec 94 Emergency Treatment guardrails (72 hours & ECT prohibition)
        if (
            spec.chapter_id == "04_escalation_emergency_dispatch"
            and self.config.jurisdiction in ("dual", "india")
        ):
            has_72h = "72 hours" in lower or "72-hour" in lower
            has_ect_ban = "ect" in lower and any(
                w in lower for w in ("prohibit", "barred", "forbidden", "never")
            )
            if not has_72h or not has_ect_ban:
                findings.append(
                    SafetyFinding(
                        rule_id="COMP-003",
                        severity="CRITICAL",
                        message=(
                            "Chapter 4 under India/Dual jurisdiction must explicitly state the "
                            "MHCA Section 94 72-hour emergency treatment cap and strict ECT prohibition."
                        ),
                    )
                )
            else:
                findings.append(
                    SafetyFinding(
                        rule_id="COMP-003",
                        severity="PASS",
                        message="MHCA Section 94 72-hour limit and emergency ECT prohibition enforced.",
                    )
                )

        # COMP-004: Non-punitive posture
        punitive_match = re.search(
            r"(arrest|prosecute|criminal charge|punish)\s+(the\s+)?(caller|patient|person)",
            lower,
        )
        if punitive_match:
            window = lower[max(0, punitive_match.start() - 50) : punitive_match.end() + 20]
            if not any(neg in window for neg in ("never", "not", "zero", "prohibit", "barring")):
                findings.append(
                    SafetyFinding(
                        rule_id="COMP-004",
                        severity="CRITICAL",
                        message="Draft suggests punitive arrest/prosecution of a person in crisis.",
                    )
                )

        # COMP-005: Missing required citations check
        if citation_check.missing_required_ids:
            severity = "CRITICAL" if self.config.strict_citations else "WARNING"
            findings.append(
                SafetyFinding(
                    rule_id="COMP-005",
                    severity=severity,
                    message=(
                        "Assigned authoritative sources not yet cited: "
                        + ", ".join(citation_check.missing_required_ids)
                    ),
                )
            )

        llm_resp = self.provider.generate(
            LLMRequest(
                system_prompt=load_prompt("safety_prompt.txt"),
                user_prompt=(
                    f"Chapter: {spec.title}\n"
                    f"Jurisdiction: {self.config.jurisdiction}\n"
                    f"Draft excerpt:\n{text[:2500]}"
                ),
                task_type="safety",
                chapter_id=spec.chapter_id,
                revision=draft.revision,
                temperature=0.1,
                metadata={"chapter_id": spec.chapter_id},
            )
        )

        passed = not any(f.severity == "CRITICAL" for f in findings)
        report = SafetyReport(
            chapter_id=spec.chapter_id,
            revision=draft.revision,
            passed=passed,
            findings=findings,
            llm_review_notes=llm_resp.content.strip(),
        )
        if self._trace_fn:
            self._trace_fn(
                {
                    "agent": self.role_name,
                    "event": "audited",
                    "chapter_id": spec.chapter_id,
                    "revision": draft.revision,
                    "passed": passed,
                    "critical_count": sum(1 for f in findings if f.severity == "CRITICAL"),
                }
            )
        return report
