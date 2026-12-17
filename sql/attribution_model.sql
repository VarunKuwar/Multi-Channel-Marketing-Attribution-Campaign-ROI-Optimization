-- ============================================================================
-- attribution_model.sql
-- Multi-Channel Marketing Attribution, 90-Day LTV:CAC, QoQ CAC Trend & Leaky Flags
-- Engine: DuckDB SQL
-- Staging Tables Loaded by run_sql_pipeline.py:
--   stg_ad_spend, stg_user_conversions, stg_campaign_metadata
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Dimension: Date (Full 6-Month Calendar: 2026-01-01 to 2026-06-30)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_date AS
WITH spine AS (
    SELECT
        UNNEST(GENERATE_SERIES(DATE '2026-01-01', DATE '2026-06-30', INTERVAL 1 DAY))::DATE AS date
)
SELECT
    date,
    EXTRACT(YEAR FROM date)::INTEGER AS Year,
    'Q' || EXTRACT(QUARTER FROM date)::VARCHAR AS Quarter,
    EXTRACT(QUARTER FROM date)::INTEGER AS Quarter_Num,
    STRFTIME(date, '%Y-Q') || EXTRACT(QUARTER FROM date)::VARCHAR AS Year_Quarter,
    STRFTIME(date, '%b') AS Month,
    EXTRACT(MONTH FROM date)::INTEGER AS Month_Num,
    STRFTIME(date, '%Y-%m') AS Year_Month,
    EXTRACT(WEEK FROM date)::INTEGER AS Week
FROM spine
ORDER BY date;

-- ----------------------------------------------------------------------------
-- 2. Dimension: Channel (4 Paid Channels + Organic / Unattributed)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_channel AS
WITH all_channels AS (
    SELECT DISTINCT channel FROM stg_ad_spend
    UNION
    SELECT DISTINCT channel FROM stg_user_conversions
)
SELECT
    CASE channel
        WHEN 'Google Search' THEN 'CH_GS'
        WHEN 'Meta' THEN 'CH_META'
        WHEN 'YouTube Ads' THEN 'CH_YT'
        WHEN 'Email/Affiliate' THEN 'CH_EA'
        ELSE 'CH_ORG'
    END AS channel_id,
    channel AS channel_name,
    CASE
        WHEN channel = 'Organic / Unattributed' THEN 'Unpaid / Organic'
        ELSE 'Paid Acquisition'
    END AS channel_type
FROM all_channels
ORDER BY channel_id;

-- ----------------------------------------------------------------------------
-- 3. Fact: Daily Ad Spend
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE fact_ad_spend AS
SELECT
    CAST(s.date AS DATE) AS date,
    s.campaign_id,
    dc.channel_id,
    s.impressions,
    s.clicks,
    ROUND(s.spend_inr, 2) AS spend_inr
FROM stg_ad_spend s
INNER JOIN dim_channel dc
    ON s.channel = dc.channel_name
ORDER BY date, s.campaign_id;

-- ----------------------------------------------------------------------------
-- 4. Fact: User Conversions (Includes Paid + UNATTRIBUTED Organic Traffic)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE fact_conversions AS
SELECT
    u.user_id,
    CAST(u.signup_date AS DATE) AS signup_date,
    u.campaign_id,
    dc.channel_id,
    u.device_type,
    u.experiment_group,
    u.converted,
    ROUND(u.first_order_value, 2) AS first_order_value,
    u.repeat_orders_90d,
    ROUND(u.repeat_revenue_90d, 2) AS repeat_revenue_90d,
    ROUND(u.total_90d_revenue, 2) AS total_90d_revenue
FROM stg_user_conversions u
INNER JOIN dim_channel dc
    ON u.channel = dc.channel_name
ORDER BY signup_date, u.user_id;

