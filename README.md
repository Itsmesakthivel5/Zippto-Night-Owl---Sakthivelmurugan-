# Zippto Night Owl dataset (v1.1)

India AI Open, Round 2, Data Analyst (Build).

- `orders.csv`: about 340,000 raw order rows over 16 weeks (from 3 August 2026), with promo codes, delivery fees, promised and delivered minutes, refunds (negative rows, status REFUNDED) and real-world mess: duplicates, city spellings, UTC and IST timestamps mixed (`source_system`), test orders.
- `customers.csv`, `stores.csv`, `riders.csv`: dimensions.
- `experiment_assignment.csv`: each customer's group (`free_delivery` or `control`) for the night free-delivery experiment.
- `cost_sheet.json`, `cost_rider_by_hour.csv`: margin, packaging, night store and rider costs.
- `questions.md`: the 12 business questions and the definitions to use.

## Submission runbook

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-analysis.txt
python src/audit_and_clean.py
python src/unit_economics.py
python src/experiment_analysis.py
python src/build_report.py
streamlit run dashboard/app.py
```

`requirements.txt` contains only the Streamlit dashboard runtime dependencies.
Install `requirements-analysis.txt` when rebuilding the full analysis and PDF.

## Deploy on Streamlit Community Cloud

Push this project to a GitHub repository, including `dashboard/app.py`,
`requirements.txt`, `data/delivered_orders.parquet`, `data/refund_orders.parquet`,
`report/unit_economics.json`, `report/experiment.json`, and
`experiment_assignment.csv`. In Streamlit Community Cloud, choose **Create app**,
select the repository and branch, set the app file path to `dashboard/app.py`,
then deploy. The app resolves all data paths relative to its own project folder.
`.gitignore` excludes the raw 35 MB `orders.csv`, regenerated CSV exports, local
SQLite database, Python caches, and local secrets. The source orders file is
needed to rerun the cleaning pipeline and should be stored separately if you
want a fully reproducible public repository.

Key outputs:

- `data/zippto.db`, `data/delivered_orders.csv`, `data/refund_orders.csv`
- `report/audit.json`
- `report/answers_table.md`
- `sql/12_questions.sql`, `sql/02_unit_economics.sql`
- `report/unit_economics.json`, `report/charts/`
- `report/experiment.md`
- `report/cfo_memo.md`, `report/report.pdf`

v1.1 adds `questions.md` and this README. The data files are unchanged from v1.
