# Mental Wellness Crisis Response SOP Pipeline

A modular Python + LLM application. Its CLI generates, verifies, safety-audits, scenario-validates, and rubric-evaluates an 8-chapter **Mental Wellness Crisis Response Standard Operating Procedure (SOP)** manual. Its Streamlit UI gives a brief, non-diagnostic reflection on a user statement, with an optional general coping suggestion. Both the CLI and UI support a **deterministic credential-free mock provider** and Google Gemini as the only live provider. SOP generation uses verified authoritative legal/clinical sources.

The check-in does not diagnose mental-health conditions or replace professional care. Mock mode uses simple keyword matching for a general reflection and may miss context or nuance; use a configured live provider for a more tailored response.

---

## Project Structure

```text
mental_wellness_sop/
├── agents/                  # planner, research, drafting, review, safety agents
├── providers/               # base, mock, Gemini
├── pipeline/                # orchestrator, chapter_builder, evaluator, models
├── prompts/                 # modular system prompt templates
├── data/                    # synthetic_scenarios.json & sources_catalog.json
├── output/                  # generated SOP_MASTER.md, chapters/, reports & trace
├── ai_interaction_log/      # mandatory AI disclosure & exported transcripts
├── tests/                   # unit & end-to-end unittest suite
├── docs/                    # operator_manual.md, developer_manual.md, design_decisions.md
├── main.py                  # CLI entry point
├── config.py                # configuration, chapter specs & source registry
├── environment.py           # shared .env loader for CLI and Streamlit
├── .env.example             # safe template for local API credentials
├── requirements.txt
└── README.md
```

---

## Quickstart

```bash
# 1. Run full 8-chapter SOP pipeline in deterministic mock mode (no API keys needed)
python main.py run --provider mock --jurisdiction dual --out output

# 2. Demonstrate automated self-correction loop (Chapter 4 Rev 1 -> Rev 2)
python main.py run --provider mock --jurisdiction dual --out output --simulate-revision

# 3. Run with Google Gemini
#    Put GEMINI_API_KEY in .env, then:
#    python main.py run --provider gemini

# 4. Verify generated SOP chapters offline against citation & rubric gates
python main.py verify --dir output --jurisdiction dual

# 5. Inspect chapters, verified sources, rubric, and synthetic scenarios
python main.py list-chapters
python main.py list-sources --jurisdiction dual
python main.py rubric
python main.py scenarios

# 6. Launch Streamlit Web UI locally
streamlit run app.py
# The UI returns a short, non-diagnostic reflection; configure a live provider
# for a response based on the statement. CLI commands above still generate SOPs.

# 7. Run automated unit & end-to-end tests
python -m unittest discover -s tests -v
```

---

## Local API Configuration
The CLI and Streamlit dashboard load `.env` from the project root. Add the key
for the provider you want to use; mock mode requires no key:

```dotenv
GEMINI_API_KEY=your-gemini-key
GEMINI_MODEL=gemini-3.5-flash-lite
```

`.env` is ignored by Git. Keep your real keys there and do not commit them.

## Deploying to Streamlit Community Cloud
1. Push this repository to GitHub (make sure `.env` is never committed; `.gitignore` already excludes it).
2. Go to [share.streamlit.io](https://share.streamlit.io) -> **New app**.
3. Set **Main file path** to `app.py` and click **Deploy**.
4. To enable statement-based reflections, add your Gemini API key in Streamlit **App settings -> Secrets**:
   ```toml
   GEMINI_API_KEY = "AIza..."
   ```
   `mock` mode works without credentials and gives a general keyword-based reflection; it may miss context or nuance. Gemini defaults to `gemini-3.5-flash-lite`; clear any stale `GEMINI_MODEL` setting or model override if Gemini reports that a model is unavailable.

---

## Manuals & Disclosures
- **Operator Manual:** [docs/operator_manual.md](docs/operator_manual.md)
- **Developer Manual:** [docs/developer_manual.md](docs/developer_manual.md)
- **Design Decisions (ADRs):** [docs/design_decisions.md](docs/design_decisions.md)
- **AI Interaction Disclosure & Transcripts:** [ai_interaction_log/DISCLOSURE.md](ai_interaction_log/DISCLOSURE.md)
