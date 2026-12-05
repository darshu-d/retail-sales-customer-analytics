-- =====================================================================
-- Load the CSVs (parents first). Run from the project root:
--   psql -U postgres -d retail -f sql/02_load.sql
-- =====================================================================

TRUNCATE order_items, orders, customers, products, stores, regions;

\copy regions     FROM 'data/raw/regions.csv'     WITH (FORMAT csv, HEADER true)
\copy stores      FROM 'data/raw/stores.csv'      WITH (FORMAT csv, HEADER true)
\copy products    FROM 'data/raw/products.csv'    WITH (FORMAT csv, HEADER true)
\copy customers   FROM 'data/raw/customers.csv'   WITH (FORMAT csv, HEADER true)
\copy orders      FROM 'data/raw/orders.csv'      WITH (FORMAT csv, HEADER true)
\copy order_items FROM 'data/raw/order_items.csv' WITH (FORMAT csv, HEADER true)

ANALYZE;

SELECT 'regions' AS table_name, COUNT(*) AS row_count FROM regions
UNION ALL SELECT 'stores',      COUNT(*) FROM stores
UNION ALL SELECT 'products',    COUNT(*) FROM products
UNION ALL SELECT 'customers',   COUNT(*) FROM customers
UNION ALL SELECT 'orders',      COUNT(*) FROM orders
UNION ALL SELECT 'order_items', COUNT(*) FROM order_items
UNION ALL SELECT 'v_sales',     COUNT(*) FROM v_sales;