-- ----------------------------------------------------------------------------
-- 5. Analytical Mart: Campaign Attribution (CTEs + Window Functions)
--    Evaluates paid campaigns only (excludes UNATTRIBUTED organic from ROAS)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE mart_campaign_attribution AS
WITH spend_agg AS (
    SELECT
        campaign_id,
        channel_id,
        SUM(impressions) AS impressions,
        SUM(clicks) AS clicks,
        ROUND(SUM(spend_inr), 2) AS spend_inr
    FROM fact_ad_spend
    GROUP BY campaign_id, channel_id
),
conv_agg AS (
    SELECT
        campaign_id,
        COUNT(*) AS signups,
        SUM(converted) AS new_converted_customers,
        SUM(CASE WHEN converted = 1 AND repeat_orders_90d > 0 THEN 1 ELSE 0 END) AS repeat_buyers_90d,
        ROUND(SUM(first_order_value), 2) AS first_order_revenue,
        ROUND(SUM(repeat_revenue_90d), 2) AS repeat_revenue_90d,
        ROUND(SUM(total_90d_revenue), 2) AS total_90d_revenue
    FROM fact_conversions
    WHERE campaign_id <> 'UNATTRIBUTED'
    GROUP BY campaign_id
),
campaign_kpis AS (
    SELECT
        m.campaign_id,
        m.campaign_name,
        dc.channel_id,
        dc.channel_name,
        m.campaign_objective,
        m.target_region,
        sa.impressions,
        sa.clicks,
        sa.spend_inr,
        COALESCE(ca.signups, 0) AS signups,
        COALESCE(ca.new_converted_customers, 0) AS new_converted_customers,
        COALESCE(ca.repeat_buyers_90d, 0) AS repeat_buyers_90d,
        COALESCE(ca.first_order_revenue, 0.0) AS first_order_revenue,
        COALESCE(ca.repeat_revenue_90d, 0.0) AS repeat_revenue_90d,
        COALESCE(ca.total_90d_revenue, 0.0) AS total_90d_revenue,
        -- Core Attribution Metrics
        ROUND(sa.clicks * 1.0 / NULLIF(sa.impressions, 0), 4) AS ctr,
        ROUND(sa.spend_inr / NULLIF(sa.clicks, 0), 2) AS cpc,
        ROUND(sa.spend_inr / NULLIF(ca.new_converted_customers, 0), 2) AS cac,
        ROUND(COALESCE(ca.first_order_revenue, 0.0) / NULLIF(sa.spend_inr, 0), 2) AS first_order_roas,
        ROUND(COALESCE(ca.total_90d_revenue, 0.0) / NULLIF(sa.spend_inr, 0), 2) AS roas_90d,
        ROUND(COALESCE(ca.total_90d_revenue, 0.0) / NULLIF(ca.new_converted_customers, 0), 2) AS ltv_90d,
        ROUND(
            (COALESCE(ca.total_90d_revenue, 0.0) / NULLIF(ca.new_converted_customers, 0))
            / NULLIF(sa.spend_inr / NULLIF(ca.new_converted_customers, 0), 0),
            2
        ) AS ltv_to_cac_ratio,
        ROUND(COALESCE(ca.repeat_buyers_90d, 0) * 1.0 / NULLIF(ca.new_converted_customers, 0), 4) AS repeat_purchase_rate
    FROM stg_campaign_metadata m
    INNER JOIN spend_agg sa
        ON m.campaign_id = sa.campaign_id
    INNER JOIN dim_channel dc
        ON sa.channel_id = dc.channel_id
    LEFT JOIN conv_agg ca
        ON m.campaign_id = ca.campaign_id
),
with_window_benchmarks AS (
    SELECT
        *,
        ROUND(spend_inr * 100.0 / SUM(spend_inr) OVER (), 2) AS spend_share_pct,
        ROUND(total_90d_revenue * 100.0 / SUM(total_90d_revenue) OVER (), 2) AS revenue_90d_share_pct,
        MEDIAN(signups) OVER () AS median_campaign_signups,
        RANK() OVER (ORDER BY ltv_to_cac_ratio DESC) AS efficiency_rank,
        RANK() OVER (PARTITION BY channel_name ORDER BY ltv_to_cac_ratio DESC) AS channel_rank
    FROM campaign_kpis
)
SELECT
    *,
    -- Explicit SQL Leaky Campaign Rule:
    -- High top-of-funnel signups (>= median) + near-zero 90d repeat rate (< 8%) + LTV:CAC < 1.50
    CASE
        WHEN signups >= median_campaign_signups
         AND repeat_purchase_rate < 0.08
         AND ltv_to_cac_ratio < 1.50 THEN 1
        ELSE 0
    END AS is_leaky_flag,
    CASE
        WHEN signups >= median_campaign_signups
         AND repeat_purchase_rate < 0.08
         AND ltv_to_cac_ratio < 1.50
            THEN 'Leaky: High Signups, <8% 90d Repeat & LTV:CAC < 1.5x'
        WHEN ltv_to_cac_ratio >= 5.00
            THEN 'Top Performer (Scale)'
        ELSE 'Core Performer (Healthy)'
    END AS status_flag,
    CASE
        WHEN signups >= median_campaign_signups
         AND repeat_purchase_rate < 0.08
         AND ltv_to_cac_ratio < 1.50
            THEN 'Cut 85% Spend & Sunset Discount Bait'
        WHEN ltv_to_cac_ratio >= 5.00
            THEN 'Scale Budget (+25% to +45%)'
        ELSE 'Scale Selectively (+20% to +50%)'
    END AS recommended_action
