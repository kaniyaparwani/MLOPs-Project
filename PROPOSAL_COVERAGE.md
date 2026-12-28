# Proposal implementation / verification checklist

| Proposal requirement | Implemented in | Evidence |
|---|---|---|
| CSV and Excel input, validation | `retail.py`, all interfaces | CSV/XLSX unit tests, malformed and missing-column checks |
| Data dimensions, dtypes, sample, descriptive statistics | `retail.py`, `reports.py`, `profile` tool, overview | profile payload test, sample output |
| Missing entries, duplicates, invalid and unusual values | quality audit and flag review | reconciliation, flags, duplicate, zero and invalid-row tests |
| Transparent cleaning; sales/returns/adjustments | `prepare`, `metric_value` | synthetic fixture reconciles signed and gross values; duplicate option separately tested |
| Revenue, country, product, monthly period comparisons | analytics registry | original demo £2,769 net, France £1,603, top Milk £1,087; month compare -£210 |
| Natural-language decomposition and approved selection | `planner.py`, `agent.py` | ranking and filter tests, multi-tool and multi-flag tests, unsupported scope handling |
| LangGraph graph and bounded error recovery | actual StateGraph when installed, same-node local fallback | bounded retry and partial-result tests; full graph integration test requires dependency installation |
| Gemini understanding and explanation | opt-in `llm.py` | validated injected-client test and failure fallback; live API credential not available |
| Matplotlib charts, reports and Streamlit UI | full app and shared exports, SVG/desktop fallback | actual optional Matplotlib test, CSV/ZIP checks, desktop smoke; Streamlit runtime test requires install |
| Agent activity and log privacy | `runlog.py`, trace and activity UI | actual test-run JSONL events; errors sanitized |
| Docker, dependency and CI reproducibility | Dockerfile, env example, workflow, tests | source/CI setup; Docker build/deployment pending external environment |
| Existing hybrid ML extension | `ml_extensions.py`, explicitly opt-in | actual demo model tests, no production-validation claim |

Updated project retains the original synthetic sample and optional ML functionality. The approved proposal specifies a tool-using agent with deterministic analytics and excludes new predictive training in its initial scope. For Assignment 2 Hybrid AI classification, the opt-in ML tools are retained, but their predictive/unsupervised results are marked experimental. The original report described the previous implementation; this revision has different module names, behavior and test evidence and should be documented in any later assignment submission.
