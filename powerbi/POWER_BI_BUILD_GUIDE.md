# Power BI Build Guide: Multi-Channel Marketing Attribution & ROI Dashboard

Assemble a polished, executive 1-page Power BI Desktop dashboard in under 15 minutes using the Star Schema in `data/powerbi_star_schema/`, `powerbi/theme.json`, and `powerbi/dax_measures.dax`.

---

## 1. Exact `Get Data` Import Order (`Get Data -> Text/CSV`)

Import the tables from `data/powerbi_star_schema/` in this exact sequence:
1. `dim_date.csv` (Calendar Dimension: `2026-01-01` to `2026-06-30`)
2. `dim_channel.csv` (Channel Dimension: 4 Paid Channels + Organic / Unattributed)
3. `dim_campaign.csv` (Campaign Dimension + `is_leaky_flag`, `status_flag`, `recommended_action`)
4. `fact_ad_spend.csv` (Daily Ad Spend, Impressions, Clicks)
5. `fact_conversions.csv` (User Signups, A/B Group, Device Type, First-Order & 90d Repeat Revenue)
6. `mart_campaign_attribution.csv` *(Optional validation/benchmark table; keep disconnected from the Star Schema or use for QA reconciliation)*

### Power Query Pre-Load Checklist
- Set `dim_date[date]`, `fact_ad_spend[date]`, and `fact_conversions[signup_date]` to **Date** type.
- Right-click `dim_date` -> **Mark as date table** -> select `dim_date[date]`.
- Select `dim_date[Month]` -> **Sort by column** -> `dim_date[Month_Num]`.
- Format currency columns (`spend_inr`, `first_order_value`, `repeat_revenue_90d`, `total_90d_revenue`) as Decimal Number (`₹#,##0`).

---

## 2. Exact Model View Star Schema Relationships

Configure **Single-direction (`1 -> *`)** relationships in Model View:

| From (1-Side) | To (*-Side) | Cardinality | Cross-Filter | Active |
|---|---|---|---|---|
| `dim_date[date]` | `fact_ad_spend[date]` | 1 : * | Single | Yes |
| `dim_date[date]` | `fact_conversions[signup_date]` | 1 : * | Single | Yes |
| `dim_channel[channel_id]` | `dim_campaign[channel_id]` | 1 : * | Single | Yes |
| `dim_campaign[campaign_id]` | `fact_ad_spend[campaign_id]` | 1 : * | Single | Yes |
| `dim_campaign[campaign_id]` | `fact_conversions[campaign_id]` | 1 : * | Single | Yes |

> **Why route `dim_channel` through `dim_campaign` instead of linking directly to both fact tables?** Single-path snowflaking (`dim_channel -> dim_campaign -> fact_*`) guarantees zero ambiguous filter paths while allowing `dim_channel[channel_name]` to filter both spend and conversions seamlessly. *(Ensure `dim_channel` does not have a direct active link to `fact_ad_spend` or `fact_conversions`.)*

---

## 3. Apply Theme & Load DAX Measures

1. **Load Theme:** `View -> Themes -> Browse for themes -> select powerbi/theme.json`.
2. **Create `_Measures` Table:** `Home -> Enter Data -> Name: _Measures -> Load`.
3. **Add Measures:** Paste all measures from `powerbi/dax_measures.dax` into `_Measures`.
   - Format `Total Spend (INR)`, `Total Revenue (90d)`, `Overall CAC`, `90-Day LTV`, `CPC`, `Leaky Campaign Spend` as `₹#,##0`.
   - Format `Blended ROAS`, `First-Order ROAS`, `LTV:CAC Ratio` as `0.00"x"`.
   - Format `CTR %`, `Repeat Purchase Rate %`, `QoQ CAC Change %`, `A/B Test Conversion Lift %`, `Control CVR %`, `Variant_B CVR %` as `0.0%` or `0.00%`.
4. Hide `_Measures[Column1]` so `_Measures` displays as a clean measure group.

---

## 4. 1-Page Executive Dashboard Wireframe (`1280 × 720`)

```text
+---------------------------------------------------------------------------------------------------+
| TITLE: Multi-Channel Marketing Attribution & Campaign ROI Optimization                            |
| HEADER SLICERS: [Date Range (dim_date[date])]  [Device Type]  [Campaign Objective]  [Target Region]|
+-------------------+-------------------+-------------------+-------------------+-------------------+
| KPI CARD 1        | KPI CARD 2        | KPI CARD 3        | KPI CARD 4        | KPI CARD 5        |
| Total Spend       | Blended 90d ROAS  | Overall CAC       | 90d LTV:CAC Ratio | A/B Test Lift %   |
| [Total Spend(INR)]| [Blended ROAS]    | + [QoQ CAC Change]| [LTV:CAC Ratio]   | + [A/B Verdict]   |
+-------------------+-------------------+-------------------+-------------------+-------------------+
| MIDDLE LEFT (50% Width)                           | MIDDLE RIGHT (50% Width)                      |
| Clustered Column & Line Combo Chart:              | Scatter Plot:                                 |
| Spend & 90d Revenue by Channel (Column Y-axis)    | X-axis: [Overall CAC]                         |
| vs. [Blended ROAS] or [Overall CAC] (Line Y-axis) | Y-axis: [90-Day LTV]                          |
| Filter: dim_channel[channel_name] <> Organic      | Size: [Total Spend (INR)], Legend: Channel    |
|                                                   | Details: dim_campaign[campaign_name]          |
|                                                   | (Add constant line at LTV:CAC / Leaky zone)   |
+---------------------------------------------------+-----------------------------------------------+
| BOTTOM LEFT (55% Width)                           | BOTTOM RIGHT (45% Width)                      |
| Table with Conditional Formatting:                | Clustered Bar Chart:                          |
| Top Leaky Campaigns to Pause / Cut                | A/B Test Conversion Rate by Device Type       |
| Filter: dim_campaign[is_leaky_flag] = 1           | Y-axis: fact_conversions[device_type]         |
| Cols: Campaign, Spend, Signups, Repeat Rate %,    | Values: [Control CVR %], [Variant_B CVR %]    |
|       LTV:CAC Ratio, Status Flag                  | Subtitle: [A/B Z-Statistic] & Significance    |
+---------------------------------------------------+-----------------------------------------------+
```

### Visual Polish Tips
- **Header Slicers:** Set all 4 slicers (`dim_date[date]` Between, `fact_conversions[device_type]` Dropdown, `dim_campaign[campaign_objective]` Dropdown, `dim_campaign[target_region]` Dropdown) to a compact top bar.
- **Middle Left Combo Chart:** Filter visual-level `dim_campaign[campaign_id] <> "UNATTRIBUTED"` so `Organic / Unattributed` does not appear as a zero-spend bar alongside the 4 paid channels.
- **Middle Right Scatter Plot:** Put `dim_campaign[campaign_name]` in **Values/Details**, `dim_channel[channel_name]` in **Legend**, `[Overall CAC]` on X-axis, `[90-Day LTV]` on Y-axis, `[Total Spend (INR)]` in **Size**. Leaky campaigns clearly cluster in the bottom-right high-CAC / low-LTV quadrant.
- **Bottom Left Leaky Table:** Filter `dim_campaign[is_leaky_flag] = 1` and apply conditional formatting on `LTV:CAC Ratio` and `Repeat Purchase Rate %` using `[Leaky Status Color]` (`#DC2626`).