FROM with_window_benchmarks
ORDER BY ltv_to_cac_ratio DESC;

-- ----------------------------------------------------------------------------
-- 6. Dimension: Campaign (Includes Paid Campaigns + UNATTRIBUTED Organic Row)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_campaign AS
SELECT
    campaign_id,
    campaign_name,
    channel_id,
    channel_name,
    campaign_objective,
    target_region,
    is_leaky_flag,
    status_flag,
    recommended_action
FROM mart_campaign_attribution
UNION ALL
SELECT
    'UNATTRIBUTED' AS campaign_id,
    'Organic / Unattributed Traffic' AS campaign_name,
    'CH_ORG' AS channel_id,
    'Organic / Unattributed' AS channel_name,
    'Organic' AS campaign_objective,
    'Pan-India' AS target_region,
    0 AS is_leaky_flag,
    'Organic Baseline' AS status_flag,
    'Exclude from Paid ROAS' AS recommended_action
ORDER BY campaign_id;

-- ----------------------------------------------------------------------------
-- 7. Analytical Mart: Channel Performance Summary (Paid Channels + Organic Info)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE mart_channel_attribution AS
WITH paid_channel AS (
    SELECT
        channel_id,
        channel_name,
        COUNT(*) AS campaign_count,
        SUM(is_leaky_flag) AS leaky_campaign_count,
        SUM(impressions) AS impressions,
        SUM(clicks) AS clicks,
        SUM(signups) AS signups,
        SUM(new_converted_customers) AS new_converted_customers,
        SUM(repeat_buyers_90d) AS repeat_buyers_90d,
        ROUND(SUM(spend_inr), 2) AS spend_inr,
        ROUND(SUM(first_order_revenue), 2) AS first_order_revenue,
        ROUND(SUM(repeat_revenue_90d), 2) AS repeat_revenue_90d,
        ROUND(SUM(total_90d_revenue), 2) AS total_90d_revenue
    FROM mart_campaign_attribution
    GROUP BY channel_id, channel_name
)
SELECT
    *,
    ROUND(spend_inr * 100.0 / SUM(spend_inr) OVER (), 2) AS spend_share_pct,
    ROUND(total_90d_revenue * 100.0 / SUM(total_90d_revenue) OVER (), 2) AS revenue_90d_share_pct,
    ROUND(clicks * 1.0 / NULLIF(impressions, 0), 4) AS ctr,
    ROUND(spend_inr / NULLIF(clicks, 0), 2) AS cpc,
    ROUND(spend_inr / NULLIF(new_converted_customers, 0), 2) AS cac,
    ROUND(first_order_revenue / NULLIF(spend_inr, 0), 2) AS first_order_roas,
    ROUND(total_90d_revenue / NULLIF(spend_inr, 0), 2) AS roas_90d,
    ROUND(total_90d_revenue / NULLIF(new_converted_customers, 0), 2) AS ltv_90d,
    ROUND(
        (total_90d_revenue / NULLIF(new_converted_customers, 0))
        / NULLIF(spend_inr / NULLIF(new_converted_customers, 0), 0),
        2
    ) AS ltv_to_cac_ratio,
    ROUND(repeat_buyers_90d * 1.0 / NULLIF(new_converted_customers, 0), 4) AS repeat_purchase_rate,
    RANK() OVER (ORDER BY (total_90d_revenue / NULLIF(spend_inr, 0)) DESC) AS roas_rank
FROM paid_channel
ORDER BY roas_90d DESC;

