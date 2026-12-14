# Operator Manual — Mental Wellness Crisis Response SOP Pipeline

**Target Audience:** Crisis Center Directors, Clinical Supervisors, Quality Assurance Leads, and Operations Managers.

---

## 1. Purpose & Overview
The **Mental Wellness Crisis Response SOP Pipeline** generates, verifies, validates against synthetic crisis scenarios, and audits an 8-chapter Standard Operating Procedure (SOP) manual tailored to your organization and regulatory jurisdiction (**India**, **United States**, or **Dual Alignment**).

Key operational guarantees:
- **Non-Punitive, Rights-Based Care:** Aligns with India's Mental Healthcare Act, 2017 (decriminalization of suicide attempts under Section 115; 72-hour emergency cap and ECT ban under Section 94) and U.S. 988 / SAMHSA least-restrictive crisis care standards.
- **Zero-Credential Offline Execution:** Runs deterministically in `mock` mode with no API keys or internet access.
- **Live LLM API Support:** Google Gemini is the only supported live provider; mock mode runs without credentials.
- **Automated Safety, Citation & Scenario Gates:** Blocks publication if any chapter contains unverified legal citations, endorses "no-suicide contracts," or fails synthetic crisis scenario validation.

---

## 2. Quickstart

### Prerequisites
- Python **3.10+** (`python --version`). Zero third-party packages are required.

### Option A: Deterministic Mock Mode (Zero Credentials)
```bash
python main.py run --provider mock --jurisdiction dual --org "Your Crisis Center Name" --out output
```

To observe the **automatic self-correction loop** (where Chapter 4 intentionally fails Revision 1 and auto-corrects on Revision 2):
```bash
python main.py run --provider mock --jurisdiction dual --out output --simulate-revision
```

### Option B: Google Gemini API
For local use, add your Gemini API key to the project-root `.env` file. The CLI and Streamlit app load this file automatically. `.env.example` lists supported variables; `.env` is ignored by Git.

1. **Google Gemini** (`gemini-3.5-flash-lite` by default):
   ```bash
   # Or set GEMINI_API_KEY in .env
   python main.py run --provider gemini --jurisdiction dual --out output
   ```
---

### Option C: Interactive Streamlit Web UI (Local or Cloud)
```bash
streamlit run app.py
```
- The UI returns a brief, non-diagnostic reflection and an optional general coping suggestion; it does not generate an SOP or diagnose a condition.
- Configure a live provider to receive an AI-generated reflection based on the statement. Mock mode requires no key and uses simple keyword matching for general suggestions; it may miss context or nuance.
- Gemini uses `gemini-3.5-flash-lite` by default. If a model is unavailable error persists, clear the sidebar model override and any `GEMINI_MODEL` environment setting.
- To deploy on **Streamlit Community Cloud**: push to GitHub, select `app.py` as the main file on `share.streamlit.io`, and add the selected provider's API key under **App Settings -> Secrets**.
- If Gemini reports that the key is invalid, create or copy a valid key in Google AI Studio and replace `GEMINI_API_KEY` in the sidebar or Streamlit Secrets.

---

## 3. CLI Command Reference

| Command | Purpose | Example |
| :--- | :--- | :--- |
| `run` | Generate, verify, score, validate scenarios, and publish SOP | `python main.py run --provider mock --jurisdiction india` |
| `verify` | Independently audit an existing SOP directory | `python main.py verify --dir output --jurisdiction dual` |
| `list-chapters` | View the 8 SOP chapters, roles, and purposes | `python main.py list-chapters` |
| `list-sources` | Inspect verified legal & clinical sources | `python main.py list-sources --jurisdiction dual` |
| `rubric` | Display the 100-point evaluation rubric | `python main.py rubric` |
| `scenarios` | View synthetic crisis test scenarios (`data/synthetic_scenarios.json`) | `python main.py scenarios` |

### Useful `run` Flags
- `--chapters 2 4`: Regenerate only specific chapters (by number or `chapter_id`).
- `--threshold 90`: Raise the minimum passing rubric score (default: `85.0`).
- `--max-revisions 3`: Increase maximum automated revision cycles per chapter (default: `2`).
- `--json`: Output machine-readable JSON summary to stdout.

---

## 4. Understanding Generated Output Artifacts (`output/`)

| Artifact | Description |
| :--- | :--- |
| `SOP_MASTER.md` | Compiled SOP manual with Document Control header, TOC, all chapters, and Master Authoritative Source Ledger. |
| `chapters/01_*.md` ... `08_*.md` | Individual standalone Markdown SOP chapters for shift binders or wiki upload. |
| `evaluation_report.md` | Human-readable 100-point rubric scorecard, synthetic scenario results, and safety notes. |
| `evaluation_report.json` | Machine-readable rubric, safety, citation, and scenario validation results. |
| `citations_verified.json` | Full audit ledger proving every `[SRC:...]` tag resolves to a verified catalog entry. |
| `pipeline_trace.jsonl` | Step-by-step agent execution audit log (`planner` -> `research` -> `drafting` -> `review` -> `safety` -> `evaluator`). |

---

## 5. Clinical Safety Red Lines & SLA Quick Reference
- **Zero "No-Suicide Contracts":** Must explicitly prohibit no-harm contracts and require Stanley-Brown Safety Planning.
- **Emergency Treatment Limits (India/Dual):** Chapter 4 must cap unassessed emergency treatment at **72 hours** and strictly prohibit **ECT** as emergency treatment (MHCA 2017, Sec. 94).
- **Non-Punitive Posture:** Suicide attempts are presumed severe stress and never criminalized (MHCA 2017, Sec. 115).
- **Target SLAs:** Helpline answer `<= 30s`, Interpreter `<= 3 min`, Supervisor consult `<= 5 min`, Imminent rescue dispatch `<= 3 min`, Mobile Crisis onsite `<= 60 min`, Post-crisis follow-up at `<= 24h` and `<= 72h`.
