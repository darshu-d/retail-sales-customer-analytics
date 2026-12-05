"""Build a star schema for Power BI (and the Streamlit dashboard) in powerbi/model/.

    fact_sales   one row per order line
    dim_product  dim_store (with region)  dim_customer (with age_band)  dim_date

Usage:  python scripts/build_powerbi_model.py
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "powerbi" / "model"


def main() -> None:
    read = lambda name: pd.read_csv(RAW / f"{name}.csv")
    regions, stores, products = read("regions"), read("stores"), read("products")
    customers, orders, items = read("customers"), read("orders"), read("order_items")

    # fact
    fact = items.merge(orders, on="order_id").merge(products[["product_id", "unit_cost"]], on="product_id")
    fact["revenue"] = (fact.quantity * fact.unit_price * (1 - fact.discount)).round(2)
    fact["cost"] = (fact.quantity * fact.unit_cost).round(2)
    fact_sales = fact[["order_item_id", "order_id", "order_date", "customer_id", "store_id", "product_id",
                       "quantity", "unit_price", "discount", "revenue", "cost"]]

    # dimensions
    dim_product = products.rename(columns={"unit_price": "list_price"})
    dim_store = stores.merge(regions, on="region_id")[
        ["store_id", "store_name", "city", "region_name", "channel", "opened_date"]]
    dim_customer = customers.merge(regions, on="region_id").drop(columns="region_id")
    dim_customer["age_band"] = pd.cut(dim_customer.age, bins=[17, 24, 34, 44, 54, 64, 120],
                                      labels=["18-24", "25-34", "35-44", "45-54", "55-64", "65+"])
    dim_customer = dim_customer.rename(columns={"region_name": "home_region"})

    dates = pd.date_range("2023-01-01", "2024-12-31", freq="D")
    dim_date = pd.DataFrame({
        "date": dates.date,
        "year": dates.year,
        "quarter": "Q" + dates.quarter.astype(str),
        "month_num": dates.month,
        "month": dates.strftime("%b"),
        "year_month": dates.strftime("%Y-%m"),
        "weekday": dates.strftime("%a"),
    })

    OUT.mkdir(parents=True, exist_ok=True)
    for name, df in {"fact_sales": fact_sales, "dim_product": dim_product, "dim_store": dim_store,
                     "dim_customer": dim_customer, "dim_date": dim_date}.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"{name:<13}{len(df):>7,} rows")


if __name__ == "__main__":
    main()
