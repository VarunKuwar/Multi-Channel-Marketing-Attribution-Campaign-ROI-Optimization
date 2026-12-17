# Multi-Channel Marketing Attribution & Campaign ROI Optimization

An end-to-end **Analytics Engineering & Business Intelligence** project diagnosing a **+23.9% Quarter-over-Quarter Customer Acquisition Cost (CAC) spike** for a D2C e-commerce brand spending **~₹15,00,000 (~$18,000)/month** across **Google Search**, **Meta**, **YouTube Ads**, and **Email/Affiliate**.

The pipeline ingests 6 months (`2026-01-01` to `2026-06-30`) of intentionally messy raw marketing logs, standardizes them in Python, validates a landing-page A/B experiment using a **SciPy two-proportion Z-test**, executes a **DuckDB SQL** attribution model (CTEs + Window Functions) to evaluate **ROAS**, **CAC**, **90-Day LTV:CAC**, and **"leaky" campaign flags**, and exports a **Power BI–ready Star Schema**.

---

## Business Problem & Objectives

Between `2026-Q1` and `2026-Q2`, paid ad clicks grew **+26.9%**, yet blended CAC spiked **+23.9%** (`₹543 → ₹673`). Leadership lacked cohort visibility to separate **high-retention repeat buyers** from **one-time discount hunters**.

**Core Objectives:**
1. Evaluate channel- and campaign-level **First-Order ROAS**, **90-Day ROAS**, **CAC**, and **90-Day LTV:CAC** while isolating unattributed organic traffic.
2. Validate statistical significance of the landing-page **A/B test** (`Control` vs. `Variant_B`).
3. Flag **"leaky" campaigns** (above-median signups, near-zero 90-day repeat purchases, and `LTV:CAC < 1.50`).
4. Deliver a **budget-neutral ₹15L/month reallocation plan** to lower blended CAC without sacrificing revenue.

---

## Architecture & Pipeline

```text
  data/raw/ (ad_spend_logs.csv, user_conversions.csv, campaign_metadata.csv)
       │
       ▼  [src/clean_and_ab_test.py]  ──► Pandas cleaning, USD->INR (@83.33), UNATTRIBUTED isolation + SciPy Z-Test
  data/cleaned/ + outputs/ab_test_summary.{json,csv}
       │
       ▼  [src/run_sql_pipeline.py + sql/attribution_model.sql]  ──► DuckDB CTEs & Window Functions
  ┌────────────────────────────────────────────────┬─────────────────────────────────────────┐
  ▼                                                ▼                                         ▼
data/powerbi_star_schema/                    outputs/executive_summary.md           powerbi/
(dim_date, dim_campaign, dim_channel,        (Auto-generated KPIs, A/B stats,       (dax_measures.dax,
 fact_ad_spend, fact_conversions,             & ₹15L/mo reallocation simulator)      theme.json,
 mart_campaign_attribution)                                                          POWER_BI_BUILD_GUIDE.md)
```

---

## Key Findings (Pipeline-Verified)

> All metrics below reconcile directly with [`outputs/executive_summary.md`](outputs/executive_summary.md) across **₹8,968,011** ($107,620) 6-month paid spend (**₹1,494,668/month**) and **14,832 paid conversions** (**14,852 unattributed organic signups** isolated separately under `UNATTRIBUTED`).

