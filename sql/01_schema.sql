-- =====================================================================
-- Retail Sales & Customer Analytics - schema
-- Run:  psql -U postgres -d retail -f sql/01_schema.sql
-- =====================================================================

DROP VIEW  IF EXISTS v_sales;
DROP TABLE IF EXISTS order_items, orders, customers, products, stores, regions CASCADE;

CREATE TABLE regions (
    region_id    INT PRIMARY KEY,
    region_name  VARCHAR(30) NOT NULL UNIQUE
);

CREATE TABLE stores (
    store_id     INT PRIMARY KEY,
    store_name   VARCHAR(60) NOT NULL,
    city         VARCHAR(40) NOT NULL,
    region_id    INT NOT NULL REFERENCES regions(region_id),
    channel      VARCHAR(10) NOT NULL CHECK (channel IN ('In-store', 'Online')),
    opened_date  DATE
);

CREATE TABLE products (
    product_id   INT PRIMARY KEY,
    product_name VARCHAR(60) NOT NULL,
    category     VARCHAR(40) NOT NULL,
    unit_price   NUMERIC(10,2) NOT NULL CHECK (unit_price > 0),
    unit_cost    NUMERIC(10,2) NOT NULL CHECK (unit_cost > 0)
);

CREATE TABLE customers (
    customer_id  INT PRIMARY KEY,
    first_name   VARCHAR(40),
    last_name    VARCHAR(40),
    gender       VARCHAR(10),
    age          INT CHECK (age BETWEEN 18 AND 100),
    region_id    INT NOT NULL REFERENCES regions(region_id),
    signup_date  DATE
);

CREATE TABLE orders (
    order_id       INT PRIMARY KEY,
    customer_id    INT  NOT NULL REFERENCES customers(customer_id),
    store_id       INT  NOT NULL REFERENCES stores(store_id),
    order_date     DATE NOT NULL,
    payment_method VARCHAR(10)
);

CREATE TABLE order_items (
    order_item_id INT PRIMARY KEY,
    order_id      INT NOT NULL REFERENCES orders(order_id),
    product_id    INT NOT NULL REFERENCES products(product_id),
    quantity      INT NOT NULL CHECK (quantity > 0),
    unit_price    NUMERIC(10,2) NOT NULL,
    discount      NUMERIC(4,2)  NOT NULL DEFAULT 0 CHECK (discount BETWEEN 0 AND 1)
);

-- indexes on join / filter columns
CREATE INDEX idx_stores_region      ON stores(region_id);
CREATE INDEX idx_customers_region   ON customers(region_id);
CREATE INDEX idx_orders_customer    ON orders(customer_id);
CREATE INDEX idx_orders_store       ON orders(store_id);
CREATE INDEX idx_orders_date        ON orders(order_date);
CREATE INDEX idx_items_order        ON order_items(order_id);
CREATE INDEX idx_items_product      ON order_items(product_id);
CREATE INDEX idx_products_category  ON products(category);

-- one row per order line, with the business measures already calculated
CREATE VIEW v_sales AS
SELECT
    oi.order_item_id,
    o.order_id,
    o.order_date,
    DATE_TRUNC('month', o.order_date)::date                       AS order_month,
    o.customer_id,
    s.store_id,
    s.store_name,
    r.region_name,
    s.channel,
    p.product_id,
    p.product_name,
    p.category,
    oi.quantity,
    oi.unit_price,
    oi.discount,
    ROUND(oi.quantity * oi.unit_price * (1 - oi.discount), 2)     AS revenue,
    ROUND(oi.quantity * oi.unit_price * (1 - oi.discount)
          - oi.quantity * p.unit_cost, 2)                         AS profit
FROM order_items oi
JOIN orders    o ON o.order_id   = oi.order_id
JOIN stores    s ON s.store_id   = o.store_id
JOIN regions   r ON r.region_id  = s.region_id
JOIN products  p ON p.product_id = oi.product_id;
