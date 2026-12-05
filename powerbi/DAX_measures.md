# Power BI: data model, DAX measures and report build

The star schema in `powerbi/model/` is produced by `scripts/build_powerbi_model.py`.

| Table | Grain | Key columns |
|---|---|---|
| `fact_sales` | one order line | order_item_id, order_id, order_date, customer_id, store_id, product_id, quantity, unit_price, discount, revenue, cost |
| `dim_product` | product | product_id, product_name, category, list_price, unit_cost |
| `dim_store` | store | store_id, store_name, city, region_name, channel |
| `dim_customer` | customer | customer_id, gender, age, age_band, home_region, signup_date |
| `dim_date` | day (2023-01-01 to 2024-12-31) | date, year, quarter, month_num, month, year_month, weekday |

---

## 1. Build the model in Power BI Desktop

1. **Home → Get data → Text/CSV**, load the five CSVs from `powerbi/model/` one by one. In each preview click **Transform data** and check the types: `order_date`, `date`, `signup_date` = *Date*; `revenue`, `cost`, `unit_price`, `list_price`, `unit_cost` = *Fixed decimal number*; `discount` = *Decimal number*; ids and `quantity` = *Whole number*. **Close & Apply**.
2. **Model view** → create the relationships (all *Many to one*, *Single* cross-filter direction):
   - `fact_sales[order_date]` → `dim_date[date]`
   - `fact_sales[product_id]` → `dim_product[product_id]`
   - `fact_sales[store_id]` → `dim_store[store_id]`
   - `fact_sales[customer_id]` → `dim_customer[customer_id]`
3. Select `dim_date` → **Table tools → Mark as date table** → column `date`.
4. Select `dim_date[month]` → **Column tools → Sort by column → month_num**. Do the same for `dim_customer[age_band]` if you want a custom order.
5. Hide the key columns in `fact_sales` (right-click → *Hide in report view*) so report authors use the dimensions.
6. Create a measures table: **Home → Enter data**, name it `_Measures`, load it, then add the measures below with **New measure** (delete the dummy column afterwards).

## 2. DAX measures

```dax
Total Revenue = SUM ( fact_sales[revenue] )

Total Cost = SUM ( fact_sales[cost] )

Total Profit = [Total Revenue] - [Total Cost]

Profit Margin % = DIVIDE ( [Total Profit], [Total Revenue] )

Total Orders = DISTINCTCOUNT ( fact_sales[order_id] )

Avg Order Value = DIVIDE ( [Total Revenue], [Total Orders] )

Units Sold = SUM ( fact_sales[quantity] )

Active Customers = DISTINCTCOUNT ( fact_sales[customer_id] )

Revenue per Customer = DIVIDE ( [Total Revenue], [Active Customers] )

Repeat Customer Rate =
VAR CustomerOrders =
    ADDCOLUMNS (
        VALUES ( fact_sales[customer_id] ),
        "@Orders", CALCULATE ( DISTINCTCOUNT ( fact_sales[order_id] ) )
    )
VAR RepeatCustomers = COUNTROWS ( FILTER ( CustomerOrders, [@Orders] > 1 ) )
RETURN
    DIVIDE ( RepeatCustomers, COUNTROWS ( CustomerOrders ) )

Revenue PY = CALCULATE ( [Total Revenue], SAMEPERIODLASTYEAR ( dim_date[date] ) )

YoY Revenue Growth % = DIVIDE ( [Total Revenue] - [Revenue PY], [Revenue PY] )

Revenue YTD = TOTALYTD ( [Total Revenue], dim_date[date] )

Revenue 3M Moving Avg =
CALCULATE (
    [Total Revenue],
    DATESINPERIOD ( dim_date[date], MAX ( dim_date[date] ), -3, MONTH )
) / 3

Category Revenue Share % =
DIVIDE (
    [Total Revenue],
    CALCULATE ( [Total Revenue], ALL ( dim_product[category] ) )
)

Product Rank in Category =
IF (
    HASONEVALUE ( dim_product[product_name] ),
    RANKX (
        ALLEXCEPT ( dim_product, dim_product[category] ),
        [Total Revenue],
        ,
        DESC,
        DENSE
    )
)
```

Formatting: set the `%` measures to **Percentage, 1 decimal**; revenue/profit/AOV measures to **Currency (€), 0 decimals**; counts to **Whole number with thousands separator**.

## 3. Report pages

Use one main colour (blue `#257de0`) plus one accent (orange `#f47230`) only for the second channel. **View → Themes → Customize current theme** → set *Theme colors 1* to `#257de0` and *2* to `#f47230`, background white, font Segoe UI.

### Page 1 – Sales Overview
1. **10 KPI cards** in two rows of five (*Card (new)* visual): Total Revenue, Total Profit, Profit Margin %, Total Orders, Avg Order Value, Units Sold, Active Customers, Revenue per Customer, Repeat Customer Rate, YoY Revenue Growth %.
2. **Slicers** across the top: `dim_date[year]` (tile style), `dim_store[region_name]`, `dim_product[category]`, `dim_store[channel]` (dropdown).
3. **Line chart** – X: `dim_date[year_month]`, Y: Total Revenue and Revenue 3M Moving Avg (make the second line dashed and grey).
4. **Clustered bar chart** – Y: `dim_product[category]`, X: Total Revenue, data labels on, sorted descending.
5. **Stacked column chart** – X: `dim_store[region_name]`, Y: Total Revenue, Legend: `dim_store[channel]`.
6. **Treemap** – Category: `dim_product[category]`, Details: `dim_product[product_name]`, Values: Total Revenue.

### Page 2 – Products & Customers
1. **Matrix** – Rows: `dim_product[category]` → `dim_product[product_name]`; Values: Total Revenue, Total Profit, Profit Margin %, Units Sold, Product Rank in Category, Category Revenue Share %. Add conditional-formatting data bars on Total Revenue.
2. **Scatter chart** – Values: `dim_product[category]`, X: Total Revenue, Y: Profit Margin %.
3. **Clustered column chart** – X: `dim_customer[age_band]`, Y: Revenue per Customer.
4. **Line chart** – X: `dim_date[month]`, Y: Total Revenue, Legend: `dim_date[year]` (2023 vs 2024 comparison).
5. A **Top N filter** (Filters pane → product_name → *Top N* = 10 by Total Revenue) on a bar chart for the top 10 products.

### Finish
- Turn on **Edit interactions** so the slicers filter every visual on the page; **View → Sync slicers** to share them across both pages.
- Save as `powerbi/retail_sales_dashboard.pbix`, then **File → Export → Export to PDF** (or take screenshots) into `docs/` for the README.
