"""Configuration, typed data models, SOP chapter specs, and Authoritative Source Registry."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Literal

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"

Jurisdiction = Literal["dual", "india", "us"]
ProviderName = Literal["mock", "gemini"]


@dataclass(frozen=True)
class SourceRecord:
    """An authoritative legal, regulatory, or clinical reference."""

    source_id: str
    identity: str
    publisher: str
    date: str
    provision: str
    url: str
    jurisdiction: str
    category: str
    summary: str
    operational_mandate: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def format_citation_entry(self) -> str:
        return (
            f"- **[{self.source_id}]** {self.identity}. "
            f"Date: `{self.date}`. Provision/Location: *{self.provision}*. "
            f"URL: {self.url}"
        )


@dataclass(frozen=True)
class ChapterSpec:
    """Blueprint specification for an SOP chapter."""

    chapter_id: str
    number: int
    title: str
    purpose: str
    required_sections: tuple[str, ...]
    applicable_categories: tuple[str, ...]
    target_roles: tuple[str, ...]
    mandatory_keywords: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ChapterPlan:
    """Output of PlannerAgent for a single chapter."""

    chapter_id: str
    number: int
    title: str
    objective: str
    assigned_source_ids: list[str]
    key_operational_controls: list[str]
    required_sections: list[str]
    target_roles: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ResearchPacket:
    """Output of ResearchAgent containing grounded mandates and citations."""

    chapter_id: str
    sources: list[SourceRecord]
    mandates_summary: str
    required_citation_ids: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "chapter_id": self.chapter_id,
            "sources": [s.to_dict() for s in self.sources],
            "mandates_summary": self.mandates_summary,
            "required_citation_ids": self.required_citation_ids,
        }


@dataclass
class ChapterDraft:
    """Output of DraftingAgent for a chapter at a specific revision."""

    chapter_id: str
    number: int
    title: str
    revision: int
    content_markdown: str
    cited_source_ids: list[str]
    provider_name: str
    model_name: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CitationVerificationResult:
    """Result of verifying [SRC:...] tags against the Authoritative Source Registry."""

    chapter_id: str
    required_ids: list[str]
    cited_ids: list[str]
    verified_ids: list[str]
    unknown_ids: list[str]
    missing_required_ids: list[str]
    is_valid: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ReviewReport:
    """Output of ReviewAgent covering editorial structure and citation verification."""

    chapter_id: str
    revision: int
    passed: bool
    citation_check: CitationVerificationResult
    missing_sections: list[str]
    missing_roles: list[str]
    review_notes: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "chapter_id": self.chapter_id,
            "revision": self.revision,
            "passed": self.passed,
            "citation_check": self.citation_check.to_dict(),
            "missing_sections": self.missing_sections,
            "missing_roles": self.missing_roles,
            "review_notes": self.review_notes,
        }


@dataclass
class SafetyFinding:
    """Single clinical safety or legal compliance check result."""

    rule_id: str
    severity: str  # "PASS", "WARNING", "CRITICAL"
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SafetyReport:
    """Output of SafetyAgent."""

    chapter_id: str
    revision: int
    passed: bool
    findings: list[SafetyFinding]
    llm_review_notes: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "chapter_id": self.chapter_id,
            "revision": self.revision,
            "passed": self.passed,
            "findings": [f.to_dict() for f in self.findings],
            "llm_review_notes": self.llm_review_notes,
        }


@dataclass
class RubricCriterionScore:
    """Score for a single rubric dimension."""

    criterion_id: str
    name: str
    max_points: float
    awarded_points: float
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RubricEvaluation:
    """Output of RubricEvaluator for a chapter revision."""

    chapter_id: str
    revision: int
    total_score: float
    max_score: float
    passed: bool
    threshold: float
    criteria: list[RubricCriterionScore]
    revision_instructions: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "chapter_id": self.chapter_id,
            "revision": self.revision,
            "total_score": round(self.total_score, 2),
            "max_score": round(self.max_score, 2),
            "passed": self.passed,
            "threshold": self.threshold,
            "criteria": [c.to_dict() for c in self.criteria],
            "revision_instructions": self.revision_instructions,
        }


@dataclass
class ScenarioValidationResult:
    """Result of validating a synthetic crisis scenario against generated SOP chapters."""

    scenario_id: str
    title: str
    risk_tier: str
    passed: bool
    matched_controls: list[str]
    missing_controls: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ChapterResult:
    """Complete execution bundle for a single chapter."""

    spec: ChapterSpec
    plan: ChapterPlan
    research: ResearchPacket
    draft: ChapterDraft
    review: ReviewReport
    safety: SafetyReport
    evaluation: RubricEvaluation
    revisions_attempted: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "spec": self.spec.to_dict(),
            "plan": self.plan.to_dict(),
            "research": self.research.to_dict(),
            "draft": self.draft.to_dict(),
            "review": self.review.to_dict(),
            "safety": self.safety.to_dict(),
            "evaluation": self.evaluation.to_dict(),
            "revisions_attempted": self.revisions_attempted,
        }


@dataclass
class PipelineResult:
    """Top-level run summary and output artifact manifest."""

    run_id: str
    provider: str
    jurisdiction: str
    organization_name: str
    overall_score: float
    passed: bool
    chapters: list[ChapterResult]
    scenario_results: list[ScenarioValidationResult]
    output_dir: str
    artifacts: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "provider": self.provider,
            "jurisdiction": self.jurisdiction,
            "organization_name": self.organization_name,
            "overall_score": round(self.overall_score, 2),
            "passed": self.passed,
            "chapters": [c.to_dict() for c in self.chapters],
            "scenario_results": [s.to_dict() for s in self.scenario_results],
            "output_dir": self.output_dir,
            "artifacts": self.artifacts,
        }


REQUIRED_SOP_SECTIONS: tuple[str, ...] = (
    "Purpose & Scope",
    "Roles & Responsibilities",
    "Step-by-Step Procedure",
    "Service-Level Agreements (SLAs) & Decision Thresholds",
    "Clinical Safety Red Lines & Prohibitions",
    "Mandatory Regulatory & Operational Citations",
)

CHAPTER_SPECS: tuple[ChapterSpec, ...] = (
    ChapterSpec(
        chapter_id="01_scope_governance",
        number=1,
        title="Scope, Governance, Authority & Legal Mandate",
        purpose=(
            "Define organizational authority, rights-based non-punitive crisis philosophy, "
            "decriminalization of suicide attempts, and statutory governance alignment."
        ),
        required_sections=REQUIRED_SOP_SECTIONS,
        applicable_categories=("statutory", "governance", "helpline"),
        target_roles=("Crisis Operations Director", "Clinical Supervisor", "Shift Lead"),
        mandatory_keywords=("non-punitive", "severe stress", "rights-based", "24/7"),
    ),
    ChapterSpec(
        chapter_id="02_triage_risk_stratification",
        number=2,
        title="Rapid Intake, Triage & Risk Stratification",
        purpose=(
            "Standardize first-contact screening, Columbia-Suicide Severity Rating Scale (C-SSRS) "
            "structured risk stratification, and immediate acuity routing within strict SLAs."
        ),
        required_sections=REQUIRED_SOP_SECTIONS,
        applicable_categories=("clinical_assessment", "helpline", "crisis_continuum"),
        target_roles=("Tier-1 Crisis Responder", "Triage Nurse", "Clinical Supervisor"),
        mandatory_keywords=("C-SSRS", "Low", "Moderate", "High", "Imminent"),
    ),
    ChapterSpec(
        chapter_id="03_deescalation_safety_planning",
        number=3,
        title="Crisis De-escalation & Collaborative Safety Planning",
        purpose=(
            "Establish trauma-informed verbal de-escalation protocols, six-step Stanley-Brown "
            "Safety Planning Intervention (SPI), and collaborative lethal means counseling."
        ),
        required_sections=REQUIRED_SOP_SECTIONS,
        applicable_categories=("clinical_intervention", "suicide_prevention"),
        target_roles=("Tier-1 Crisis Responder", "Peer Support Specialist", "Tier-2 Clinician"),
        mandatory_keywords=("de-escalation", "Safety Planning", "lethal means", "coping"),
    ),
    ChapterSpec(
        chapter_id="04_escalation_emergency_dispatch",
        number=4,
        title="Escalation Matrix, Mobile Crisis & Emergency Dispatch",
        purpose=(
            "Govern tiered escalation to Tele-MANAS specialists, 988/Mobile Crisis Teams, "
            "and emergency medical services, including statutory 72-hour limits and prohibitions."
        ),
        required_sections=REQUIRED_SOP_SECTIONS,
        applicable_categories=("emergency_treatment", "helpline", "crisis_continuum"),
        target_roles=("Shift Lead", "Tier-2 Psychiatrist", "Mobile Crisis Team", "Dispatch Coordinator"),
        mandatory_keywords=("72 hours", "ECT", "Mobile Crisis", "least-restrictive"),
    ),
    ChapterSpec(
        chapter_id="05_confidentiality_consent_duty_to_warn",
        number=5,
        title="Confidentiality, Informed Consent & Imminent-Harm Exceptions",
        purpose=(
            "Protect caller/patient privacy under statutory confidentiality rules while defining "
            "narrow, auditable disclosure thresholds for serious and imminent threats."
        ),
        required_sections=REQUIRED_SOP_SECTIONS,
        applicable_categories=("privacy", "statutory"),
        target_roles=("Privacy Officer", "Clinical Supervisor", "Tier-1 Crisis Responder"),
        mandatory_keywords=("confidentiality", "minimum necessary", "imminent", "consent"),
    ),
    ChapterSpec(
        chapter_id="06_vulnerable_populations_cultural_safety",
        number=6,
        title="Vulnerable Populations, Minors & Non-Discrimination",
        purpose=(
            "Ensure parity of care, multilingual accessibility, adolescent life-skills alignment, "
            "and protection against stigma or coercive practices for high-risk groups."
        ),
        required_sections=REQUIRED_SOP_SECTIONS,
        applicable_categories=("equality", "suicide_prevention", "helpline"),
        target_roles=("Tier-1 Crisis Responder", "Youth Specialist", "Language Coordinator"),
        mandatory_keywords=("non-discrimination", "equality", "adolescent", "multilingual"),
    ),
    ChapterSpec(
        chapter_id="07_post_crisis_followup_continuity",
        number=7,
        title="Post-Crisis Warm Handoff, Follow-Up & Continuity of Care",
        purpose=(
            "Mandate structured 24-hour and 72-hour post-crisis follow-up contacts, warm handoffs "
            "to outpatient/DMHP/community clinics, and responsible communication protocols."
        ),
        required_sections=REQUIRED_SOP_SECTIONS,
        applicable_categories=("suicide_prevention", "crisis_continuum", "helpline"),
        target_roles=("Care Navigator", "Tier-2 Clinician", "DMHP Liaison"),
        mandatory_keywords=("warm handoff", "24 hours", "72 hours", "follow-up"),
    ),
    ChapterSpec(
        chapter_id="08_responder_welfare_qa_audit",
        number=8,
        title="Responder Psychological Safety, Documentation & QA Audit",
        purpose=(
            "Standardize shift debriefing, secondary trauma mitigation, immutable incident logging, "
            "and monthly QA calibration against clinical safety and statutory compliance metrics."
        ),
        required_sections=REQUIRED_SOP_SECTIONS,
        applicable_categories=("clinical_assessment", "privacy", "crisis_continuum"),
        target_roles=("Quality Assurance Lead", "Clinical Supervisor", "Operations Manager"),
        mandatory_keywords=("debrief", "audit", "incident", "burnout"),
    ),
)


@dataclass
class PipelineConfig:
    """Runtime configuration for SOP pipeline execution."""

    provider: ProviderName = "mock"
    jurisdiction: Jurisdiction = "dual"
    organization_name: str = "Asha Kiran Behavioral Health Crisis Network"
    additional_requirements: str = ""
    output_dir: Path = field(default_factory=lambda: ROOT_DIR / "output")
    pass_threshold: float = 85.0
    max_revisions: int = 2
    chapter_filter: list[str] | None = None
    simulate_revision: bool = False
    seed: int = 42
    model_name: str | None = None
    temperature: float = 0.2
    strict_citations: bool = True


class SourceRegistry:
    """In-memory index over verified legal, regulatory, and clinical sources."""

    def __init__(self, records: Iterable[SourceRecord]) -> None:
        self._records: dict[str, SourceRecord] = {r.source_id: r for r in records}

    @classmethod
    def load_default(cls) -> SourceRegistry:
        return cls.load_from_file(DATA_DIR / "sources_catalog.json")

    @classmethod
    def load_from_file(cls, path: Path) -> SourceRegistry:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls([SourceRecord(**item) for item in raw])

    def all_sources(self) -> list[SourceRecord]:
        return list(self._records.values())

    def get(self, source_id: str) -> SourceRecord | None:
        return self._records.get(source_id)

    def exists(self, source_id: str) -> bool:
        return source_id in self._records

    def filter_by_jurisdiction(self, jurisdiction: str) -> list[SourceRecord]:
        j_norm = jurisdiction.strip().lower()
        if j_norm == "dual":
            return self.all_sources()
        allowed = {"global"}
        if j_norm == "india":
            allowed.add("india")
        elif j_norm == "us":
            allowed.add("us")
        else:
            raise ValueError(f"Unsupported jurisdiction: {jurisdiction!r}")
        return [s for s in self._records.values() if s.jurisdiction.lower() in allowed]

    def select_for_chapter(self, spec: ChapterSpec, jurisdiction: str) -> list[SourceRecord]:
        candidates = self.filter_by_jurisdiction(jurisdiction)
        matched = [s for s in candidates if s.category in spec.applicable_categories]
        return matched if matched else candidates[:3]
