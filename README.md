# Autonomous Data Analysis System

Install 64-bit Python 3.12 with the Windows py launcher. Extract the entire ZIP. Double click start.bat. First setup needs internet. Alternatively run in a virtual environment:

    python -m pip install -r requirements.txt
    python -m streamlit run app.py

Docker option: docker build -t retail . then docker run --rm -p 8501:8501 retail
Open http://localhost:8501. For private use on a trusted computer. No authentication included.

Use demo data for a synthetic walkthrough or upload your own Online Retail.xlsx (separate from ZIP). Large Excel files can take several minutes. Use the eight demo headers and ISO dates in CSV. GBP assumed. Only open trusted files and exports.

Try Ask the analyst with “Top products and countries”, “Customer segments and unusual days” or “Forecast sales”. Local routing matches keywords. Enable Gemini in the sidebar for language-based planning and explanations. Supply your own key in the password field or GEMINI_API_KEY and choose a model available to your account. Google receives the question and report tables, including product labels. Check generated claims against the tables. All tools operate on the full dataset. No custom filters. LangGraph runs plan, tool execution, validation and conditional fallback, then explanation.

Net revenue sums signed line totals. Negative prices take adjustment priority over cancellations. Missing IDs remain anonymous. Invalid dates, prices, quantities and missing invoice or stock codes exclude lines. Deduplication is optional. Segments use standardized log purchase features. Isolation Forest ranks days for review. Forecast predicts 28-day totals from prior 7/14/28-day totals. One trailing validation block selects the lowest absolute error including a persistence baseline. This is exploratory and seasonal changes may cause large errors.

Checks after installation:

    python smoke.py
    python check.py "Online Retail.xlsx"

The second check expects the original workbook with valid numeric sales fields and default duplicate retention.
