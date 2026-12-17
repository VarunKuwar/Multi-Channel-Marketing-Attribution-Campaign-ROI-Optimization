# Executive Summary: Multi-Channel Marketing Attribution & ROI Optimization

**Analysis Window:** 6 Months (`2026-01-01` to `2026-06-30`: `2026-Q1` vs. `2026-Q2`) with 90-day post-signup LTV tracking  
**FX Rate:** `1 USD = ₹83.33` | **Avg Monthly Paid Spend:** ~₹15,00,000 (~$18,000/month)  

---

## 1. Key Executive Findings

- **6-Month Paid Portfolio:** Total cleaned ad spend was **₹8,968,011** ($107,620), averaging **₹1,494,668/month** ($17,937/mo), acquiring **14,832 paid customers** and **₹46,039,950** in 90-day revenue.
- **QoQ CAC Spike Diagnosed:** From **2026-Q1** to **2026-Q2**, paid clicks grew **+26.9%** (266,807 → 338,600), while blended CAC jumped **+23.9%** (**₹543 → ₹673**). The spike was caused by scaling top-of-funnel discount/giveaway campaigns that attracted one-time bargain hunters instead of repeat buyers.
- **Blended Paid KPIs (6-Month):** Blended CAC = **₹605**, First-Order ROAS = **3.32x**, 90d Cohort ROAS = **5.13x**, 90d LTV = **₹3,104**, 90d LTV:CAC = **5.13x**, 90d Repeat Purchase Rate = **33.6%**.
- **Organic Isolation:** **14,852 unattributed signups** (**1,969 buyers**, **₹6,466,283** 90d revenue) were isolated under `UNATTRIBUTED` / `Organic / Unattributed` so organic demand never inflates paid ROAS.
- **Leaky Spend Identified:** **3 leaky campaigns** absorbed **₹2,714,197** (**30.3%** of 6-month spend) while returning only **₹1,975,191** in 90-day revenue (`< 3%` repeat purchase rate and `< 1.50x` LTV:CAC).
- **A/B Test Winner (`Variant_B`):** Two-proportion Z-test across **163,372 users** confirms `Variant_B` lifted conversion from **9.06%** to **11.50%** (**+26.96% relative lift**, `Z = 16.2513`, `p = 0.00000000`, 95% CI: `[+2.15pp, +2.74pp]`, Verdict: **PASS (Statistically Significant)**).
- **Budget Reallocation Impact:** Reallocating 85% of leaky campaign spend into top-performing Search, Retargeting, Creator, and Affiliate campaigns lowers blended CAC by **-15.3%** (**₹605 → ₹512**) and increases monthly 90-day revenue by **+26.2%** at constant spend. Pairing reallocation with 100% `Variant_B` rollout cuts CAC by **-24.3%** (to **₹458**) and lifts 90-day revenue **+41.2%**.

---

## 2. Quarter-over-Quarter & Monthly CAC Trend

| Quarter | Spend (INR) | Clicks | QoQ Click Growth | Signups | New Buyers | Blended CAC | QoQ CAC Change | 90d ROAS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-Q1 | ₹4,235,579 | 266,807 | Baseline | 61,711 | 7,798 | ₹543 | **Baseline** | 5.92x |
| 2026-Q2 | ₹4,732,432 | 338,600 | +26.9% | 86,809 | 7,034 | ₹673 | **+23.9%** | 4.43x |

| Month | Spend (INR) | Clicks | Signups | New Buyers | Blended CAC | MoM CAC Change |
|---|---:|---:|---:|---:|---:|---:|
| 2026-01 (Jan) | ₹1,409,693 | 89,006 | 20,624 | 2,601 | ₹542 | — |
| 2026-02 (Feb) | ₹1,418,123 | 89,372 | 20,573 | 2,642 | ₹537 | -1.0% |
| 2026-03 (Mar) | ₹1,407,763 | 88,429 | 20,514 | 2,555 | ₹551 | +2.6% |
| 2026-04 (Apr) | ₹1,575,841 | 113,063 | 28,956 | 2,333 | ₹675 | +22.6% |
| 2026-05 (May) | ₹1,580,998 | 112,783 | 29,133 | 2,306 | ₹686 | +1.5% |
| 2026-06 (Jun) | ₹1,575,593 | 112,754 | 28,720 | 2,395 | ₹658 | -4.0% |

---

## 3. Channel-Level Attribution Summary (Paid Channels)

