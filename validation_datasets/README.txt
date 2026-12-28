MULTI-DATASET VERIFICATION — SYNTHETIC DATA ONLY

1. Run start-desktop.bat and select Choose CSV / XLSX.
2. Upload each of the following validation files:

   clean_retail.csv           8 rows, net revenue GBP 70.50
   dirty_retail.csv          11 input rows, 7 retained, net GBP 125.00
                              Enable "Remove normalized duplicate rows".
   mixed_dates_aliases.xlsx   3 rows, net revenue GBP 23.00
                              Enable "Parse ambiguous dates day-first".
   large_retail_5000.csv   5000 rows, net revenue GBP 38,996.75
   returns_only.csv           2 rows, net revenue GBP -17.50

3. Ask "Total net revenue", "Show monthly revenue and top five products",
   or an exact country-filtered question.
4. For the 5000-row file, optional ML tools (with requirements-ml.txt
   installed) support an experimental 28-day forecast, customer segments,
   and unusual days.
5. The invalid/ folder contains intentionally broken files. Each should
   show a user-friendly validation error instead of replacing the loaded
   dataset.

These datasets are deliberately generated to exercise known edge cases.
They are not the original UCI Online Retail workbook or customer data.
The evidence/ folder contains the independent expected/actual values,
automated logs, and reports exported by the actual application.
