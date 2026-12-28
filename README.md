# Autonomous Retail Data Analyst

**MLOps project — Kaniya Lal, SP23-BSCS-0086.** Revised implementation aligned with the Assignment 1 proposal. The core is a single agent that performs controlled retail analytics. The existing experimental ML extensions remain available as opt-in tools, rather than changing the proposal's initial scope.

## Start here (Windows)

1. Extract the ZIP completely, then open `MLOps-Retail-Analyst`.
2. Double-click **`start.bat`**. Leave its console open while using the project.
3. The launcher selects the full Streamlit interface if its packages are installed; otherwise it uses the local browser interface at `http://127.0.0.1:8501`. On this computer it can recognize the existing compatible ChatGPT/Codex Python runtime. If the computer blocks local sockets, it falls back to the offline desktop interface using the **same data and agent engine**.
4. Choose **Load sample data** or upload a real CSV / `.xlsx`. Ask a question. No API key is required for local analysis.

To open the offline desktop directly, double-click **`start-desktop.bat`** or run from the extracted folder in PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Desktop
```

To run a verified demo and save a ZIP report without any web server or GUI, double-click **`start-demo-report.bat`**, or run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Cli
```

## Full proposal stack (recommended for assessment/deployment)

Install 64-bit Python **3.12** from Python's official distribution if you do not already have it. With normal network access:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-ml.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Or use `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Install -Full`. On macOS/Linux, activate a Python 3.12 venv and run `python -m pip install -r requirements.txt`, then `python -m streamlit run app.py`. The complete stack uses Streamlit, LangGraph, Gemini Google GenAI SDK, Pandas, NumPy, Matplotlib, python-dotenv, and Pytest. The core-only environment needs just `requirements-core.txt`. The browser and desktop fallbacks use the same approved tool functions and node logic without requiring Streamlit or an HTTP server (desktop).

**Gemini is optional.** Toggle Enable Gemini, enter your own key in the masked field, or set `GEMINI_API_KEY` in a local environment/`.env`. Copy `.env.example` to `.env` and fill in your own key. Never commit it. The default model is `gemini-2.5-flash`, subject to account availability. Optional provider requests send the user question, validated plan, and bounded numeric aggregates only—no raw transactions or customer IDs. The full stack uses the Google GenAI SDK; when the SDK is absent, the dependency-light application can use the official Gemini REST endpoint with the same validation and local fallback. Failed planning/explanation falls back to verified local outputs. The REST contract is tested with an injected response, but a live request was blocked by the review environment's network permissions.

## Data and metric rules

- Original approved dataset: D. Chen, *Online Retail*, UCI Machine Learning Repository, DOI 10.24432/C5BW33, CC BY 4.0. Download: https://archive.ics.uci.edu/dataset/352/online-retail. The original file has 541,909 lines; it is **not bundled**. `demo.csv` is the existing synthetic 170-row sample, not the UCI dataset.
- Required 8 fields: `InvoiceNo`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `UnitPrice`, `CustomerID`, `Country`. Case/spacing variants are normalized. Files ≤35 MB and ≤1 million rows. Dates may be ISO, Excel dates or unambiguous strings; select day-first if appropriate.
- Invalid critical fields are excluded and counted. Optional de-duplication is explicit. Missing CustomerID stays anonymous, country becomes Unknown, and description falls back to StockCode.
- Net revenue = signed `Quantity × UnitPrice` including returns and negative-price adjustments. Gross sales uses ordinary Sale rows only. Negative UnitPrice classified Adjustment before C-prefixed invoice or negative Quantity classified Return. Zero/anomalous quantity and price flags are visible, not silently deleted. Currency assumed GBP for UCI; no currency conversion is performed.
- Month-to-month change compares two represented periods; missing periods are not zero. “Previous month” refers to the month before the last dataset month unless a specific month or the previous scoped result is available. First/last months may be partial. No forecasting is required for the original proposal.
- `requirements-ml.txt` enables the optional legacy 28-day forecast (linear/forest/persistence), three-cluster KMeans and Isolation Forest days. The tools fit models at request time; no saved production model or guarantee of predictive accuracy. This is a clearly labeled extension and is disabled by default.

## Try these tasks

