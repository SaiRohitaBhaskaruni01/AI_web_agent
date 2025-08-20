# AI Web Agent Automation – Starter Kit (Ollama + Playwright, LangChain & AutoGen)

This repo is a **minimal, working scaffold** for an LLM‑powered web automation agent. It logs into a mock ATS, exports a CSV, and returns the result. You get **two agent paths**:

- **LangChain Structured Agent** (local LLM via Ollama)
- **AutoGen Planner ⇄ Operator** (multi‑agent loop, local LLM via Ollama)

It’s designed to be **extensible** so you can plug in real sites, stronger models, and production infra.

---

## Contents
- [Architecture](#architecture)
- [Repo Layout](#repo-layout)
- [Quickstart](#quickstart)
- [How It Works (file-by-file)](#how-it-works-file-by-file)
- [Configuration Reference](#configuration-reference)
- [Reliability & Safety Features](#reliability--safety-features)
- [Using Stronger Models](#using-stronger-models)
- [Adapting To Real Websites](#adapting-to-real-websites)
- [Making It Production-Ready](#making-it-production-ready)
- [Troubleshooting](#troubleshooting)
- [Commands Cheat‑Sheet](#commands-cheat-sheet)
- [Roadmap / Next Steps](#roadmap--next-steps)
- [Why This Starter Is Demo‑Ready](#why-this-starter-is-demo-ready)

---

## Architecture
```
User CLI ──▶ Runner (LangChain or AutoGen) ──▶ Tools (wrap Skills) ──▶ Skills (business actions)
                                                   │
                                                   ▼
                                              Browser (Playwright)
                                                   │
                                                   ▼
                                      Mock ATS (Flask) / Real Site

Artifacts: CSV (outputs/downloads), screenshots on error, structured logs, run report JSON
```

**Key ideas**
- Keep site‑specific actions in **`Skills`** (login, export, assertions).
- Wrap Skills as **tools** for agents, so you can swap planners (LangChain vs AutoGen vs LangGraph) without touching browser logic.
- Always return **absolute file paths** from tools; never rely on model‑generated paths.

---

## Repo Layout
```
web_agent_part2/
├─ config/
│  └─ settings.yaml            # URL/creds, month/year, headless, model name, etc.
├─ mock_ats/                   # local Flask app that behaves like an ATS (safe for testing)
│  ├─ app.py
│  ├─ data/candidates_july.json
│  └─ templates/{login.html,dashboard.html}
├─ outputs/
│  ├─ downloads/               # CSVs + screenshots
│  └─ logs/                    # run logs + run report JSON
├─ src/
│  ├─ agent_langchain.py       # LangChain runner (structured agent)
│  ├─ agent_autogen.py         # AutoGen runner (planner ⇄ operator)
│  ├─ agent.py                 # scripted deterministic baseline (optional)
│  ├─ browser.py               # Playwright wrapper (goto/click/wait/download)
│  ├─ skills.py                # site actions: login, wait_for_text, export (absolute path)
│  ├─ tools_langchain.py       # typed tools wrapping skills (for LangChain)
│  ├─ selectors.py             # CSS/text selectors in one place
│  ├─ io_utils.py              # Logger + CSV normalization
│  └─ __init__.py
├─ run_demo.py                 # runs the scripted baseline (no LLM)
├─ run_langchain.py            # runs the LangChain agent
├─ run_autogen.py              # runs the AutoGen agent
└─ requirements.txt
```

---

## Quickstart

### 0) Prereqs
- Python 3.10+
- Playwright: `playwright install`
- Ollama running locally; pull a small model:
  ```bash
  ollama pull llama3.2:3b
  ollama list
  ```

### 1) Start the mock ATS (safe target to automate)
```bash
FLASK_APP=mock_ats/app.py flask run --port 5057
```
- Visit `http://127.0.0.1:5057/login` in your browser to see the UI.

### 2) Scripted baseline (no LLM)
```bash
python run_demo.py --goal "Login to company ATS, export July candidates as CSV"
```
- Produces a CSV under `outputs/downloads/` and a log under `outputs/logs/`.

### 3) LangChain agent
```bash
python run_langchain.py --goal "Login to company ATS, export July candidates as CSV"
```
- Uses **ChatOllama** with `llama3.2:3b` by default (configurable in `config/settings.yaml`).
- The agent calls tools: `login_ats` → `wait_for_text('Dashboard')` → `export_candidates`.
- On success, it **normalizes** the CSV and logs the path.

### 4) AutoGen agent (multi‑agent)
```bash
python run_autogen.py --goal "Login to company ATS, export July candidates as CSV"
```
- Planner proposes tool calls; Operator executes them via Skills.
- Early termination when a `.csv` path is seen.
- Writes a **run report** at `outputs/logs/last_run_report.json`.

**Artifacts**
- CSVs: `outputs/downloads/candidates_*.csv`
- Logs: `outputs/logs/run_*.log`
- Screenshots on error: `outputs/downloads/error_*.png`
- Last run report: `outputs/logs/last_run_report.json`

---

## How It Works (file-by-file)

### `mock_ats/app.py` (+ templates)
- A tiny Flask app that simulates an ATS. Login form → dashboard → export link.
- Export writes a month’s candidate data as a CSV.

### `src/browser.py`
- Thin wrapper around Playwright.
- Helpers: `goto`, `click` (waits for selector), `wait_for`, `exists`, `download_by_click`, `screenshot`.
- Exposes a context manager: `with Browser(...).session() as br:` so sessions are reliably closed.

### `src/skills.py`
- **Business actions** bound to a browser instance:
  - `login_ats(url, username, password)` idempotent (skips if already in dashboard).
  - `wait_for_text(text)` to assert page state.
  - `export_candidates_csv(month, year, download_name)` – returns an **absolute path** and remembers it as `last_export_path`.
- Decorator `@screenshot_on_error` captures screenshots + logs if anything fails.

### `src/tools_langchain.py`
- Pydantic‑typed tools that wrap Skills (LangChain structured agents can fill multi‑arg schemas):
  - `login_ats(LoginArgs)`
  - `wait_for_text(WaitTextArgs)`
  - `export_candidates(ExportArgs)`

### `src/agent_langchain.py`
- Loads config (`site_url`, creds, month/year, headless, model).
- Creates tools and a **STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION** agent.
- Clear stepwise prompt (login → assert → export) + `max_iterations=4` + early stop.
- **Robust path resolution**: prefers `skills.last_export_path`, then expected filename, then the LLM output.
- Calls `normalize_csv()` and logs success.

### `src/agent_autogen.py`
- Planner ↔ Operator pattern.
- Planner system prompt forces a one‑time sequence and to **reply only with the absolute path**.
- Termination callback `_is_done()` stops the loop when it sees a CSV path.
- Writes a minimal **run report** (goal, csv_path, log path, timestamp).

### `src/io_utils.py`
- `Logger` writes to `outputs/logs/run_YYYYMMDD_HHMMSS.log` and prints to console.
- `normalize_csv()` loads and re‑writes CSV in a clean, deterministic format.

### `config/settings.yaml`
- All environment‑specific knobs in one place:
  ```yaml
  site_url: "http://127.0.0.1:5057"
  username: "admin@example.com"
  password: "letmein"
  export:
    month: "July"
    year: 2024
  headless: true
  download_dir: "outputs/downloads"
  llm_model: "llama3.2:3b"
  ```

---

## Configuration Reference

### `config/settings.yaml`
| Key | Type | Description |
|-----|------|-------------|
| `site_url` | str | Base URL of the site under automation. |
| `username` | str | Login username/email. Prefer sourcing from `.env`. |
| `password` | str | Login password. Prefer sourcing from `.env`. |
| `export.month` | str | Month to export (e.g., `"July"`). |
| `export.year` | int | Year to export (e.g., `2024`). |
| `headless` | bool | Run Playwright headless or not. |
| `download_dir` | str | Where downloads/screenshots are stored. |
| `llm_model` | str | Ollama model name (e.g., `llama3.2:3b`). |

> You can override any value via environment variables in `.env` and read them inside your runner if desired.

### `.env` (optional)
```
SITE_URL=https://real.company-ats.com
USERNAME=your_user@company.com
PASSWORD=supersecret
LLM_MODEL=llama3.2:11b
```

---

## Reliability & Safety Features
- **Idempotent actions**: `login_ats` skips if already logged in; `export_candidates_csv` returns the same path if re‑called.
- **Assertions**: `wait_for_text('Dashboard')` keeps the agent honest.
- **Bounded loops**: `max_iterations=4` for LangChain, `max_turns=3` for AutoGen.
- **Screenshots on error**: `error_<step>_YYYYMMDD_HHMMSS.png` saved to downloads.
- **Absolute paths** from tools prevent LLM “path hallucinations”.
- **Log + JSON run report** for post‑mortems.

---

## Using Stronger Models
Swap the local 3B model for a stronger one:

- **Local (bigger)**: `llama3.2:11b`, `qwen2.5:7b`, `mistral:7b` via Ollama.
  ```yaml
  # config/settings.yaml
  llm_model: "llama3.2:11b"
  ```
- **Hosted**: use `langchain_openai.ChatOpenAI` (or Anthropic/Groq clients) and set the proper API key in env.\
  Keep Skills/tools unchanged; only the runner changes.

**Why bigger?** Better tool choice, fewer retries, more robust parsing.

> Tip: keep the same Skills; only change **agent/planner** and **model**. This keeps your browser logic stable.

---

## Adapting To Real Websites
1. **Replace `site_url` and selectors**\
   Update `config/settings.yaml` and `src/selectors.py` to match the real site.\
   Use Playwright’s inspector (`PWDEBUG=1`) to capture reliable selectors.

2. **Authentication**\
   Simple login flows work out of the box. For SSO/OAuth, consider a one‑time interactive step, session cookies, or an OAuth device code flow.\
   Store secrets in `.env`, not YAML.

3. **CAPTCHA / MFA**\
   Detect challenge screens via `exists()` and either pause for **human‑in‑the‑loop** or integrate an approved solver (only if policy/ToS allows).

4. **Download handling**\
   Ensure the site triggers a real file download; `accept_downloads=True` is already set.\
   If a site only renders a table, you can **scrape HTML** and write CSV yourself.

5. **Scraping responsibly**\
   Respect `robots.txt`, site ToS, and rate limits. Prefer **official export endpoints** when available. Identify your client and use backoff/retries.

6. **Data post‑processing**\
   Extend `normalize_csv()`: rename columns, validate schemas, dedupe, date parsing, etc.

7. **Observability**\
   Keep screenshots on failure. Log URLs/steps (avoid sensitive data in logs).

---

## Making It Production-Ready
**Security**
- Secrets in a vault (AWS Secrets Manager, GCP Secret Manager), never in code.
- Principle of least privilege; rotate credentials; store audit trails.

**Reliability**
- Containerize (Playwright’s official images), pin dependencies.
- Health checks; retries with jitter; circuit breakers.
- Idempotent downloads (unique run IDs / temp paths).

**Scalability**
- Worker queue (RQ/Celery) to run multiple jobs.
- Distributed browser pool (Playwright on K8s / Lambda containers).

**Agent control**
- Prefer **LangGraph** for complex workflows (state, human‑in‑the‑loop, persistence).
- Constrain tools with schemas and validations; cap iterations and tool depth.

**Compliance**
- Log user actions, data lineage (source → transform → sink).
- Keep consent and retention policies.

**Delivery**
- Push artifacts (CSV) to S3/GCS with signed URLs.
- Slack/email the outcome with a link; attach logs/screenshot bundle.

**Testing**
- Unit tests for Skills; integration tests against mock ATS.
- Record/replay or a staging site for regression.

---

## Troubleshooting
- **Ollama model not found**: `ollama pull llama3.2:3b`; confirm `ollama list`. If 11434 is in use, stop the other process or change port.\
- **Playwright hangs**: run headful by setting `headless: false` in `settings.yaml` or `PWDEBUG=1 python run_langchain.py …`.\
- **LLM prints a fake path**: tools return absolute paths; runners prefer tool paths → expected path → LLM output.\
- **CAPTCHA**: add a `wait_for_text("Verify")` and pause for manual intervention.\
- **AutoGen keeps proposing actions**: termination function `_is_done()` stops when a `.csv` is seen; reduce `max_turns` further if needed.

---

## Commands Cheat‑Sheet
```bash
# Install deps
pip install -r requirements.txt
playwright install

# Run mock ATS
FLASK_APP=mock_ats/app.py flask run --port 5057

# Scripted baseline
python run_demo.py --goal "Login to company ATS, export July candidates as CSV"

# LangChain agent
python run_langchain.py --goal "Login to company ATS, export July candidates as CSV"

# AutoGen agent
python run_autogen.py --goal "Login to company ATS, export July candidates as CSV"

# Where outputs land
ls outputs/downloads
cat outputs/logs/last_run_report.json
```


## Why This Starter Is Demo‑Ready
- Clean separation of **what to do** (Skills) from **how it’s planned** (Agent).
- Demonstrates **end‑to‑end automation**: login → assert → export → parse → persist → log.\
- Swapping the target site is largely a matter of changing **selectors** and **config**.\
- Upgrading models and planners doesn’t touch the browser automation core.
