"""ReviewAgent: Editorial completeness & citation grounding verifier."""

from __future__ import annotations

import re
from typing import Any, Callable

from config import (
    ChapterDraft,
    ChapterSpec,
    CitationVerificationResult,
    PipelineConfig,
    ReviewReport,
    SourceRegistry,
)
from prompts import load_prompt
from providers.base_provider import BaseProvider, LLMRequest

SRC_TAG_PATTERN = re.compile(r"\[SRC:([A-Za-z0-9_-]+)\]")
TraceCallback = Callable[[dict[str, Any]], None]


class CitationVerifier:
    """Validates inline [SRC:ID] tags in SOP drafts against verified sources."""

    def __init__(self, registry: SourceRegistry) -> None:
        self.registry = registry

    def extract_cited_ids(self, markdown_text: str) -> list[str]:
        seen: dict[str, None] = {}
        for match in SRC_TAG_PATTERN.finditer(markdown_text):
            seen.setdefault(match.group(1), None)
        return list(seen.keys())

    def verify(
        self,
        chapter_id: str,
        markdown_text: str,
        required_source_ids: list[str],
    ) -> CitationVerificationResult:
        cited = self.extract_cited_ids(markdown_text)
        verified = [sid for sid in cited if self.registry.exists(sid)]
        unknown = [sid for sid in cited if not self.registry.exists(sid)]
        missing_required = [sid for sid in required_source_ids if sid not in verified]
        is_valid = len(unknown) == 0 and len(verified) > 0 and len(missing_required) == 0
        return CitationVerificationResult(
            chapter_id=chapter_id,
            required_ids=list(required_source_ids),
            cited_ids=cited,
            verified_ids=verified,
            unknown_ids=unknown,
            missing_required_ids=missing_required,
            is_valid=is_valid,
        )


class ReviewAgent:
    """Checks structural completeness, role coverage, and citation grounding."""

    role_name = "review"

    def __init__(
        self,
        provider: BaseProvider,
        config: PipelineConfig,
        registry: SourceRegistry,
        trace_fn: TraceCallback | None = None,
    ) -> None:
        self.provider = provider
        self.config = config
        self.verifier = CitationVerifier(registry)
        self._trace_fn = trace_fn

    def review(
        self,
        spec: ChapterSpec,
        draft: ChapterDraft,
        required_source_ids: list[str],
    ) -> ReviewReport:
        lower = draft.content_markdown.lower()
        cit_check = self.verifier.verify(
            chapter_id=spec.chapter_id,
            markdown_text=draft.content_markdown,
            required_source_ids=required_source_ids,
        )
        missing_sections = [
            sec for sec in spec.required_sections if f"## {sec.lower()}" not in lower
        ]
        missing_roles = [r for r in spec.target_roles if r.lower() not in lower]

        llm_resp = self.provider.generate(
            LLMRequest(
                system_prompt=load_prompt("review_prompt.txt"),
                user_prompt=(
                    f"Chapter {spec.number}: {spec.title} (Rev {draft.revision})\n"
                    f"Missing sections: {missing_sections}\n"
                    f"Missing roles: {missing_roles}\n"
                    f"Citation valid: {cit_check.is_valid}\n"
                    f"Draft excerpt:\n{draft.content_markdown[:2000]}"
                ),
                task_type="review",
                chapter_id=spec.chapter_id,
                revision=draft.revision,
                temperature=0.1,
                metadata={"chapter_id": spec.chapter_id},
            )
        )

        passed = cit_check.is_valid and not missing_sections
        report = ReviewReport(
            chapter_id=spec.chapter_id,
            revision=draft.revision,
            passed=passed,
            citation_check=cit_check,
            missing_sections=missing_sections,
            missing_roles=missing_roles,
            review_notes=llm_resp.content.strip(),
        )
        if self._trace_fn:
            self._trace_fn(
                {
                    "agent": self.role_name,
                    "event": "reviewed",
                    "chapter_id": spec.chapter_id,
                    "revision": draft.revision,
                    "passed": passed,
                    "unknown_citations": len(cit_check.unknown_ids),
                    "missing_sections": len(missing_sections),
                }
            )
        return report
