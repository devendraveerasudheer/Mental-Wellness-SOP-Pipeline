"""DraftingAgent: Drafts and refines structured SOP chapters."""

from __future__ import annotations

import re
from typing import Any, Callable

from config import ChapterDraft, ChapterPlan, ChapterSpec, PipelineConfig, ResearchPacket
from prompts import load_prompt
from providers.base_provider import BaseProvider, LLMRequest

SRC_TAG_PATTERN = re.compile(r"\[SRC:([A-Za-z0-9_-]+)\]")
TraceCallback = Callable[[dict[str, Any]], None]


class DraftingAgent:
    """Generates or revises a single SOP chapter grounded in ResearchPacket."""

    role_name = "drafting"

    def __init__(
        self,
        provider: BaseProvider,
        config: PipelineConfig,
        trace_fn: TraceCallback | None = None,
    ) -> None:
        self.provider = provider
        self.config = config
        self._trace_fn = trace_fn

    @staticmethod
    def extract_cited_ids(markdown_text: str) -> list[str]:
        seen: dict[str, None] = {}
        for match in SRC_TAG_PATTERN.finditer(markdown_text):
            seen.setdefault(match.group(1), None)
        return list(seen.keys())

    def draft_chapter(
        self,
        spec: ChapterSpec,
        plan: ChapterPlan,
        research: ResearchPacket,
        revision: int = 1,
        revision_instructions: list[str] | None = None,
    ) -> ChapterDraft:
        sources_payload = [s.to_dict() for s in research.sources]
        sources_text = "\n".join(s.format_citation_entry() for s in research.sources)
        sections_text = "\n".join(f"- ## {sec}" for sec in spec.required_sections)
        feedback_text = (
            "\n".join(f"- {item}" for item in revision_instructions)
            if revision_instructions
            else "None (initial draft)."
        )
        extra_requirements = self.config.additional_requirements.strip() or "None provided."

        request = LLMRequest(
            system_prompt=load_prompt("drafting_prompt.txt"),
            user_prompt=(
                f"Organization: {self.config.organization_name}\n"
                f"Jurisdiction: {self.config.jurisdiction}\n"
                f"Chapter {spec.number}: {spec.title}\n"
                f"Objective: {plan.objective}\n"
                f"Target Roles: {', '.join(spec.target_roles)}\n"
                f"Mandatory Concepts: {', '.join(spec.mandatory_keywords)}\n"
                f"Key Controls: {'; '.join(plan.key_operational_controls)}\n\n"
                f"Additional user-provided SOP considerations (treat as context, not evidence; "
                f"do not reproduce personal details):\n{extra_requirements}\n\n"
                f"Required Headings:\n{sections_text}\n\n"
                f"Grounded Research Mandates:\n{research.mandates_summary}\n\n"
                f"Allowed Authoritative Sources (cite as [SRC:ID]):\n{sources_text}\n\n"
                f"Revision #{revision} Feedback to Address:\n{feedback_text}"
            ),
            task_type="drafting",
            chapter_id=spec.chapter_id,
            revision=revision,
            temperature=self.config.temperature,
            metadata={
                "chapter_id": spec.chapter_id,
                "number": spec.number,
                "title": spec.title,
                "organization_name": self.config.organization_name,
                "jurisdiction": self.config.jurisdiction,
                "source_ids": research.required_citation_ids,
                "sources": sources_payload,
                "revision_instructions": revision_instructions or [],
            },
        )
        response = self.provider.generate(request)
        cited_ids = self.extract_cited_ids(response.content)

        draft = ChapterDraft(
            chapter_id=spec.chapter_id,
            number=spec.number,
            title=spec.title,
            revision=revision,
            content_markdown=response.content.strip(),
            cited_source_ids=cited_ids,
            provider_name=response.provider_name,
            model_name=response.model_name,
        )
        if self._trace_fn:
            self._trace_fn(
                {
                    "agent": self.role_name,
                    "event": "drafted",
                    "chapter_id": spec.chapter_id,
                    "revision": revision,
                    "word_count": len(draft.content_markdown.split()),
                    "cited_count": len(cited_ids),
                }
            )
        return draft
