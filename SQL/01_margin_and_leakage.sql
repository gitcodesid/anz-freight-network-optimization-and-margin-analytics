-- Query 1: Freight Margin & Surcharge Leakage by Lane and Carrier
WITH shipment_metrics AS (
    SELECT
        consignment_id,
        ship_date,
        lane,
        carrier,
        actual_weight_kg,
        cubic_weight_kg,
        billed_weight_kg,
        expected_cost_aud,
        surcharge_aud,
        actual_billed_cost_aud,
        customer_revenue_aud,
        (customer_revenue_aud - actual_billed_cost_aud) AS gross_margin_aud,
        (actual_billed_cost_aud - expected_cost_aud) AS total_leakage_aud,
        CASE WHEN cubic_weight_kg > actual_weight_kg THEN 1 ELSE 0 END AS is_cubic_billed
    FROM consignments
)
SELECT
    lane,
    carrier,
    COUNT(*) AS shipments,
    SUM(is_cubic_billed) AS cubic_billed_count,
    ROUND(SUM(customer_revenue_aud), 2) AS total_revenue_aud,
    ROUND(SUM(actual_billed_cost_aud), 2) AS total_cost_aud,
    ROUND(SUM(gross_margin_aud), 2) AS total_margin_aud,
    ROUND(100.0 * SUM(gross_margin_aud) / NULLIF(SUM(customer_revenue_aud), 0), 2) AS margin_pct,
    ROUND(SUM(surcharge_aud), 2) AS surcharges_aud,
    ROUND(SUM(total_leakage_aud), 2) AS total_leakage_aud
FROM shipment_metrics
GROUP BY lane, carrier
ORDER BY total_leakage_aud DESC;


-- Query 2: Top 15 Worst Margin / Highest Leakage Shipments (Exception Triage Queue)
SELECT
    consignment_id,
    ship_date,
    lane,
    carrier,
    actual_weight_kg,
    cubic_weight_kg,
    surcharge_aud,
    ROUND(expected_cost_aud, 2) AS expected_cost_aud,
    ROUND(actual_billed_cost_aud, 2) AS actual_billed_cost_aud,
    ROUND(customer_revenue_aud - actual_billed_cost_aud, 2) AS gross_margin_aud,
    ROUND(actual_billed_cost_aud - expected_cost_aud, 2) AS leakage_aud
FROM consignments
ORDER BY leakage_aud DESC
LIMIT 15;