-- ----------------------------------------------------------------------------
-- 8. Analytical Mart: Quarter-over-Quarter & Month-over-Month CAC Trend (LAG)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE mart_quarterly_cac_trend AS
WITH q_spend AS (
    SELECT
        dd.Year,
        dd.Quarter,
        dd.Quarter_Num,
        dd.Year_Quarter,
        SUM(f.impressions) AS impressions,
        SUM(f.clicks) AS clicks,
        ROUND(SUM(f.spend_inr), 2) AS spend_inr
    FROM fact_ad_spend f
    INNER JOIN dim_date dd
        ON f.date = dd.date
    GROUP BY dd.Year, dd.Quarter, dd.Quarter_Num, dd.Year_Quarter
),
q_conv AS (
    SELECT
        dd.Year,
        dd.Quarter_Num,
        COUNT(*) AS signups,
        SUM(fc.converted) AS new_converted_customers,
        ROUND(SUM(fc.total_90d_revenue), 2) AS total_90d_revenue
    FROM fact_conversions fc
    INNER JOIN dim_date dd
        ON fc.signup_date = dd.date
    WHERE fc.campaign_id <> 'UNATTRIBUTED'
    GROUP BY dd.Year, dd.Quarter_Num
),
q_combined AS (
    SELECT
        qs.Year,
        qs.Quarter,
        qs.Quarter_Num,
        qs.Year_Quarter,
        qs.impressions,
        qs.clicks,
        qs.spend_inr,
        qc.signups,
        qc.new_converted_customers,
        qc.total_90d_revenue,
        ROUND(qs.spend_inr / NULLIF(qc.new_converted_customers, 0), 2) AS blended_cac_inr,
        ROUND(qc.total_90d_revenue / NULLIF(qs.spend_inr, 0), 2) AS blended_90d_roas
    FROM q_spend qs
    INNER JOIN q_conv qc
        ON qs.Year = qc.Year AND qs.Quarter_Num = qc.Quarter_Num
)
SELECT
    *,
    LAG(clicks) OVER (ORDER BY Year, Quarter_Num) AS prev_quarter_clicks,
    ROUND((clicks - LAG(clicks) OVER (ORDER BY Year, Quarter_Num)) * 100.0 / NULLIF(LAG(clicks) OVER (ORDER BY Year, Quarter_Num), 0), 2) AS qoq_clicks_growth_pct,
    LAG(blended_cac_inr) OVER (ORDER BY Year, Quarter_Num) AS prev_quarter_cac_inr,
    ROUND((blended_cac_inr - LAG(blended_cac_inr) OVER (ORDER BY Year, Quarter_Num)) * 100.0 / NULLIF(LAG(blended_cac_inr) OVER (ORDER BY Year, Quarter_Num), 0), 2) AS quarter_over_quarter_cac_change_pct
FROM q_combined
ORDER BY Year, Quarter_Num;

CREATE OR REPLACE TABLE mart_monthly_cac_trend AS
WITH m_spend AS (
    SELECT
        dd.Year,
        dd.Month_Num,
        dd.Month,
        dd.Year_Month,
        SUM(f.clicks) AS clicks,
        ROUND(SUM(f.spend_inr), 2) AS spend_inr
    FROM fact_ad_spend f
    INNER JOIN dim_date dd
        ON f.date = dd.date
    GROUP BY dd.Year, dd.Month_Num, dd.Month, dd.Year_Month
),
m_conv AS (
    SELECT
        dd.Year,
        dd.Month_Num,
        COUNT(*) AS signups,
        SUM(fc.converted) AS new_converted_customers,
        ROUND(SUM(fc.total_90d_revenue), 2) AS total_90d_revenue
    FROM fact_conversions fc
    INNER JOIN dim_date dd
        ON fc.signup_date = dd.date
    WHERE fc.campaign_id <> 'UNATTRIBUTED'
    GROUP BY dd.Year, dd.Month_Num
),
m_combined AS (
    SELECT
        ms.Year,
        ms.Month_Num,
        ms.Month,
        ms.Year_Month,
        ms.clicks,
        ms.spend_inr,
        mc.signups,
        mc.new_converted_customers,
        mc.total_90d_revenue,
        ROUND(ms.spend_inr / NULLIF(mc.new_converted_customers, 0), 2) AS blended_cac_inr
    FROM m_spend ms
    INNER JOIN m_conv mc
        ON ms.Year = mc.Year AND ms.Month_Num = mc.Month_Num
)
SELECT
    *,
    LAG(blended_cac_inr) OVER (ORDER BY Year, Month_Num) AS prev_month_cac_inr,
    ROUND((blended_cac_inr - LAG(blended_cac_inr) OVER (ORDER BY Year, Month_Num)) * 100.0 / NULLIF(LAG(blended_cac_inr) OVER (ORDER BY Year, Month_Num), 0), 2) AS mom_cac_change_pct
FROM m_combined
ORDER BY Year, Month_Num;
