"""Generate a seeded synthetic retail dataset (2023-2024) as CSV files in data/raw/.

Tables: regions, stores, products, customers, orders, order_items.
Run:  python data/generate_data.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_CUSTOMERS = 4_000
N_ORDERS = 20_000
START, END = pd.Timestamp("2023-01-01"), pd.Timestamp("2024-12-31")
OUT = Path(__file__).resolve().parent / "raw"

rng = np.random.default_rng(SEED)

# ---------------------------------------------------------------- regions
region_names = ["North", "South", "East", "West", "Central"]
regions = pd.DataFrame({"region_id": range(1, 6), "region_name": region_names})

# ---------------------------------------------------------------- stores
cities = {
    "North": ["Dublin", "Drogheda", "Dundalk", "Navan"],
    "South": ["Cork", "Kinsale", "Mallow", "Cobh"],
    "East": ["Wicklow", "Bray", "Arklow", "Wexford"],
    "West": ["Galway", "Sligo", "Westport", "Ennis"],
    "Central": ["Athlone", "Mullingar", "Tullamore", "Portlaoise"],
}
store_rows = []
sid = 1
for rid, rname in zip(regions.region_id, regions.region_name):
    for city in cities[rname]:
        channel = "Online" if sid % 4 == 0 else "In-store"
        store_rows.append(
            {
                "store_id": sid,
                "store_name": f"{city} {'Web' if channel == 'Online' else 'Store'}",
                "city": city,
                "region_id": rid,
                "channel": channel,
                "opened_date": (pd.Timestamp("2015-01-01")
                                + pd.Timedelta(days=int(rng.integers(0, 2900)))).date(),
            }
        )
        sid += 1
stores = pd.DataFrame(store_rows)

# ---------------------------------------------------------------- products
catalog = {
    "Electronics": (["Headphones", "Smartwatch", "Speaker", "Tablet", "Camera", "Charger"], (40, 900)),
    "Home & Kitchen": (["Blender", "Cookware Set", "Coffee Maker", "Air Fryer", "Knife Set", "Toaster"], (20, 300)),
    "Clothing": (["Jacket", "Jeans", "Sneakers", "Hoodie", "Dress", "T-Shirt"], (10, 180)),
    "Beauty": (["Moisturiser", "Perfume", "Hair Dryer", "Lipstick", "Serum", "Shampoo"], (5, 120)),
    "Sports & Outdoors": (["Yoga Mat", "Dumbbells", "Tent", "Bike Helmet", "Running Shorts", "Backpack"], (15, 400)),
    "Books & Stationery": (["Notebook", "Novel", "Planner", "Pen Set", "Cookbook", "Art Kit"], (5, 60)),
}
variants = {"Basic": 1.0, "Plus": 1.35, "Pro": 1.8}
prod_rows = []
pid = 1
for cat, (items, (lo, hi)) in catalog.items():
    for item in items:
        base = rng.uniform(lo, hi / 1.8)
        for vname, mult in variants.items():
            price = round(base * mult, 2)
            cost = round(price * rng.uniform(0.45, 0.75), 2)
            prod_rows.append(
                {
                    "product_id": pid,
                    "product_name": f"{item} {vname}",
                    "category": cat,
                    "unit_price": price,
                    "unit_cost": cost,
                }
            )
            pid += 1
products = pd.DataFrame(prod_rows)

# ---------------------------------------------------------------- customers
first = ["Aoife", "Sean", "Niamh", "Liam", "Ciara", "Conor", "Emma", "Jack", "Saoirse", "Oisin",
         "Priya", "Arjun", "Sofia", "Lucas", "Mei", "Omar", "Anna", "Tom", "Zara", "Ravi"]
last = ["Murphy", "Kelly", "O'Brien", "Walsh", "Byrne", "Ryan", "Doyle", "Smith", "Nolan", "Kumar",
        "Chen", "Garcia", "Novak", "Silva", "Khan", "Brennan", "Quinn", "Lynch", "Patel", "Moore"]
cust_region = rng.choice(regions.region_id, size=N_CUSTOMERS, p=[0.26, 0.22, 0.2, 0.18, 0.14])
signup_days = rng.integers(-900, 700, size=N_CUSTOMERS)  # some before 2023, some during
customers = pd.DataFrame(
    {
        "customer_id": range(1, N_CUSTOMERS + 1),
        "first_name": rng.choice(first, N_CUSTOMERS),
        "last_name": rng.choice(last, N_CUSTOMERS),
        "gender": rng.choice(["F", "M", "Other"], N_CUSTOMERS, p=[0.52, 0.45, 0.03]),
        "age": np.clip(rng.normal(38, 12, N_CUSTOMERS).round(), 18, 80).astype(int),
        "region_id": cust_region,
        "signup_date": (START + pd.to_timedelta(signup_days, unit="D")).date,
    }
)

# ---------------------------------------------------------------- orders
# Daily weights: ~30% growth across the 2 years + Nov/Dec seasonality (1.6x)
days = pd.date_range(START, END, freq="D")
t = (days - START).days / (END - START).days
w = 1.0 + 0.30 * t
w = np.where(days.month.isin([11, 12]), w * 1.6, w)
w = np.where(days.day_of_week >= 5, w * 1.15, w)  # weekend bump
w = w / w.sum()
order_dates = np.sort(rng.choice(days, size=N_ORDERS, p=w))

# Pareto-weighted customers -> a small share of customers drive most revenue
cust_w = rng.pareto(1.5, N_CUSTOMERS) + 0.05
cust_w = cust_w / cust_w.sum()
order_cust = rng.choice(customers.customer_id, size=N_ORDERS, p=cust_w)

# customers mostly buy in their home region; online stores serve any region
store_by_region = stores.groupby("region_id").store_id.apply(list).to_dict()
cust_home = customers.set_index("customer_id").region_id
order_store = []
for c in order_cust:
    if rng.random() < 0.85:
        order_store.append(int(rng.choice(store_by_region[cust_home[c]])))
    else:
        order_store.append(int(rng.choice(stores.store_id)))

orders = pd.DataFrame(
    {
        "order_id": range(1, N_ORDERS + 1),
        "customer_id": order_cust,
        "store_id": order_store,
        "order_date": pd.to_datetime(order_dates).date,
        "payment_method": rng.choice(["Card", "Cash", "Wallet", "BNPL"], N_ORDERS, p=[0.55, 0.15, 0.22, 0.08]),
    }
)

# a customer cannot order before signing up
first_order = orders.groupby("customer_id").order_date.min()
customers["signup_date"] = [
    min(s, first_order.get(c, s)) for c, s in zip(customers.customer_id, customers.signup_date)
]

# ---------------------------------------------------------------- order_items
# cheaper categories are bought more often
cat_pop = {"Electronics": 0.7, "Home & Kitchen": 1.0, "Clothing": 1.4, "Beauty": 1.3,
           "Sports & Outdoors": 0.9, "Books & Stationery": 1.2}
prod_w = products.category.map(cat_pop).to_numpy() * products.product_name.str.endswith("Basic").map(
    {True: 1.3, False: 1.0}).to_numpy() * rng.uniform(0.5, 1.5, len(products))
prod_w = prod_w / prod_w.sum()

n_lines = rng.choice([1, 2, 3, 4], size=N_ORDERS, p=[0.2, 0.3, 0.3, 0.2])
item_rows = []
line_id = 1
price = products.set_index("product_id").unit_price
for oid, n in zip(orders.order_id, n_lines):
    for p in rng.choice(products.product_id, size=n, replace=False, p=prod_w):
        item_rows.append(
            {
                "order_item_id": line_id,
                "order_id": oid,
                "product_id": int(p),
                "quantity": int(rng.choice([1, 2, 3, 4, 5], p=[0.55, 0.25, 0.1, 0.06, 0.04])),
                "unit_price": float(price[p]),
                "discount": float(rng.choice([0, 0.05, 0.10, 0.20], p=[0.6, 0.2, 0.13, 0.07])),
            }
        )
        line_id += 1
order_items = pd.DataFrame(item_rows)

# ---------------------------------------------------------------- write
OUT.mkdir(parents=True, exist_ok=True)
for name, df in {"regions": regions, "stores": stores, "products": products, "customers": customers,
                 "orders": orders, "order_items": order_items}.items():
    df.to_csv(OUT / f"{name}.csv", index=False)
    print(f"{name:<12} {len(df):>7,} rows")