### 1. Quarter-over-Quarter CAC Spike (`2026-Q1` vs. `2026-Q2`)
| Quarter | Spend (INR) | Clicks | QoQ Click Growth | Signups | New Buyers | Blended CAC | QoQ CAC Change | 90d ROAS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026-Q1` | ₹4,235,579 | 266,807 | Baseline | 61,711 | 7,798 | ₹543 | **Baseline** | 5.92x |
| `2026-Q2` | ₹4,732,432 | 338,600 | +26.9% | 86,809 | 7,034 | ₹673 | **+23.9%** | 4.43x |

### 2. Paid Channel Performance Comparison
| Channel | Spend (INR) | CTR | CPC | New Buyers | CAC | 1st-Order ROAS | 90d ROAS | 90d LTV | LTV:CAC | Repeat Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Email/Affiliate | ₹1,304,657 | 1.38% | ₹11 | 4,001 | ₹326 | 6.47x | 11.06x | ₹3,605 | **11.06x** | 41.6% |
| Google Search | ₹2,523,703 | 2.37% | ₹25 | 4,519 | ₹558 | 3.81x | 6.01x | ₹3,356 | **6.01x** | 37.9% |
| Meta | ₹3,143,821 | 1.38% | ₹14 | 4,432 | ₹709 | 2.66x | 3.85x | ₹2,728 | **3.85x** | 27.9% |
| YouTube Ads | ₹1,995,831 | 1.38% | ₹12 | 1,880 | ₹1,062 | 1.68x | 2.18x | ₹2,318 | **2.18x** | 20.1% |

### 3. "Leaky" Campaigns Flagged (`30.3%` of Spend)
SQL rule `signups >= median_campaign_signups AND repeat_purchase_rate < 8% AND ltv_to_cac_ratio < 1.50` flagged 3 campaigns absorbing **₹2,714,197** while returning **₹1,975,191** in 90-day revenue:
- **`Aff_Coupon_Aggregator_Blasts`** (`Email/Affiliate`): ₹402,652 spend | 13,399 signups | ₹1,295 CAC | **1.6% repeat rate** | **0.85x** LTV:CAC
- **`Meta_Broad_Flash50_Discount`** (`Meta`): ₹1,228,197 spend | 35,633 signups | ₹1,531 CAC | **2.5% repeat rate** | **0.74x** LTV:CAC
- **`YT_Skippable_Broad_Giveaway`** (`YouTube Ads`): ₹1,083,349 spend | 37,662 signups | ₹1,731 CAC | **2.2% repeat rate** | **0.66x** LTV:CAC

### 4. Landing Page A/B Test (`Control` vs. `Variant_B`)
- **Overall Conversion:** `Control` = **9.06%** (`7,385 / 81,512`) vs. `Variant_B` = **11.50%** (`9,416 / 81,860`)
- **Statistical Test:** **+26.96% relative lift** (`+2.44pp`), `Z = 16.2513`, `p < 0.00000001`, 95% CI `[+2.15pp, +2.74pp]`, Verdict: **PASS (Statistically Significant)** across overall traffic, Mobile (`+27.75%`), Desktop (`+23.97%`), Tablet (`+35.93%`), and every channel.

### 5. ₹15L/Month Budget Reallocation Plan (Budget-Neutral)
Cutting **85%** of spend from the 3 leaky campaigns frees **₹384,511/month**, reinvested into high-LTV Search, Retargeting, Creator, and Affiliate campaigns (with a conservative 10% marginal CAC inflation buffer on newly scaled spend):

| Campaign | Channel | Current / Mo | Recommended / Mo | Delta | Delta % |
|---|---|---:|---:|---:|---:|
| `GS_NonBrand_Skincare_Core` | Google Search | ₹169,499 | ₹246,407 | +₹76,908 | +45.4% |
| `Meta_Lookalike_HighLTV` | Meta | ₹178,010 | ₹248,964 | +₹70,954 | +39.9% |
| `YT_Creator_Routine_Reviews` | YouTube Ads | ₹152,080 | ₹215,814 | +₹63,733 | +41.9% |
| `GS_Shopping_Bestsellers` | Google Search | ₹116,528 | ₹160,618 | +₹44,090 | +37.8% |
| `Meta_DPA_Retargeting` | Meta | ₹141,261 | ₹180,814 | +₹39,553 | +28.0% |
| `Aff_Editorial_Wellness_Partners` | Email/Affiliate | ₹87,703 | ₹124,538 | +₹36,835 | +42.0% |
| `GS_Brand_Exact_Search` | Google Search | ₹134,590 | ₹168,238 | +₹33,648 | +25.0% |
| `Email_VIP_Referral_Winback` | Email/Affiliate | ₹62,631 | ₹81,421 | +₹18,789 | +30.0% |
| `Aff_Coupon_Aggregator_Blasts` | Email/Affiliate | ₹67,109 | ₹10,066 | -₹57,042 | -85.0% |
| `YT_Skippable_Broad_Giveaway` | YouTube Ads | ₹180,558 | ₹27,084 | -₹153,474 | -85.0% |
| `Meta_Broad_Flash50_Discount` | Meta | ₹204,699 | ₹30,705 | -₹173,995 | -85.0% |

| Scenario | Monthly Spend | Monthly Buyers | Blended CAC | Monthly 90d Revenue |
|---|---:|---:|---:|---:|
| **Current Baseline (50/50 A/B)** | ₹1,494,668 | 2,472.0 | ₹605 | ₹7,673,325 |
| **Scenario A: Reallocation Only** | ₹1,494,668 | 2,918.6 (+18.1%) | **₹512 (-15.3%)** | ₹9,684,617 (+26.2%) |
| **Scenario B: Reallocation + 100% `Variant_B`** | ₹1,494,668 | 3,264.5 (+32.1%) | **₹458 (-24.3%)** | ₹10,832,683 (+41.2%) |

---

## Repository Structure

```text
marketing-roi-attribution/
├── data/
│   ├── raw/                  # ad_spend_logs.csv, user_conversions.csv, campaign_metadata.csv
│   ├── cleaned/              # Standardized CSVs, quality audit, marts & reallocation plan
│   └── powerbi_star_schema/  # dim_date, dim_campaign, dim_channel, fact_ad_spend, fact_conversions, mart_campaign_attribution
├── src/
│   ├── generate_data.py      # 6-month synthetic messy data generator
│   ├── clean_and_ab_test.py  # Pandas standardization + SciPy two-proportion Z-test
│   └── run_sql_pipeline.py   # DuckDB SQL pipeline + Star Schema export + summary generator
├── sql/
│   └── attribution_model.sql # CTEs & Window Functions for KPIs, QoQ CAC & leaky flags
├── powerbi/
│   ├── dax_measures.dax      # Copy-paste DAX measures using DIVIDE()
│   ├── theme.json            # Executive Power BI color theme
│   └── POWER_BI_BUILD_GUIDE.md # Star Schema wiring & 1-page dashboard wireframe
├── outputs/
│   ├── ab_test_summary.csv   # Segmented Z-test results
│   ├── ab_test_summary.json  # Machine-readable A/B test output
│   └── executive_summary.md  # Auto-generated report & reallocation plan
├── requirements.txt
└── README.md
```

---

## Reproduce & Open in Power BI Desktop

```bash
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # Windows PowerShell

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run pipeline end-to-end
python src/generate_data.py
python src/clean_and_ab_test.py
python src/run_sql_pipeline.py
```

To build the dashboard in **Power BI Desktop**:
1. Go to **View -> Themes -> Browse for themes** and load [`powerbi/theme.json`](powerbi/theme.json).
2. Use **Get Data -> Text/CSV** to import all files from `data/powerbi_star_schema/`.
3. Follow [`powerbi/POWER_BI_BUILD_GUIDE.md`](powerbi/POWER_BI_BUILD_GUIDE.md) to wire the Star Schema relationships, paste [`powerbi/dax_measures.dax`](powerbi/dax_measures.dax), and assemble the 1-page executive wireframe.
