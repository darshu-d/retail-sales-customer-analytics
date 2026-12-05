# Retail Sales & Customer Analytics

I built this project to practise SQL and Power BI on a realistic business problem. It uses a retail dataset I generated with Python (20,000 orders over 2023 and 2024), loaded into PostgreSQL.

![Dashboard](docs/dashboard.png)

## What I did

- Designed a PostgreSQL schema with 6 tables, keys and indexes.
- Wrote 10 SQL queries to answer business questions, using CTEs, window functions, ROLLUP, RFM segmentation and cohort retention.
- Built a Power BI report on a star schema, with DAX measures for revenue, margin, growth and repeat customers.
- Made a small Streamlit dashboard to explore the same results in the browser.

## Results

- Revenue was €9.28M with a 37.7% profit margin, and it grew 16.9% from 2023 to 2024.
- Electronics brought in 45% of revenue but had one of the lowest margins.
- The top 20% of customers produced 71.5% of revenue.
- 71% of customers bought again, with a median of 18 days between orders. 365 customers were flagged as "At Risk" for a win-back campaign.

![Power BI report](docs/powerbi_sales_overview.jpg)

## Tools

PostgreSQL, SQL, Python (pandas), Power BI (DAX), Streamlit

## How to run

You need Python and PostgreSQL.

```
pip install -r requirements.txt
python data/generate_data.py
psql -U postgres -c "CREATE DATABASE retail;"
psql -U postgres -d retail -f sql/01_schema.sql -f sql/02_load.sql
python scripts/run_analysis.py
streamlit run dashboard/app.py
```

`run_analysis.py` reads the database address from the `DATABASE_URL` environment variable. The queries are in `sql/03_analysis.sql`, and their results are saved in `outputs/`. The Power BI file is `powerbi/retail_sales_dashboard.pbix`.

## Notes

- The data is synthetic. I generated it with a fixed seed, so the numbers are the same every time, but they are not from a real company.
