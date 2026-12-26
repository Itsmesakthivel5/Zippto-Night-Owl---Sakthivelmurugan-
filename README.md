# Zippto Night Owl — India AI Open, Round 2

**Data Analyst: Build | Executive decision support for a late-night delivery experiment**

## Objective and decision

Evaluate whether Zippto should scale its Week 9 free-delivery offer for orders placed overnight, using cleaned order data, fully allocated unit economics, and a randomized experiment readout.

> **Recommendation: Do not scale free delivery as-is.** Night orders contribute **₹-24.36/order**, versus **₹94.88/order** for day orders. Free delivery increases night-order frequency by **14.85%** (0.7467 vs 0.6501 night orders per assigned user), but treatment contribution margin is **₹-35.74/order** versus **₹-11.17/order** in control: a **₹-24.57/order** difference (95% bootstrap CI **[₹-25.87, ₹-23.27]**, *p* < 0.001). Improve the offer and night-store economics before expanding it.

The result is not explained by an observed assignment imbalance: SRM *p* = **0.339** and city-balance *p* = **0.492**. The treatment's conversion lift is only **1.67%** and is not statistically significant (*p* = **0.377**). See the linked reports for methods, caveats, and weekly results.

## Quick links

- **Live dashboard:** _Not deployed yet — add the Streamlit Community Cloud URL here after deployment._
- [One-page CFO memo and M7 AI Judgment](report/cfo_memo.md)
- [PDF submission](report/report.pdf)
- [12 business answers with exact SQL](report/answers_table.md)
- [Unit economics report](report/unit_economics.md) · [Experiment readout](report/experiment.md)
- [SQL](sql/)
- [Streamlit dashboard source](dashboard/app.py)

## Methodology and milestones

- [x] **M1 — Data quality and cleaning.** Audited **340,249** raw rows; removed **3,702** duplicate rows (exact and repeated `order_id`); normalized city spellings; converted mixed UTC/IST timestamps to IST; excluded test orders; and linked **10,005/10,005** negative `REFUNDED` rows to their parent orders. Reconciliation and edge-case counts are in [`data/audit.json`](data/audit.json). Refunds are not treated as additional orders.
- [x] **M2 — Unit economics.** Net revenue is **0.22 × (GMV − discount) + delivery fee**. Subtract rider cost joined by IST hour, **₹7** packaging per delivered order, allocated **₹2,300 per night-enabled store-night** since launch (including zero-order store-nights), and linked refund margin impact. Night is **00:00 ≤ IST time < 04:00 (hours 00–03)**; launch is **28 September 2026, 00:00 IST** onward. The observed night CM is negative; see the full waterfall and city/hour breakdown in [`report/unit_economics.md`](report/unit_economics.md).
- [x] **M3 — 12 business questions.** [`report/answers_table.md`](report/answers_table.md) contains all 12 answers and the exact SQL query beside each answer; queries are also in [`sql/12_questions.sql`](sql/12_questions.sql).
- [x] **M4 — A/B experiment.** Compared `free_delivery` with `control` since launch. The readout includes SRM chi-square, covariate/city balance, conversion, frequency, AOV, contribution margin, p-values, 95% confidence intervals, and weekly novelty results for Weeks 9–16. See [`report/experiment.md`](report/experiment.md) and [`report/experiment.json`](report/experiment.json).
- [x] **M5 — Interactive dashboard.** Streamlit KPIs, Plotly charts, and City, Hour band, Week, and Experiment group filters, with a drill-down table and CSV download. Source: [`dashboard/app.py`](dashboard/app.py).
- [x] **M6 — One-page CFO memo.** Decision, quantitative evidence, and key risks: [`report/cfo_memo.md`](report/cfo_memo.md) and [`report/report.pdf`](report/report.pdf).
- [x] **M7 — AI Judgment.** The CFO memo records where AI helped, how outputs were verified (row-count reconciliation, UTC→IST conversion, store-night costing, and refund linking), and a concrete refund-hour attribution mistake caught and corrected.

## Reproduce the analysis

The supplied raw `orders.csv` is intentionally excluded from Git because of its size. Place that source file in the repository root before rebuilding; the other input CSV/JSON files are included. Run from the repository root:

```powershell
python -m pip install -r requirements-analysis.txt
python src/audit_and_clean.py
python src/unit_economics.py
python src/experiment_analysis.py
python src/build_report.py
```

The pipeline writes cleaned orders and audit outputs under `data/`, and refreshed analysis, charts, and PDF outputs under `report/`. Key definitions and exclusions are recorded in the audit/report outputs.

## Run the dashboard

```powershell
python -m pip install -r requirements.txt
streamlit run dashboard/app.py
```

The dashboard reads the checked-in cleaned Parquet files and report JSON. Root `requirements.txt` contains the dashboard runtime packages: Streamlit, pandas, NumPy, Plotly, and PyArrow.

## Streamlit Community Cloud

Create an app and use:

- **Repository:** `Itsmesakthivel5/Zippto-Night-Owl---Sakthivelmurugan-`
- **Branch:** `main`
- **Main file path:** `dashboard/app.py`

Add the deployed app URL to the Live dashboard link above.

## Repository map

```text
.
├── .gitignore
├── README.md
├── dashboard/app.py
├── data/
│   ├── audit.json
│   ├── delivered_orders.parquet
│   └── refund_orders.parquet
├── report/
│   ├── charts/
│   ├── audit.json
│   ├── answers_table.md
│   ├── cfo_memo.md
│   ├── experiment.json
│   ├── experiment.md
│   ├── report.pdf
│   ├── unit_economics.json
│   └── unit_economics.md
├── sql/
│   ├── 02_unit_economics.sql
│   └── 12_questions.sql
├── src/
│   ├── audit_and_clean.py
│   ├── build_report.py
│   ├── experiment_analysis.py
│   └── unit_economics.py
├── cost_rider_by_hour.csv
├── cost_sheet.json
├── customers.csv
├── experiment_assignment.csv
├── questions.md
├── requirements-analysis.txt
├── requirements.txt
├── riders.csv
└── stores.csv
```
