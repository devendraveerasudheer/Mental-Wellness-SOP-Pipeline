# Developer Manual — Mental Wellness Crisis Response SOP Pipeline

**Target Audience:** Python Engineers, AI/LLM Pipeline Developers, and QA Automation Maintainers.

---

## 1. Repository Layout

```text
mental_wellness_sop/
│
├── agents/
│   ├── planner_agent.py       # Assigns verified sources & operational controls
│   ├── research_agent.py      # Synthesizes grounded ResearchPacket mandates
│   ├── drafting_agent.py      # Drafts & revises SOP chapters in Markdown
│   ├── review_agent.py        # Structural check & CitationVerifier ([SRC:...])
│   └── safety_agent.py        # Hard clinical-safety & legal guardrails (COMP-001..005)
│
├── providers/
│   ├── base_provider.py       # BaseProvider ABC, LLMRequest, LLMResponse
│   ├── gemini_provider.py     # Google Gemini REST API client
│   └── mock_provider.py       # Deterministic credential-free MockProvider
│
├── pipeline/
│   ├── models.py              # Typed dataclasses for pipeline state & reports
│   ├── orchestrator.py        # Coordinates 5 agents, ScenarioEvaluator & publisher
│   ├── chapter_builder.py     # Closed-loop per-chapter revision builder & SOPPublisher
│   └── evaluator.py           # 100-point RubricEvaluator & ScenarioEvaluator
│
├── prompts/                   # Modular agent system prompt templates (*.txt)
├── data/
│   ├── synthetic_scenarios.json  # 6 crisis validation scenarios (SCN-01..SCN-06)
│   └── sources_catalog.json      # 13 verified legal, regulatory & clinical sources
│
├── output/                    # Generated SOP_MASTER.md, chapters/, reports, trace
├── ai_interaction_log/        # Mandatory AI disclosure & exported transcripts
├── tests/                     # Unit & E2E unittest suite
├── docs/                      # Operator Manual, Developer Manual, Design Decisions
├── scripts/                   # Transcript export utility
│
├── main.py                    # CLI entry point (`python main.py ...`)
├── environment.py             # Shared .env loader for CLI and Streamlit
├── app.py                     # Streamlit UI entry point (`streamlit run app.py`)
├── .streamlit/config.toml     # Streamlit theme & headless server configuration
├── config.py                  # PipelineConfig, CHAPTER_SPECS, SourceRegistry
├── requirements.txt           # Includes streamlit>=1.32.0 for cloud deployment
└── README.md
```

---

## 2. Multi-Agent Closed-Loop Flow

```text
[ChapterSpec + Jurisdiction]
         │
         ▼
   PlannerAgent ──────────► selects verified SourceRecords from SourceRegistry
         │
         ▼
   ResearchAgent ─────────► synthesizes ResearchPacket + required_citation_ids
         │
         ▼
 ┌──► DraftingAgent ──────► drafts ChapterDraft with inline [SRC:ID] citations
 │       │
 │       ▼
 │   ReviewAgent ─────────► CitationVerifier + required headings/roles check
 │       │
 │       ▼
 │   SafetyAgent ─────────► COMP-001..005 red lines + LLM safety review
 │       │
 │       ▼
 │   RubricEvaluator ─────► 100-pt rubric score across 5 weighted dimensions
 │       │
 └───────┴── (if !passed and attempt <= max_revisions: pass revision_instructions)
         │
         ▼
   ScenarioEvaluator ─────► validates chapters against data/synthetic_scenarios.json
         │
         ▼
   SOPPublisher ──────────► SOP_MASTER.md, chapters/*.md, citations_verified.json,
                            evaluation_report.{json,md}, pipeline_trace.jsonl
```

---

## 3. Extending the Pipeline

### A. Adding a Free or Live Provider Preset
- Google Gemini is the only supported live provider; use `GeminiProvider` when changing the API integration.
- Register it in `create_provider()` inside `providers/__init__.py` and add the choice in `main.py`.

### B. Adding an Authoritative Source
- Edit `data/sources_catalog.json` with `source_id`, `identity`, `publisher`, `date`, `provision`, `url`, `jurisdiction`, `category`, `summary`, and `operational_mandate`.
- Validate via `python -m unittest tests/test_sources.py`.

### C. Adding Synthetic Validation Scenarios
- Add entries to `data/synthetic_scenarios.json` specifying `scenario_id`, `title`, `risk_tier`, `target_chapters`, and `required_sop_controls`. `ScenarioEvaluator` validates them automatically on every `run`.

### D. Modifying SOP Chapters or Prompts
- Edit `CHAPTER_SPECS` in `config.py` and prompt templates in `prompts/*.txt`.

---

## 4. Testing
Run the full automated test suite (no credentials or external packages required):
```bash
python -m unittest discover -s tests -v
```