| Question | Verified action |
|---|---|
| Show dataset profile and descriptive statistics | schema/types and numeric statistics |
| Identify missing CustomerID values and duplicates | cleaning audit |
| Show top five products by revenue | exact top N ranking + chart |
| Compare countries by revenue | country ranking |
| Revenue for France only | actual country-filtered signed revenue |
| Revenue from 2025-02-01 to 2025-02-28 | inclusive date filter |
| Compare January and February 2025 revenue | two-month comparison and change |
| Can you compare it with the previous month? | same prior scope/metric, where applicable |
| Show monthly sales and unusual quantities | multiple approved tool steps |
| Report cancellations and returns | separate flagged transaction reports |
| Predict next year's revenue | unsupported when ML is disabled; only explicit 28-day experiment when enabled |

The local planner handles these retail intents, exact known product/country filters, ranking sizes 1–50, ISO date ranges, and month names. It asks for clarification on ambiguous/unsupported filters; it is not an unrestricted conversational query engine. A validated Gemini plan may assist interpretation but cannot override a locally verified scope. The original question is never run as Python or SQL.

## Architecture and module map

```
Upload / demo → load_dataset → prepare + audit + profile
                                  ↓
Question → plan → execute approved tool → verify result
                  ↑                        ↓
                  └── bounded retry / next step decision
                                           ↓
                    deterministic explanation + optional Gemini note
                                           ↓
                     tables, charts, trace, CSV and ZIP report
```

- `retail.py`: validated CSV/Excel loader, profiling, reproducible cleaning and deterministic metrics.
- `planner.py`: local intent routing, requested scope, ranking/period parsing, strict plan allowlist.
- `analytics.py`: profiling, quality, revenue, product, country, monthly, comparison and flagged-transaction tools; result verifier.
- `agent.py`: LangGraph `plan → execute → verify → explain` with conditional edges and at most two attempts for a failed transient step. The offline node executor uses the same functions with a hard maximum of 14 execution iterations.
- `llm.py`: optional Google GenAI planning and limited qualitative interpretation; credentials never committed.
- `charts.py` / `reports.py`: Matplotlib when installed, SVG fallback, structured report ZIP and spreadsheet-safe CSV.
- `app.py`: complete Streamlit UI for proposal; `local_app.py` + `web/`: localhost browser fallback; `desktop_app.py`: no-socket desktop fallback; `analyze.py`: CLI.
- `runlog.py`: local rotating JSONL activity log; records run IDs, tool names, status, attempts, durations and safe exception classes; never credentials or raw prompts/rows.
- `tests/`: automated unit, handler, desktop, optional LangGraph, Streamlit and ML integration tests. `.github/workflows/tests.yml`: repeatable CI on Python 3.12.
- Dockerfile and README provide deployment preparation. No actual host deployment or GitHub push is claimed; the user must connect their own repository/hosting.

## Tests and evidence

### Repeat the multi-dataset verification

The revised ZIP includes five synthetic validation fixtures under `validation_datasets/` (clean CSV, dirty CSV, mixed-date Excel, 5,000-row CSV, and returns-only CSV) plus six deliberately invalid files in `validation_datasets/invalid/`. Upload each file with the desktop or browser interface. Turn on duplicate removal for `dirty_retail.csv` and day-first parsing for `mixed_dates_aliases.xlsx`. The expected net revenues are £70.50, £125.00, £23.00, £38,996.75 and -£17.50 respectively. The test suite explicitly checks these using independent decimal sums; the previous data remains available after a rejected upload.

See `evidence/TESTING.md` for the final 58-pass core / 60-pass ML verification, pre-fix defects and genuine exports. The extended test suite is automatically included by the commands below. These generated files are not the real UCI workbook.

```powershell
python -m unittest discover -s tests -v
python -m pytest -q       # when installed
python check.py           # bundled sample
python check.py "Online Retail.xlsx"
python analyze.py --question "Revenue for France only" --output france_report.zip
```

`evidence/` contains genuine automated test logs and verified example outputs from the revision. Read `evidence/TESTING.md` for the test counts and environment limitations; tests for absent optional dependencies are marked skipped, not passed. The full suite is designed to run in normal internet-enabled CI. No live provider key or actual UCI workbook is included. The offline desktop smoke test opens a real Tk window, loads synthetic data, runs the agent, then closes the window. Request-handler tests use an in-memory transport; a true localhost integration test runs separately when loopback is allowed.

## Docker

```sh
docker build -t retail-analyst .
docker run --rm -p 8501:8501 --env-file .env retail-analyst
# Without Gemini: omit --env-file .env
```

Open http://localhost:8501. The container runs the full Streamlit app and includes the optional ML extension; `.env` is excluded from the image. Use private hosting and access controls for sensitive business files. A Docker build requires network access and was not executed in the restricted review environment.
