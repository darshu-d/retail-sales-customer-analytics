-- =====================================================================
-- Retail Sales & Customer Analytics - business questions
-- Every query reads from v_sales (one row per order line).
-- scripts/run_analysis.py splits this file on the "-- Qn." headers.
-- =====================================================================

-- Q1. Headline KPIs
SELECT
    ROUND(SUM(revenue), 2)                                        AS total_revenue,
    ROUND(SUM(profit), 2)                                         AS total_profit,
    ROUND(100.0 * SUM(profit) / SUM(revenue), 2)                  AS profit_margin_pct,
    COUNT(DISTINCT order_id)                                      AS total_orders,
    ROUND(SUM(revenue) / COUNT(DISTINCT order_id), 2)             AS avg_order_value,
    SUM(quantity)                                                 AS units_sold,
    COUNT(DISTINCT customer_id)                                   AS active_customers,
    ROUND(SUM(revenue) / COUNT(DISTINCT customer_id), 2)          AS revenue_per_customer
FROM v_sales;

-- Q2. Monthly revenue trend (MoM growth, 3-month moving average, YTD)
WITH monthly AS (
    SELECT order_month, ROUND(SUM(revenue), 2) AS revenue
    FROM v_sales
    GROUP BY order_month
)
SELECT
    order_month,
    revenue,
    LAG(revenue) OVER (ORDER BY order_month)                      AS prev_month_revenue,
    ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY order_month))
          / NULLIF(LAG(revenue) OVER (ORDER BY order_month), 0), 2) AS mom_growth_pct,
    ROUND(AVG(revenue) OVER (ORDER BY order_month
                             ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moving_avg_3m,
    SUM(revenue) OVER (PARTITION BY EXTRACT(YEAR FROM order_month)
                       ORDER BY order_month)                      AS ytd_revenue
FROM monthly
ORDER BY order_month;

-- Q3. Year-over-year revenue growth by category
WITH yearly AS (
    SELECT category,
           SUM(revenue) FILTER (WHERE EXTRACT(YEAR FROM order_date) = 2023) AS revenue_2023,
           SUM(revenue) FILTER (WHERE EXTRACT(YEAR FROM order_date) = 2024) AS revenue_2024
    FROM v_sales
    GROUP BY category
)
SELECT category,
       ROUND(revenue_2023, 2)                                     AS revenue_2023,
       ROUND(revenue_2024, 2)                                     AS revenue_2024,
       ROUND(100.0 * (revenue_2024 - revenue_2023) / revenue_2023, 2) AS yoy_growth_pct
FROM yearly
ORDER BY yoy_growth_pct DESC;

-- Q4. Category performance: revenue share, margin and rank
SELECT
    category,
    ROUND(SUM(revenue), 2)                                        AS revenue,
    ROUND(SUM(profit), 2)                                         AS profit,
    ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 2)    AS revenue_share_pct,
    ROUND(100.0 * SUM(profit) / SUM(revenue), 2)                  AS margin_pct,
    RANK() OVER (ORDER BY SUM(revenue) DESC)                      AS revenue_rank,
    RANK() OVER (ORDER BY SUM(profit) / SUM(revenue) DESC)        AS margin_rank
FROM v_sales
GROUP BY category
ORDER BY revenue_rank;

-- Q5. Top 3 products in each category
WITH product_sales AS (
    SELECT category, product_name,
           ROUND(SUM(revenue), 2) AS revenue,
           SUM(quantity)          AS units,
           DENSE_RANK() OVER (PARTITION BY category ORDER BY SUM(revenue) DESC) AS rank_in_category
    FROM v_sales
    GROUP BY category, product_name
)
SELECT category, rank_in_category, product_name, revenue, units
FROM product_sales
WHERE rank_in_category <= 3
ORDER BY category, rank_in_category;

-- Q6. Region x channel revenue with subtotals (ROLLUP)
SELECT
    COALESCE(region_name, 'All regions')                          AS region,
    COALESCE(channel, 'All channels')                             AS channel,
    ROUND(SUM(revenue), 2)                                        AS revenue,
    ROUND(SUM(profit), 2)                                         AS profit,
    COUNT(DISTINCT order_id)                                      AS orders,
    ROUND(SUM(revenue) / COUNT(DISTINCT order_id), 2)             AS avg_order_value
FROM v_sales
GROUP BY ROLLUP (region_name, channel)
ORDER BY GROUPING(region_name), region_name, GROUPING(channel), channel;

-- Q7. RFM customer segmentation
WITH rfm AS (
    SELECT customer_id,
           ('2024-12-31'::date - MAX(order_date))                 AS recency_days,
           COUNT(DISTINCT order_id)                               AS frequency,
           SUM(revenue)                                           AS monetary
    FROM v_sales
    GROUP BY customer_id
),
scored AS (
    SELECT *,
           NTILE(5) OVER (ORDER BY recency_days DESC)             AS r_score,  -- 5 = most recent
           NTILE(5) OVER (ORDER BY frequency)                     AS f_score,
           NTILE(5) OVER (ORDER BY monetary)                      AS m_score
    FROM rfm
),
segmented AS (
    SELECT *,
           CASE
               WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
               WHEN f_score >= 4 AND r_score >= 3                  THEN 'Loyal'
               WHEN r_score >= 4 AND f_score <= 2                  THEN 'New / Promising'
               WHEN r_score <= 2 AND f_score >= 3                  THEN 'At Risk'
               WHEN r_score <= 2 AND f_score <= 2                  THEN 'Hibernating'
               ELSE 'Needs Attention'
           END AS segment
    FROM scored
)
SELECT
    segment,
    COUNT(*)                                                      AS customers,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)            AS customer_share_pct,
    ROUND(AVG(recency_days), 1)                                   AS avg_recency_days,
    ROUND(AVG(frequency), 2)                                      AS avg_orders,
    ROUND(AVG(monetary), 2)                                       AS avg_revenue,
    ROUND(SUM(monetary), 2)                                       AS total_revenue,
    ROUND(100.0 * SUM(monetary) / SUM(SUM(monetary)) OVER (), 2)  AS revenue_share_pct
