"""ResearchAgent: Retrieves and synthesizes verified regulatory & clinical mandates."""

from __future__ import annotations

from typing import Any, Callable

from config import ChapterPlan, PipelineConfig, ResearchPacket, SourceRecord, SourceRegistry
from prompts import load_prompt
from providers.base_provider import BaseProvider, LLMRequest

TraceCallback = Callable[[dict[str, Any]], None]


class ResearchAgent:
    """Constructs a grounded ResearchPacket strictly from Authoritative Source Registry."""

    role_name = "research"

    def __init__(
        self,
        provider: BaseProvider,
        config: PipelineConfig,
        trace_fn: TraceCallback | None = None,
    ) -> None:
        self.provider = provider
        self.config = config
        self._trace_fn = trace_fn

    def gather(self, plan: ChapterPlan, registry: SourceRegistry) -> ResearchPacket:
        sources: list[SourceRecord] = []
        for sid in plan.assigned_source_ids:
            record = registry.get(sid)
            if record is not None:
                sources.append(record)

        sources_payload = [s.to_dict() for s in sources]
        formatted_sources = "\n".join(
            f"- [{s.source_id}] {s.identity} ({s.date}) | {s.provision} | Mandate: {s.operational_mandate} | URL: {s.url}"
            for s in sources
        )

        request = LLMRequest(
            system_prompt=load_prompt("research_prompt.txt"),
            user_prompt=(
                f"Chapter: {plan.title}\n"
                f"Objective: {plan.objective}\n"
                f"Verified Sources:\n{formatted_sources}"
            ),
            task_type="research",
            chapter_id=plan.chapter_id,
            temperature=self.config.temperature,
            metadata={
                "chapter_id": plan.chapter_id,
                "sources": sources_payload,
            },
        )
        response = self.provider.generate(request)

        packet = ResearchPacket(
            chapter_id=plan.chapter_id,
            sources=sources,
            mandates_summary=response.content.strip(),
            required_citation_ids=[s.source_id for s in sources],
        )
        if self._trace_fn:
            self._trace_fn(
                {
                    "agent": self.role_name,
                    "event": "researched",
                    "chapter_id": plan.chapter_id,
                    "sources_count": len(sources),
                    "required_citations": packet.required_citation_ids,
                }
            )
        return packet