| Channel | Spend (INR) | Spend Share | CTR | CPC | New Buyers | CAC | 1st-Order ROAS | 90d ROAS | 90d LTV | LTV:CAC | Repeat Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Email/Affiliate | ₹1,304,657 | 14.6% | 1.38% | ₹11 | 4,001 | ₹326 | 6.47x | 11.06x | ₹3,605 | **11.06x** | 41.6% |
| Google Search | ₹2,523,703 | 28.1% | 2.37% | ₹25 | 4,519 | ₹558 | 3.81x | 6.01x | ₹3,356 | **6.01x** | 37.9% |
| Meta | ₹3,143,821 | 35.1% | 1.38% | ₹14 | 4,432 | ₹709 | 2.66x | 3.85x | ₹2,728 | **3.85x** | 27.9% |
| YouTube Ads | ₹1,995,831 | 22.3% | 1.38% | ₹12 | 1,880 | ₹1,062 | 1.68x | 2.18x | ₹2,318 | **2.18x** | 20.1% |

---

## 4. Campaign-Level Performance & Leaky Campaign Audit

SQL flagging rule: `signups >= median_campaign_signups` AND `repeat_purchase_rate < 8%` AND `ltv_to_cac_ratio < 1.50`.

| Rank | Campaign | Channel | Spend (INR) | Signups | Buyers | CAC | 1st-Order ROAS | 90d ROAS | Repeat % | LTV:CAC | Flag |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | `Email_VIP_Referral_Winback` | Email/Affiliate | ₹375,789 | 7,462 | 2,047 | ₹184 | 12.26x | 22.13x | 47.9% | 22.13x | Healthy |
| 2 | `Aff_Editorial_Wellness_Partners` | Email/Affiliate | ₹526,216 | 7,254 | 1,643 | ₹320 | 6.66x | 10.96x | 41.4% | 10.96x | Healthy |
| 3 | `GS_Brand_Exact_Search` | Google Search | ₹807,542 | 7,687 | 1,960 | ₹412 | 5.37x | 9.23x | 43.7% | 9.23x | Healthy |
| 4 | `Meta_DPA_Retargeting` | Meta | ₹847,564 | 9,423 | 2,262 | ₹375 | 5.59x | 8.83x | 37.5% | 8.83x | Healthy |
| 5 | `GS_Shopping_Bestsellers` | Google Search | ₹699,165 | 5,647 | 1,133 | ₹617 | 3.27x | 4.74x | 33.2% | 4.74x | Healthy |
| 6 | `GS_NonBrand_Skincare_Core` | Google Search | ₹1,016,995 | 7,197 | 1,426 | ₹713 | 2.94x | 4.32x | 33.6% | 4.32x | Healthy |
| 7 | `YT_Creator_Routine_Reviews` | YouTube Ads | ₹912,482 | 8,267 | 1,254 | ₹728 | 2.90x | 3.99x | 28.9% | 3.99x | Healthy |
| 8 | `Meta_Lookalike_HighLTV` | Meta | ₹1,068,059 | 8,889 | 1,368 | ₹781 | 2.55x | 3.45x | 26.8% | 3.45x | Healthy |
| 9 | `Aff_Coupon_Aggregator_Blasts` | Email/Affiliate | ₹402,652 | 13,399 | 311 | ₹1,295 | 0.84x | 0.85x | 1.6% | 0.85x | LEAKY |
| 10 | `Meta_Broad_Flash50_Discount` | Meta | ₹1,228,197 | 35,633 | 802 | ₹1,531 | 0.73x | 0.74x | 2.5% | 0.74x | LEAKY |
| 11 | `YT_Skippable_Broad_Giveaway` | YouTube Ads | ₹1,083,349 | 37,662 | 626 | ₹1,731 | 0.65x | 0.66x | 2.2% | 0.66x | LEAKY |

---

## 5. Landing Page A/B Test Results (`Control` vs. `Variant_B`)

| Segment Type | Segment | Control CVR | Variant_B CVR | Rel Lift | Z-Stat | p-value | 95% CI (pp) | Verdict |
|---|---|---:|---:|---:|---:|---:|---|---|
| Overall | All Traffic | 9.06% | 11.50% | +26.96% | 16.251 | 0.000000 | [+2.15, +2.74] | PASS (Statistically Significant) |
| Traffic_Type | Paid Campaigns Only | 8.79% | 11.18% | +27.16% | 15.343 | 0.000000 | [+2.08, +2.69] | PASS (Statistically Significant) |
| Device | Mobile | 8.66% | 11.07% | +27.75% | 13.222 | 0.000000 | [+2.05, +2.76] | PASS (Statistically Significant) |
| Device | Desktop | 10.15% | 12.58% | +23.97% | 8.214 | 0.000000 | [+1.85, +3.01] | PASS (Statistically Significant) |
| Device | Tablet | 8.30% | 11.28% | +35.93% | 4.963 | 0.000001 | [+1.81, +4.16] | PASS (Statistically Significant) |
| Channel | Email/Affiliate | 12.57% | 15.90% | +26.51% | 7.998 | 0.000000 | [+2.52, +4.15] | PASS (Statistically Significant) |
| Channel | Google Search | 19.15% | 24.79% | +29.50% | 9.765 | 0.000000 | [+4.52, +6.78] | PASS (Statistically Significant) |
| Channel | Meta | 7.33% | 9.09% | +24.01% | 7.444 | 0.000000 | [+1.30, +2.22] | PASS (Statistically Significant) |
| Channel | Organic / Unattributed | 11.75% | 14.78% | +25.77% | 5.440 | 0.000000 | [+1.94, +4.12] | PASS (Statistically Significant) |
| Channel | YouTube Ads | 3.62% | 4.57% | +26.06% | 5.106 | 0.000000 | [+0.58, +1.31] | PASS (Statistically Significant) |

