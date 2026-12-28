# Verification record

**Execution date:** 28 December 2026. Tests were executed against this revised source, not the old project logs. The bundled sample is synthetic; it is not the separate UCI workbook.

## Follow-up multi-dataset verification (final revision)

**Repository-ready retest:** Three additional Gemini REST transport tests were added after the local API-key configuration work. They verify the request header and response structure, redaction of provider HTTP errors, and deterministic fallback on a network failure. Both complete suites passed again: **61 successful core test entries** and **63 successful ML/Matplotlib test entries**, zero failures. Unittest reports 65 tests in each run (5 and 3 skipped entries respectively, including the separately reported TCP class setup). The actual output is in `github-ready-core-tests.txt` and `github-ready-ml-tests.txt`. Live Gemini access was blocked by network permissions; no private key is in the repository or evidence.

The previously delivered ZIP was extracted and retested before editing. It failed three new regression cases: a one-letter stock code matched ordinary English, duplicate CSV headers were accepted because Pandas renamed them, and an unrecognized country could be ignored when a valid date was provided. All three were corrected. CSV formula-like strings are also neutralized in exported reports under both Pandas 2 and 3.

| Uploaded fixture | Input rows | Retained | Independently expected net revenue | Actual net revenue |
|---|---:|---:|---:|---:|
| Clean CSV | 8 | 8 | £70.50 | £70.50 |
| Dirty CSV (deduplication enabled) | 11 | 7 | £125.00 | £125.00 |
| Mixed-date XLSX (day-first enabled) | 3 | 3 | £23.00 | £23.00 |
| Larger CSV | 5,000 | 5,000 | £38,996.75 | £38,996.75 |
| Returns-only CSV | 2 | 2 | -£17.50 | -£17.50 |

All five valid files were loaded through the actual desktop file-selection callback, run through the analysis engine, and exported to genuine ZIP reports. The OS selection dialog alone was controlled by the test; the Tk app, widgets, file reader, background agent and export implementation were real. The production HTTP request handler also processed all five file uploads using an in-memory transport and rejected six invalid files, retaining the previous dataset. A further formula-like product fixture verified safe CSV export.

The 5,000-row CSV was also processed using the optional ML tools; forecasting, segmentation (three clusters, 100 customers) and anomaly detection all completed with generated charts and results. These are synthetic data experiments, not deployment accuracy guarantees.

**Final automated test results:** 58 successful test entries in the core run, 60 in the ML/Matplotlib run, and no failures in either. Unittest reports 62 tests in both runs; it reports skipped class setups separately (5 skipped entries in the core run and 3 in the ML run). The full Streamlit/LangGraph/loopback and live Gemini limitations below still apply.

See `multi-dataset-tests.txt`, `multi-dataset-ml-tests.txt`, `Multi_Dataset_Results.json`, `Uploaded_ML_Results.json`, and the actual `Upload_Report_*.zip` and `Uploaded_ML_*.zip` outputs. `multi-dataset-baseline.txt` is the intentionally retained *pre-fix* failure log, not a final test failure. The supplied `validation_datasets/` directory permits reproducing these tests manually.

## Earlier baseline verification

| Run | Executed successful test entries | Other outcomes |
|---|---:|---|
| Core runtime | 49 | Streamlit, LangGraph, optional scikit-learn and TCP test class skipped (no dependency/loopback access); no failures |
| Runtime with optional ML + Matplotlib | 50 | Streamlit, LangGraph and TCP test class skipped; no failures |

Original unittest output reports 52 tests in each runtime; skipped class setup is reported separately by unittest. Count above is the number of explicit `... ok` entries in the actual logs. `core-tests.txt` and `extension-tests.txt` contain complete output. The optional ML test executes all three models as subtests. In-memory production HTTP handler tests check real parsing, session separation, validation, analysis, chart generation and ZIP export, not a TCP/live browser connection. The real desktop GUI smoke test loads the demo and executes a scoped business question through the agent. A standalone CLI launcher run produced `Verified_Demo_Report.zip`.

## Environment

- Core: Python 3.12.16, Pandas 3.0.1, NumPy 2.3.5, openpyxl 3.1.5.
- Optional extension run: Python 3.12.16, Pandas 2.3.1, NumPy 2.3.2, scikit-learn 1.7.1, Matplotlib available (3.11.2). These were pre-existing packages used for verification, not bundled into distribution.
- Windows managed environment blocked installing packages and local TCP sockets (WinError 10013). Streamlit/LangGraph were absent. No live Gemini API key or original UCI workbook was supplied. Docker and hosted deployment were not executed. Full-stack tests are provided for normal CI and should be executed after installation.

## Actual demo evidence

- 170 valid rows; 161 Sale, 9 Return; 13 known customers.
- Net revenue £2,769.00; gross sales £2,799.00; signed return revenue −£30.00.
- Country-filtered France net revenue £1,603.00. Highest product Milk £1,087.00. Peak represented month March 2025 £566.00.
- Latest month comparison: May £519.00 to June £309.00, signed change −£210.00 (−40.46%). June is partial.
- CSV/XLSX fixture with known signed totals, invalid values and normalized duplicates was verified independently.
- Gemini is tested only with injected response/failure doubles (not a live service). Scope mismatch rejects incorrect plans; tool failures retry once or stop with user-correctable errors.

`final-core.jsonl` and `final-ml.jsonl` are genuine sanitized operational traces. `Verified_Demo_Report.zip` includes the actual local outputs, result tables, plan, trace and charts. `Representative_Queries.json` contains a new reproducible set of actual results. `Optional_ML_Results.json` and `Verified_ML_Chart.png` contain actual optional model results and a verified Matplotlib PNG. No fabricated screenshots, data, or model results are included.