FROM segmented
GROUP BY segment
ORDER BY total_revenue DESC;

-- Q8. Revenue concentration by customer quintile
WITH customer_revenue AS (
    SELECT customer_id, SUM(revenue) AS revenue
    FROM v_sales
    GROUP BY customer_id
),
quintiles AS (
    SELECT *, NTILE(5) OVER (ORDER BY revenue DESC) AS quintile
    FROM customer_revenue
)
SELECT
    'Q' || quintile || ' (top ' || ((quintile - 1) * 20) || '-' || (quintile * 20) || '%)' AS customer_quintile,
    COUNT(*)                                                      AS customers,
    ROUND(SUM(revenue), 2)                                        AS revenue,
    ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 2)    AS revenue_share_pct,
    ROUND(100.0 * SUM(SUM(revenue)) OVER (ORDER BY quintile)
          / SUM(SUM(revenue)) OVER (), 2)                         AS cumulative_share_pct
FROM quintiles
GROUP BY quintile
ORDER BY quintile;

-- Q9. Monthly cohort retention (2023 cohorts, months 0-6)
WITH first_purchase AS (
    SELECT customer_id, MIN(order_month) AS cohort_month
    FROM v_sales
    GROUP BY customer_id
),
activity AS (
    SELECT DISTINCT s.customer_id, f.cohort_month,
           (EXTRACT(YEAR FROM s.order_month) - EXTRACT(YEAR FROM f.cohort_month)) * 12
         + (EXTRACT(MONTH FROM s.order_month) - EXTRACT(MONTH FROM f.cohort_month)) AS month_number
    FROM v_sales s
    JOIN first_purchase f USING (customer_id)
),
cohort_size AS (
    SELECT cohort_month, COUNT(*) AS customers
    FROM first_purchase
    GROUP BY cohort_month
)
SELECT
    a.cohort_month,
    c.customers                                                   AS cohort_size,
    ROUND(100.0 * COUNT(*) FILTER (WHERE month_number = 1) / c.customers, 1) AS m1_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE month_number = 2) / c.customers, 1) AS m2_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE month_number = 3) / c.customers, 1) AS m3_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE month_number = 4) / c.customers, 1) AS m4_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE month_number = 5) / c.customers, 1) AS m5_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE month_number = 6) / c.customers, 1) AS m6_pct
FROM activity a
JOIN cohort_size c USING (cohort_month)
WHERE a.cohort_month < DATE '2024-01-01'
GROUP BY a.cohort_month, c.customers
ORDER BY a.cohort_month;

-- Q10. Repeat-purchase rate and average days between orders
WITH customer_orders AS (
    SELECT DISTINCT customer_id, order_id, order_date
    FROM v_sales
),
gaps AS (
    SELECT customer_id,
           order_date - LAG(order_date) OVER (PARTITION BY customer_id
                                              ORDER BY order_date, order_id) AS days_since_prev
    FROM customer_orders
),
per_customer AS (
    SELECT customer_id, COUNT(*) AS orders
    FROM customer_orders
    GROUP BY customer_id
)
SELECT
    (SELECT COUNT(*) FROM per_customer)                           AS customers,
    (SELECT COUNT(*) FROM per_customer WHERE orders > 1)          AS repeat_customers,
    ROUND(100.0 * (SELECT COUNT(*) FROM per_customer WHERE orders > 1)
          / (SELECT COUNT(*) FROM per_customer), 2)               AS repeat_rate_pct,
    ROUND((SELECT AVG(orders) FROM per_customer), 2)              AS avg_orders_per_customer,
    ROUND((SELECT AVG(days_since_prev) FROM gaps
           WHERE days_since_prev IS NOT NULL), 1)                 AS avg_days_between_orders,
    (SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY days_since_prev)
     FROM gaps WHERE days_since_prev IS NOT NULL)                 AS median_days_between_orders;
