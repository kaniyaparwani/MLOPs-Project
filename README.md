# Autonomous Retail Data Analyst

[![Retail Analyst CI](https://github.com/kaniyaparwani/MLOPs-Project/actions/workflows/tests.yml/badge.svg)](https://github.com/kaniyaparwani/MLOPs-Project/actions/workflows/tests.yml)

**MLOps and Model Deployment — Assignment 2**
**Student:** Kaniya Lal · **Registration:** SP23-BSCS-0086
**Project category:** Hybrid AI — Agentic AI + Machine Learning

An autonomous retail analytics system that accepts transaction data, profiles and validates the dataset, and answers business questions using an agent that selects approved analytical tools. It combines deterministic data analysis with optional Gemini-assisted planning and interpretation, and optional experimental machine-learning models.

## Quick start — Windows / PowerShell

### 1. Clone the repository

Install Git and **64-bit Python 3.12**. Open PowerShell or the VS Code terminal.

```powershell
git clone https://github.com/kaniyaparwani/MLOPs-Project.git
cd MLOPs-Project
py -3.12 --version
```

If you already cloned the project, open your existing repository folder instead; do not clone again. If Python 3.12 is not registered, check `py -0p`, install Python 3.12, or try the automatic Windows launcher below.

### 2. Create and activate a virtual environment

Create the environment **once** per project folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
```

If PowerShell blocks activation, use `Set-ExecutionPolicy -Scope Process RemoteSigned` and retry, or use `.\.venv\Scripts\python.exe` in place of `python` without activating the environment.

Install all dependencies, including the optional ML extensions:

```powershell
python -m pip install --no-cache-dir -r requirements.txt -r requirements-ml.txt
```

### 3. Configure Gemini (optional)

Local analysis works without an API key. To enable the Google Gemini integration:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Add your own configuration to the new local file:

```dotenv
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
RETAIL_LOG_PATH=logs/agent.jsonl
```

Save the file. Model availability depends on your Gemini account. **Never commit `.env` or an API key.** The repository includes only the example file. The agent uses local planning if the optional Gemini request fails.

### 4. Run the Custom Web Dashboard (recommended)

The custom dashboard is the primary interface for Assignment 2 demonstration. From the project root (with the virtual environment activated), run:

```powershell
python local_app.py --port 8512 --open
```

The application opens in your default browser at **[http://localhost:8512](http://localhost:8512)**. If it does not open automatically, paste the URL into your browser. Keep the terminal running while using the dashboard. Press `Ctrl+C` in the terminal to stop it.

The dashboard includes Home / Upload, Data Overview, Data Quality, Sales Analysis, Ask the Agent, Agent Activity, and Downloads. It uses the same validated analysis engine, agent tools and optional ML extensions as the other interfaces.

### 5. Alternative interfaces (optional)

| Interface                                   | Terminal command                           | Open                                   |
| ------------------------------------------- | ------------------------------------------ | -------------------------------------- |
| **Custom Web Dashboard — primary**   | `python local_app.py --port 8512 --open` | [localhost:8512](http://localhost:8512) |
| Streamlit — alternative proposal interface | `python -m streamlit run app.py`         | [localhost:8501](http://localhost:8501) |
| Offline Windows desktop                     | `python desktop_app.py`                  | Desktop window                         |
| Command line / no web server                | `python analyze.py`                      | Terminal and ZIP report                |

All four interfaces use the same data preparation and analysis engine; their appearance and supported presentation features differ.

The included Windows launcher can install the full stack automatically:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Install -Full
```

The automatic launcher may select Streamlit if installed. To ensure that you see the custom dashboard, always launch it using the exact `local_app.py` command above. For the offline desktop or CLI, use `start-desktop.bat` or `start-demo-report.bat`.

### Returning to the project later

Open the same project root in PowerShell and activate the existing virtual environment. Do not recreate it every time:

```powershell
.\.venv\Scripts\Activate.ps1
python local_app.py --port 8512 --open
```

If you previously cloned the repository, use `git pull origin main` to obtain updates. Reinstall dependencies when the requirements files change.

### Troubleshooting

- **Virtual environment not found:** confirm that the terminal is in the folder containing `local_app.py` and `requirements.txt`. Create the environment once using `py -3.12 -m venv .venv`.
- **Activation is blocked by PowerShell:** run `Set-ExecutionPolicy -Scope Process RemoteSigned` and retry; alternatively invoke `.\.venv\Scripts\python.exe` directly.
- **Port 8512 already in use:** stop the old server, or run `python local_app.py --port 8513 --open` and open [localhost:8513](http://localhost:8513).
- **ML tools unavailable:** install `requirements-ml.txt` and enable the experimental ML checkbox before asking an ML question.
- **Gemini unavailable:** keep Gemini disabled for local analysis; check your local key, account availability and internet connection before enabling it.

### macOS / Linux

```bash
git clone https://github.com/kaniyaparwani/MLOPs-Project.git
cd MLOPs-Project
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-ml.txt
python local_app.py --port 8512 --open
```

## Using the application

1. Click **Load sample data**, or upload a compatible CSV/XLSX retail transaction file and select **Validate and load**.
2. Review **Data Overview**, **Data Quality**, and **Sales Analysis**.
3. Open **Ask the Agent** and enter a business question. Optionally enable Gemini-assisted planning or the experimental ML extensions, then click **Run analysis**.
4. Review the approved plan and execution trace in **Agent Activity**.
5. Download the cleaned CSV or verified report ZIP from **Downloads**.

Examples of supported questions:

- Show monthly revenue and top five products.
- Revenue for France only.
- Compare January and February 2025 revenue.
- Identify missing CustomerID values and duplicates.
- Report cancellations and unusual quantities.
- Forecast next 28 days (experimental ML enabled; sufficient history required).
- Customer segments or unusual days (experimental ML enabled).

## Features and components

| Component         | Implementation                                                                                                                      |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| Dataset ingestion | CSV and XLSX, header normalization, file and schema validation                                                                      |
| Data profiling    | Dimensions, field types, preview and descriptive statistics                                                                         |
| Data quality      | Missing values, invalid rows, normalized duplicates, cancellations and unusual values; optional duplicate removal                   |
| Business tools    | Signed and gross revenue, sales/returns, product and country rankings, monthly trends and comparisons                               |
| Agentic AI        | Natural-language planning, allowlisted tools, scope validation, conditional execution, result verification, bounded retry and trace |
| Optional LLM      | Google Gemini via GenAI SDK or official REST fallback; local deterministic planning remains available                               |
| Optional ML       | On-demand experimental 28-day regression/Random Forest/persistence forecast, KMeans segmentation, Isolation Forest anomaly scoring  |
| Visualization     | Matplotlib charts, SVG fallback and interactive dashboard reports                                                                   |
| Export            | Cleaned CSV, report ZIP, JSON/CSV results, HTML, charts and audit                                                                   |
| MLOps             | GitHub Actions tests, Docker configuration, environment setup, sanitized operational logging and reproducible validation fixtures   |

## Dataset format

The system is designed around the [UCI Online Retail dataset](https://archive.ics.uci.edu/dataset/352/online-retail) (D. Chen; CC BY 4.0). Download the original workbook separately. The 170-row `demo.csv` and the files in [validation_datasets](validation_datasets/) are synthetic, not the original UCI dataset.

Required fields:

```text
InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice,CustomerID,Country
```

- Accepted file types: CSV and XLSX, up to 35 MB and 1 million rows in the application. Header case/spacing variants are normalized. Dates may be ISO, Excel dates or unambiguous strings. The original UCI dataset contains 541,909 records; it is not bundled.
- Missing critical invoice/product/date/quantity/price values are excluded and counted; missing customer data stays anonymous, missing country becomes Unknown, and description falls back to StockCode.
- Duplicate removal is optional. Unusual values are flagged for review, not silently deleted. Use the day-first option for ambiguous dates.
- Net revenue = signed quantity × unit price, including returns and adjustments; gross sales includes ordinary Sale rows only. Negative unit prices are classified as Adjustments before C-prefixed invoices or negative quantities are classified as Returns. Currency is assumed GBP for the UCI schema; no currency conversion is performed.
- Only represented months are compared; unavailable or partial periods are identified. “Previous month” refers to the prior month relative to the last represented dataset month, unless an explicit date or previous scoped result applies.
- Forecasting, segmentation and anomaly scoring are opt-in experiments and fit models from the loaded dataset. No pretrained production model or predictive accuracy guarantee is supplied.

## Agentic workflow

```mermaid
flowchart TD
    A["Upload CSV / XLSX"] --> B["Validate, normalize and profile"]
    B --> C["Retained dataset and quality audit"]
    Q["Natural-language question"] --> P["Select and validate analysis plan"]
    C --> P
    G["Optional Gemini assistance"] --> P
    P --> E["Execute approved analytical or ML tool"]
    E --> V{"Verify result"}
    V -->|Retryable error, within limit| E
    V -->|Verified or handled failure| N{"More approved steps?"}
    N -->|Yes| E
    N -->|No| R["Grounded answer, charts and trace"]
    R --> D["CSV and ZIP report"]
```

The installed full-stack runtime uses a LangGraph state graph. The dependency-light fallback executes the same bounded workflow functions. The agent allows at most two attempts for a failed transient step; the offline executor has a hard maximum of 14 execution iterations. The local planner supports exact known product and country filters, rank sizes 1–50, ISO date ranges, and month names; it asks for clarification on ambiguous or unsupported requests. The LLM does not generate executable SQL/Python and cannot override a validated local scope. When Gemini is enabled, the user question, approved plan and bounded aggregates may be sent to the provider; raw transaction rows and customer IDs are not automatically uploaded.

## Technology stack

Python 3.12 · Pandas · NumPy · openpyxl · LangGraph · Google Gemini / Google GenAI · scikit-learn · Matplotlib · Streamlit · HTML/CSS/JavaScript · Tkinter · pytest/unittest · Docker · GitHub Actions

## Repository structure

```text
local_app.py / web/     Primary custom web dashboard and local HTTP API
app.py                  Alternative Streamlit dashboard
desktop_app.py          Offline desktop interface
analyze.py              CLI and verified report export
retail.py               Data validation, cleaning and metric computation
planner.py              Natural-language intent and validated tool plans
agent.py                Agent workflow, execution, checks and retry
analytics.py            Approved analytical tools
llm.py                  Optional Gemini SDK/REST integration
ml_extensions.py        Experimental ML models
charts.py / reports.py  Charts, exports and report generation
runlog.py               Sanitized rotating activity logs
demo.csv                Original synthetic project sample
validation_datasets/    Repeatable CSV/XLSX and invalid-file fixtures
tests/                  Automated verification
evidence/               Test logs and actual exported results
.github/workflows/      Continuous integration
Dockerfile              Container configuration
requirements*.txt       Full, core and optional ML dependencies
.env.example            Local configuration template; no secret
```

See [PROPOSAL_COVERAGE.md](PROPOSAL_COVERAGE.md) and [PIPELINE.mmd](PIPELINE.mmd) for requirement mapping and the editable pipeline. Install both requirements.txt and requirements-ml.txt for the full hybrid demonstration; requirements-core.txt alone supports dependency-light deterministic analysis.

## Automated testing and actual results

```powershell
python -m pytest -q
python check.py
python analyze.py --file "validation_datasets/clean_retail.csv" --question "Total net revenue" --output "retail_analysis_report.zip"
```

**Verified GitHub Actions result:** [Retail Analyst CI, commit 983bfba](https://github.com/kaniyaparwani/MLOPs-Project/actions/runs/52360074761) successfully installed all dependencies, ran pytest, and ran the sample-data check on Python 3.12. The test log reports **69 passed, 2 skipped, 23 subtests passed**, with no failures. The sample retained 170 rows and calculated £2,769.00 signed net revenue.

The separate local test runs recorded 61 passing core test entries and 63 passing ML-enabled test entries, with no failures. The local network-restricted environment skipped some optional full-stack checks; the later hosted CI run completed. [Testing record](evidence/TESTING.md) · [Actual multi-dataset results](evidence/Multi_Dataset_Results.json) · [ML results](evidence/Uploaded_ML_Results.json)

| Synthetic validation fixture        | Input / retained rows | Expected and actual net revenue |
| ----------------------------------- | --------------------: | ------------------------------: |
| Clean CSV                           |                 8 / 8 |                         £70.50 |
| Dirty CSV, deduplication enabled    |                11 / 7 |                        £125.00 |
| Mixed-date Excel, day-first enabled |                 3 / 3 |                         £23.00 |
| Larger CSV                          |         5,000 / 5,000 |                     £38,996.75 |
| Returns-only CSV                    |                 2 / 2 |                       −£17.50 |

Six invalid input files were rejected. Forecasting, segmentation and anomaly detection also completed on the synthetic 5,000-row dataset. Live Gemini API access and the Docker build were not verified in the restricted local review environment; the Gemini request contract and failure fallback have automated tests.

## Docker deployment (alternative Streamlit interface)

The included Dockerfile launches Streamlit, not the custom local dashboard. Use the normal Python launch command above to demonstrate the custom dashboard. With Docker installed and internet access for the image build:

```bash
docker build -t retail-analyst .
docker run --rm -p 8501:8501 retail-analyst
```

Open [localhost:8501](http://localhost:8501). To enable Gemini, add `--env-file .env` before the image name. The `.env` file is excluded from the build context. Use access controls when hosting sensitive datasets.

## Documentation and evidence

- [Quick launch instructions](START_HERE.txt)
- [Assignment 1 requirement coverage](PROPOSAL_COVERAGE.md)
- [Test and verification evidence](evidence/TESTING.md)
- [Sample dataset and independent expected totals](validation_datasets/README.txt)
- [GitHub Actions](https://github.com/kaniyaparwani/MLOPs-Project/actions)

**Course:** MLOps and Model Deployment · **Assignment 2:** Hybrid Agentic AI + ML implementation