---

## 6. Monthly Budget Reallocation Plan (~₹15L/Month Budget-Neutral)

Keeping average monthly paid spend constant at **₹1,494,668/month** ($17,937/mo), cutting 85% of spend from the 3 leaky campaigns reallocates **₹384,511/month** into high-LTV campaigns (modeled with a 10% marginal CAC inflation buffer on scaled spend):

| Campaign | Channel | Current / Mo | Recommended / Mo | Delta | Delta % | Current Buyers/Mo | Proj Buyers/Mo (Realloc) | Proj Buyers/Mo (Realloc + Variant_B) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `GS_NonBrand_Skincare_Core` | Google Search | ₹169,499 | ₹246,407 | +₹76,908 | +45.4% | 237.7 | 335.7 | 375.5 |
| `Meta_Lookalike_HighLTV` | Meta | ₹178,010 | ₹248,964 | +₹70,954 | +39.9% | 228.0 | 310.6 | 347.4 |
| `YT_Creator_Routine_Reviews` | YouTube Ads | ₹152,080 | ₹215,814 | +₹63,733 | +41.9% | 209.0 | 288.6 | 322.8 |
| `GS_Shopping_Bestsellers` | Google Search | ₹116,528 | ₹160,618 | +₹44,090 | +37.8% | 188.8 | 253.8 | 283.9 |
| `Meta_DPA_Retargeting` | Meta | ₹141,261 | ₹180,814 | +₹39,553 | +28.0% | 377.0 | 473.0 | 529.0 |
| `Aff_Editorial_Wellness_Partners` | Email/Affiliate | ₹87,703 | ₹124,538 | +₹36,835 | +42.0% | 273.8 | 378.4 | 423.2 |
| `GS_Brand_Exact_Search` | Google Search | ₹134,590 | ₹168,238 | +₹33,648 | +25.0% | 326.7 | 400.9 | 448.4 |
| `Email_VIP_Referral_Winback` | Email/Affiliate | ₹62,631 | ₹81,421 | +₹18,789 | +30.0% | 341.2 | 434.2 | 485.7 |
| `Aff_Coupon_Aggregator_Blasts` | Email/Affiliate | ₹67,109 | ₹10,066 | -₹57,042 | -85.0% | 51.8 | 7.8 | 8.7 |
| `YT_Skippable_Broad_Giveaway` | YouTube Ads | ₹180,558 | ₹27,084 | -₹153,474 | -85.0% | 104.3 | 15.6 | 17.5 |
| `Meta_Broad_Flash50_Discount` | Meta | ₹204,699 | ₹30,705 | -₹173,995 | -85.0% | 133.7 | 20.0 | 22.4 |

### Expected Portfolio Impact (Monthly)

| Scenario | Monthly Spend | Monthly Buyers | Blended CAC | Monthly 90d Revenue |
|---|---:|---:|---:|---:|
| **Current Baseline (50/50 A/B)** | ₹1,494,668 | 2,472.0 | ₹605 | ₹7,673,325 |
| **Scenario A: Budget Reallocation Only** | ₹1,494,668 | 2,918.6 (+18.1%) | **₹512 (-15.3%)** | ₹9,684,617 (+26.2%) |
| **Scenario B: Reallocation + 100% `Variant_B`** | ₹1,494,668 | 3,264.5 (+32.1%) | **₹458 (-24.3%)** | ₹10,832,683 (+41.2%) |

---

## 7. Data Quality Audit

| Table | Raw Rows | Cleaned Rows | Duplicates Removed | Missing Dates Dropped | Invalid/Neg Removed | Notes |
|---|---:|---:|---:|---:|---:|---|
| `ad_spend_logs` | 2,018 | 1,979 | 22 | 12 | 5 | 324 USD rows converted to INR @ 83.33 |
| `user_conversions` | 163,407 | 163,372 | 35 | 0 | 0 | 14,852 null campaign_id mapped to UNATTRIBUTED |
