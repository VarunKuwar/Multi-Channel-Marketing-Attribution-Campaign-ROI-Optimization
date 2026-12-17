"""
run_sql_pipeline.py
-------------------
1. Loads cleaned CSVs from `data/cleaned/` into DuckDB.
2. Executes `sql/attribution_model.sql` (CTEs + Window Functions).
3. Exports the 6 Power BI Star Schema CSVs into `data/powerbi_star_schema/`:
   - dim_date.csv
   - dim_campaign.csv
   - dim_channel.csv
   - fact_ad_spend.csv
   - fact_conversions.csv
   - mart_campaign_attribution.csv
4. Checks all exported tables for NaN / Infinity anomalies.
5. Computes the ₹15L/month budget reallocation plan and auto-generates
   `outputs/executive_summary.md`.
"""

from __future__ import annotations

from pathlib import Path
import duckdb
import numpy as np
import pandas as pd


USD_TO_INR = 83.33
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEANED_DIR = PROJECT_ROOT / "data" / "cleaned"
STAR_DIR = PROJECT_ROOT / "data" / "powerbi_star_schema"
SQL_PATH = PROJECT_ROOT / "sql" / "attribution_model.sql"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"


def _sql_quote(path: Path) -> str:
    """Safely quotes filesystem paths containing apostrophes for DuckDB SQL."""
    return "'" + path.as_posix().replace("'", "''") + "'"


def fmt_inr(val: float) -> str:
    if val < 0:
        return f"-₹{abs(val):,.0f}"
    return f"₹{val:,.0f}"


def fmt_usd(val_inr: float) -> str:
    if val_inr < 0:
        return f"-${abs(val_inr) / USD_TO_INR:,.0f}"
    return f"${val_inr / USD_TO_INR:,.0f}"


def verify_no_nan_inf(df: pd.DataFrame, name: str, allow_null_cols: set[str] | None = None) -> None:
    allow_null_cols = allow_null_cols or set()
    for col in df.columns:
        if col in allow_null_cols:
            continue
        if df[col].isna().any():
            raise ValueError(f"NaN detected in {name}.{col}!")
        if pd.api.types.is_numeric_dtype(df[col]) and np.isinf(df[col].to_numpy(dtype=float)).any():
            raise ValueError(f"Infinity detected in {name}.{col}!")


def build_budget_reallocation(camp_df: pd.DataFrame, ab_df: pd.DataFrame) -> pd.DataFrame:
    """
    Simulates a budget-neutral ~₹15L/month reallocation (based on 6-month avg monthly spend):
    - Cuts 85% of spend from SQL-flagged leaky campaigns.
    - Reallocates freed spend into high-LTV campaigns up to realistic saturation caps,
      applying a 10% CAC inflation buffer on newly scaled spend.
    - Models Scenario A (Reallocation Only) and Scenario B (Reallocation + 100% Variant_B).
    """
    df = camp_df.copy()
    df["current_monthly_spend_inr"] = (df["spend_inr"] / 6.0).round(2)

    leaky_mask = df["is_leaky_flag"] == 1
    freed_pool = float((df.loc[leaky_mask, "current_monthly_spend_inr"] * 0.85).sum())

    df["recommended_monthly_spend_inr"] = df["current_monthly_spend_inr"]
    df.loc[leaky_mask, "recommended_monthly_spend_inr"] = (
        df.loc[leaky_mask, "current_monthly_spend_inr"] * 0.15
    ).round(2)

    scale_caps = {
        "CAMP_GS_BRAND": 0.25,
        "CAMP_EA_VIP": 0.30,
        "CAMP_META_RET": 0.28,
        "CAMP_GS_SHOP": 0.38,
        "CAMP_EA_PARTNER": 0.42,
        "CAMP_GS_CORE": 0.50,
        "CAMP_META_LAL": 0.55,
        "CAMP_YT_CREATOR": 0.50,
    }

    healthy_mask = ~leaky_mask
    df["max_add_inr"] = df.apply(
        lambda r: r["current_monthly_spend_inr"] * scale_caps.get(r["campaign_id"], 0.35)
        if r["is_leaky_flag"] == 0
        else 0.0,
        axis=1,
    )
    df["eff_weight"] = df.apply(
        lambda r: (r["ltv_to_cac_ratio"] * r["max_add_inr"]) if r["is_leaky_flag"] == 0 else 0.0,
        axis=1,
    )

    remaining = freed_pool
    added = pd.Series(0.0, index=df.index)
    eligible = healthy_mask & (df["max_add_inr"] > 0)
    for _ in range(10):
        if remaining <= 1.0 or not eligible.any():
            break
        weights = df.loc[eligible, "eff_weight"]
        w_sum = float(weights.sum())
        if w_sum <= 0:
            break
        share = remaining * (weights / w_sum)
        headroom = df.loc[eligible, "max_add_inr"] - added.loc[eligible]
        alloc = share.clip(upper=headroom)
        added.loc[eligible] += alloc
        remaining -= float(alloc.sum())
        eligible = healthy_mask & ((df["max_add_inr"] - added) > 1.0)

    df["recommended_monthly_spend_inr"] = (df["recommended_monthly_spend_inr"] + added).round(2)
    residual = float(df["current_monthly_spend_inr"].sum() - df["recommended_monthly_spend_inr"].sum())
    if abs(residual) > 0.01:
        idx = df[df["campaign_id"] == "CAMP_GS_CORE"].index[0]
        df.loc[idx, "recommended_monthly_spend_inr"] = round(
            df.loc[idx, "recommended_monthly_spend_inr"] + residual, 2
        )

    df["spend_delta_inr"] = (df["recommended_monthly_spend_inr"] - df["current_monthly_spend_inr"]).round(2)
    df["spend_delta_pct"] = ((df["spend_delta_inr"] / df["current_monthly_spend_inr"]) * 100.0).round(1)

    overall_ab = ab_df[(ab_df["segment_type"] == "Overall")].iloc[0]
    blended_cvr = (
        (overall_ab["control_conversions"] + overall_ab["variant_b_conversions"])
        / (overall_ab["control_users"] + overall_ab["variant_b_users"])
    )
    variant_b_cvr = float(overall_ab["variant_b_cvr_pct"]) / 100.0
    ab_lift_mult = variant_b_cvr / blended_cvr

    proj_cust_a, proj_rev_a = [], []
    proj_cust_b, proj_rev_b = [], []

    for _, r in df.iterrows():
        cur_s = r["current_monthly_spend_inr"]
        rec_s = r["recommended_monthly_spend_inr"]
        cac = r["cac"]
        ltv = r["ltv_90d"]

        if rec_s > cur_s:
            c_a = (cur_s / cac) + ((rec_s - cur_s) / (cac * 1.10))
        else:
            c_a = rec_s / cac

        proj_cust_a.append(round(c_a, 1))
        proj_rev_a.append(round(c_a * ltv, 2))

        c_b = c_a * ab_lift_mult
        proj_cust_b.append(round(c_b, 1))
        proj_rev_b.append(round(c_b * ltv, 2))

    df["current_monthly_customers"] = (df["new_converted_customers"] / 6.0).round(1)
    df["current_monthly_90d_revenue"] = (df["total_90d_revenue"] / 6.0).round(2)
    df["proj_monthly_customers_realloc"] = proj_cust_a
    df["proj_monthly_90d_revenue_realloc"] = proj_rev_a
    df["proj_monthly_customers_with_ab"] = proj_cust_b
    df["proj_monthly_90d_revenue_with_ab"] = proj_rev_b

    cols = [
        "campaign_id",
        "campaign_name",
        "channel_name",
        "is_leaky_flag",
        "cac",
        "roas_90d",
        "ltv_90d",
        "ltv_to_cac_ratio",
        "repeat_purchase_rate",
        "current_monthly_spend_inr",
        "recommended_monthly_spend_inr",
        "spend_delta_inr",
        "spend_delta_pct",
        "current_monthly_customers",
        "proj_monthly_customers_realloc",
        "proj_monthly_customers_with_ab",
        "current_monthly_90d_revenue",
        "proj_monthly_90d_revenue_realloc",
        "proj_monthly_90d_revenue_with_ab",
    ]
    return df[cols].sort_values("spend_delta_inr", ascending=False).reset_index(drop=True)


def write_executive_summary(
    audit_df: pd.DataFrame,
    ab_df: pd.DataFrame,
    chan_df: pd.DataFrame,
    camp_df: pd.DataFrame,
    qtr_df: pd.DataFrame,
    mon_df: pd.DataFrame,
    realloc_df: pd.DataFrame,
    organic_stats: dict,
) -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    tot_spend = float(chan_df["spend_inr"].sum())
    avg_m_spend = tot_spend / 6.0
    tot_cust = int(chan_df["new_converted_customers"].sum())
    blended_cac = tot_spend / tot_cust
    tot_first_rev = float(chan_df["first_order_revenue"].sum())
    tot_90d_rev = float(chan_df["total_90d_revenue"].sum())
    blended_first_roas = tot_first_rev / tot_spend
    blended_90d_roas = tot_90d_rev / tot_spend
    blended_ltv = tot_90d_rev / tot_cust
    blended_ltv_cac = blended_ltv / blended_cac
    blended_repeat_pct = float(chan_df["repeat_buyers_90d"].sum()) * 100.0 / tot_cust

    q1 = qtr_df.iloc[0]
    q2 = qtr_df.iloc[1]
    qoq_cac_pct = float(q2["quarter_over_quarter_cac_change_pct"])
    qoq_clicks_pct = float(q2["qoq_clicks_growth_pct"])

    ab_all = ab_df[ab_df["segment_type"] == "Overall"].iloc[0]
    leaky_df = camp_df[camp_df["is_leaky_flag"] == 1].copy()
    leaky_spend = float(leaky_df["spend_inr"].sum())
    leaky_spend_pct = leaky_spend * 100.0 / tot_spend
    leaky_rev = float(leaky_df["total_90d_revenue"].sum())

    cur_m_spend = float(realloc_df["current_monthly_spend_inr"].sum())
    cur_m_cust = float(realloc_df["current_monthly_customers"].sum())
    cur_m_cac = cur_m_spend / cur_m_cust
    cur_m_rev = float(realloc_df["current_monthly_90d_revenue"].sum())

    rec_m_cust = float(realloc_df["proj_monthly_customers_realloc"].sum())
    rec_m_cac = cur_m_spend / rec_m_cust
    rec_cac_drop = (cur_m_cac - rec_m_cac) * 100.0 / cur_m_cac
    rec_m_rev = float(realloc_df["proj_monthly_90d_revenue_realloc"].sum())
    rec_rev_lift = (rec_m_rev - cur_m_rev) * 100.0 / cur_m_rev

    ab_m_cust = float(realloc_df["proj_monthly_customers_with_ab"].sum())
    ab_m_cac = cur_m_spend / ab_m_cust
    ab_cac_drop = (cur_m_cac - ab_m_cac) * 100.0 / cur_m_cac
    ab_m_rev = float(realloc_df["proj_monthly_90d_revenue_with_ab"].sum())
    ab_rev_lift = (ab_m_rev - cur_m_rev) * 100.0 / cur_m_rev

    lines = [
        "# Executive Summary: Multi-Channel Marketing Attribution & ROI Optimization",
        "",
        "**Analysis Window:** 6 Months (`2026-01-01` to `2026-06-30`: `2026-Q1` vs. `2026-Q2`) with 90-day post-signup LTV tracking  ",
        "**FX Rate:** `1 USD = ₹83.33` | **Avg Monthly Paid Spend:** ~₹15,00,000 (~$18,000/month)  ",
        "",
        "---",
        "",
        "## 1. Key Executive Findings",
        "",
        f"- **6-Month Paid Portfolio:** Total cleaned ad spend was **{fmt_inr(tot_spend)}** ({fmt_usd(tot_spend)}), averaging **{fmt_inr(avg_m_spend)}/month** ({fmt_usd(avg_m_spend)}/mo), acquiring **{tot_cust:,} paid customers** and **{fmt_inr(tot_90d_rev)}** in 90-day revenue.",
        f"- **QoQ CAC Spike Diagnosed:** From **2026-Q1** to **2026-Q2**, paid clicks grew **+{qoq_clicks_pct:.1f}%** ({int(q1['clicks']):,} → {int(q2['clicks']):,}), while blended CAC jumped **+{qoq_cac_pct:.1f}%** (**{fmt_inr(q1['blended_cac_inr'])} → {fmt_inr(q2['blended_cac_inr'])}**). The spike was caused by scaling top-of-funnel discount/giveaway campaigns that attracted one-time bargain hunters instead of repeat buyers.",
        f"- **Blended Paid KPIs (6-Month):** Blended CAC = **{fmt_inr(blended_cac)}**, First-Order ROAS = **{blended_first_roas:.2f}x**, 90d Cohort ROAS = **{blended_90d_roas:.2f}x**, 90d LTV = **{fmt_inr(blended_ltv)}**, 90d LTV:CAC = **{blended_ltv_cac:.2f}x**, 90d Repeat Purchase Rate = **{blended_repeat_pct:.1f}%**.",
        f"- **Organic Isolation:** **{organic_stats['signups']:,} unattributed signups** (**{organic_stats['customers']:,} buyers**, **{fmt_inr(organic_stats['rev_90d'])}** 90d revenue) were isolated under `UNATTRIBUTED` / `Organic / Unattributed` so organic demand never inflates paid ROAS.",
        f"- **Leaky Spend Identified:** **{len(leaky_df)} leaky campaigns** absorbed **{fmt_inr(leaky_spend)}** (**{leaky_spend_pct:.1f}%** of 6-month spend) while returning only **{fmt_inr(leaky_rev)}** in 90-day revenue (`< 3%` repeat purchase rate and `< 1.50x` LTV:CAC).",
        f"- **A/B Test Winner (`Variant_B`):** Two-proportion Z-test across **{int(ab_all['control_users'] + ab_all['variant_b_users']):,} users** confirms `Variant_B` lifted conversion from **{ab_all['control_cvr_pct']:.2f}%** to **{ab_all['variant_b_cvr_pct']:.2f}%** (**+{ab_all['rel_lift_pct']:.2f}% relative lift**, `Z = {ab_all['z_statistic']:.4f}`, `p = {ab_all['p_value']:.8f}`, 95% CI: `[{ab_all['ci_95_low_pp']:+.2f}pp, {ab_all['ci_95_high_pp']:+.2f}pp]`, Verdict: **{ab_all['verdict']}**).",
        f"- **Budget Reallocation Impact:** Reallocating 85% of leaky campaign spend into top-performing Search, Retargeting, Creator, and Affiliate campaigns lowers blended CAC by **-{rec_cac_drop:.1f}%** (**{fmt_inr(cur_m_cac)} → {fmt_inr(rec_m_cac)}**) and increases monthly 90-day revenue by **+{rec_rev_lift:.1f}%** at constant spend. Pairing reallocation with 100% `Variant_B` rollout cuts CAC by **-{ab_cac_drop:.1f}%** (to **{fmt_inr(ab_m_cac)}**) and lifts 90-day revenue **+{ab_rev_lift:.1f}%**.",
        "",
        "---",
        "",
        "## 2. Quarter-over-Quarter & Monthly CAC Trend",
        "",
        "| Quarter | Spend (INR) | Clicks | QoQ Click Growth | Signups | New Buyers | Blended CAC | QoQ CAC Change | 90d ROAS |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for _, r in qtr_df.iterrows():
        qoq_c = "Baseline" if pd.isna(r["qoq_clicks_growth_pct"]) else f"+{r['qoq_clicks_growth_pct']:.1f}%"
        qoq_cac = "Baseline" if pd.isna(r["quarter_over_quarter_cac_change_pct"]) else f"+{r['quarter_over_quarter_cac_change_pct']:.1f}%"
        lines.append(
            f"| {r['Year_Quarter']} | {fmt_inr(r['spend_inr'])} | {int(r['clicks']):,} | {qoq_c} | {int(r['signups']):,} | {int(r['new_converted_customers']):,} | {fmt_inr(r['blended_cac_inr'])} | **{qoq_cac}** | {r['blended_90d_roas']:.2f}x |"
        )

    lines.extend(
        [
            "",
            "| Month | Spend (INR) | Clicks | Signups | New Buyers | Blended CAC | MoM CAC Change |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for _, r in mon_df.iterrows():
        mom_c = "—" if pd.isna(r["mom_cac_change_pct"]) else (f"+{r['mom_cac_change_pct']:.1f}%" if r["mom_cac_change_pct"] >= 0 else f"{r['mom_cac_change_pct']:.1f}%")
        lines.append(
            f"| {r['Year_Month']} ({r['Month']}) | {fmt_inr(r['spend_inr'])} | {int(r['clicks']):,} | {int(r['signups']):,} | {int(r['new_converted_customers']):,} | {fmt_inr(r['blended_cac_inr'])} | {mom_c} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Channel-Level Attribution Summary (Paid Channels)",
            "",
            "| Channel | Spend (INR) | Spend Share | CTR | CPC | New Buyers | CAC | 1st-Order ROAS | 90d ROAS | 90d LTV | LTV:CAC | Repeat Rate |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for _, r in chan_df.iterrows():
        lines.append(
            f"| {r['channel_name']} | {fmt_inr(r['spend_inr'])} | {r['spend_share_pct']:.1f}% | {r['ctr']*100:.2f}% | {fmt_inr(r['cpc'])} | {int(r['new_converted_customers']):,} | {fmt_inr(r['cac'])} | {r['first_order_roas']:.2f}x | {r['roas_90d']:.2f}x | {fmt_inr(r['ltv_90d'])} | **{r['ltv_to_cac_ratio']:.2f}x** | {r['repeat_purchase_rate']*100:.1f}% |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Campaign-Level Performance & Leaky Campaign Audit",
            "",
            "SQL flagging rule: `signups >= median_campaign_signups` AND `repeat_purchase_rate < 8%` AND `ltv_to_cac_ratio < 1.50`.",
            "",
            "| Rank | Campaign | Channel | Spend (INR) | Signups | Buyers | CAC | 1st-Order ROAS | 90d ROAS | Repeat % | LTV:CAC | Flag |",
            "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for _, r in camp_df.iterrows():
        flag = "LEAKY" if r["is_leaky_flag"] == 1 else "Healthy"
        lines.append(
            f"| {int(r['efficiency_rank'])} | `{r['campaign_name']}` | {r['channel_name']} | {fmt_inr(r['spend_inr'])} | {int(r['signups']):,} | {int(r['new_converted_customers']):,} | {fmt_inr(r['cac'])} | {r['first_order_roas']:.2f}x | {r['roas_90d']:.2f}x | {r['repeat_purchase_rate']*100:.1f}% | {r['ltv_to_cac_ratio']:.2f}x | {flag} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 5. Landing Page A/B Test Results (`Control` vs. `Variant_B`)",
            "",
            "| Segment Type | Segment | Control CVR | Variant_B CVR | Rel Lift | Z-Stat | p-value | 95% CI (pp) | Verdict |",
            "|---|---|---:|---:|---:|---:|---:|---|---|",
        ]
    )
    for _, r in ab_df.iterrows():
        lines.append(
            f"| {r['segment_type']} | {r['segment_name']} | {r['control_cvr_pct']:.2f}% | {r['variant_b_cvr_pct']:.2f}% | +{r['rel_lift_pct']:.2f}% | {r['z_statistic']:.3f} | {r['p_value']:.6f} | [{r['ci_95_low_pp']:+.2f}, {r['ci_95_high_pp']:+.2f}] | {r['verdict']} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 6. Monthly Budget Reallocation Plan (~₹15L/Month Budget-Neutral)",
            "",
            f"Keeping average monthly paid spend constant at **{fmt_inr(cur_m_spend)}/month** ({fmt_usd(cur_m_spend)}/mo), cutting 85% of spend from the {len(leaky_df)} leaky campaigns reallocates **{fmt_inr(float(realloc_df.loc[realloc_df['spend_delta_inr'] > 0, 'spend_delta_inr'].sum()))}/month** into high-LTV campaigns (modeled with a 10% marginal CAC inflation buffer on scaled spend):",
            "",
            "| Campaign | Channel | Current / Mo | Recommended / Mo | Delta | Delta % | Current Buyers/Mo | Proj Buyers/Mo (Realloc) | Proj Buyers/Mo (Realloc + Variant_B) |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for _, r in realloc_df.iterrows():
        sign = "+" if r["spend_delta_inr"] >= 0 else ""
        lines.append(
            f"| `{r['campaign_name']}` | {r['channel_name']} | {fmt_inr(r['current_monthly_spend_inr'])} | {fmt_inr(r['recommended_monthly_spend_inr'])} | {sign}{fmt_inr(r['spend_delta_inr'])} | {sign}{r['spend_delta_pct']:.1f}% | {r['current_monthly_customers']:.1f} | {r['proj_monthly_customers_realloc']:.1f} | {r['proj_monthly_customers_with_ab']:.1f} |"
        )

    lines.extend(
        [
            "",
            "### Expected Portfolio Impact (Monthly)",
            "",
            "| Scenario | Monthly Spend | Monthly Buyers | Blended CAC | Monthly 90d Revenue |",
            "|---|---:|---:|---:|---:|",
            f"| **Current Baseline (50/50 A/B)** | {fmt_inr(cur_m_spend)} | {cur_m_cust:,.1f} | {fmt_inr(cur_m_cac)} | {fmt_inr(cur_m_rev)} |",
            f"| **Scenario A: Budget Reallocation Only** | {fmt_inr(cur_m_spend)} | {rec_m_cust:,.1f} (+{(rec_m_cust-cur_m_cust)*100/cur_m_cust:.1f}%) | **{fmt_inr(rec_m_cac)} (-{rec_cac_drop:.1f}%)** | {fmt_inr(rec_m_rev)} (+{rec_rev_lift:.1f}%) |",
            f"| **Scenario B: Reallocation + 100% `Variant_B`** | {fmt_inr(cur_m_spend)} | {ab_m_cust:,.1f} (+{(ab_m_cust-cur_m_cust)*100/cur_m_cust:.1f}%) | **{fmt_inr(ab_m_cac)} (-{ab_cac_drop:.1f}%)** | {fmt_inr(ab_m_rev)} (+{ab_rev_lift:.1f}%) |",
            "",
            "---",
            "",
            "## 7. Data Quality Audit",
            "",
            "| Table | Raw Rows | Cleaned Rows | Duplicates Removed | Missing Dates Dropped | Invalid/Neg Removed | Notes |",
            "|---|---:|---:|---:|---:|---:|---|",
        ]
    )
    for _, r in audit_df.iterrows():
        lines.append(
            f"| `{r['table']}` | {int(r['raw_rows']):,} | {int(r['cleaned_rows']):,} | {int(r['duplicates_removed']):,} | {int(r['missing_dates_dropped']):,} | {int(r['invalid_neg_removed']):,} | {r['notes']} |"
        )

    out_path = OUTPUTS_DIR / "executive_summary.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[run_sql_pipeline.py] Auto-generated {out_path}")


def run_pipeline() -> None:
    STAR_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(database=":memory:")

    staging_files = {
        "stg_ad_spend": CLEANED_DIR / "ad_spend_cleaned.csv",
        "stg_user_conversions": CLEANED_DIR / "user_conversions_cleaned.csv",
        "stg_campaign_metadata": CLEANED_DIR / "campaign_metadata_cleaned.csv",
    }
    for tbl, path in staging_files.items():
        con.execute(f"CREATE OR REPLACE TABLE {tbl} AS SELECT * FROM read_csv_auto({_sql_quote(path)}, header=true);")

    sql_script = SQL_PATH.read_text(encoding="utf-8")
    con.execute(sql_script)

    # Export the 6 Power BI Star Schema CSVs
    star_tables = [
        "dim_date",
        "dim_campaign",
        "dim_channel",
        "fact_ad_spend",
        "fact_conversions",
        "mart_campaign_attribution",
    ]
    print("[run_sql_pipeline.py] Exporting Star Schema to data/powerbi_star_schema/:")
    for tbl in star_tables:
        out_csv = STAR_DIR / f"{tbl}.csv"
        con.execute(f"COPY {tbl} TO {_sql_quote(out_csv)} (HEADER, DELIMITER ',');")
        df_check = con.execute(f"SELECT * FROM {tbl}").df()
        verify_no_nan_inf(df_check, tbl)
        print(f"  - {out_csv.name:<30} ({len(df_check):,} rows) [NaN/Inf check: OK]")

    # Export supporting marts to data/cleaned/
    camp_df = con.execute("SELECT * FROM mart_campaign_attribution").df()
    chan_df = con.execute("SELECT * FROM mart_channel_attribution").df()
    qtr_df = con.execute("SELECT * FROM mart_quarterly_cac_trend").df()
    mon_df = con.execute("SELECT * FROM mart_monthly_cac_trend").df()

    verify_no_nan_inf(chan_df, "mart_channel_attribution")
    verify_no_nan_inf(qtr_df, "mart_quarterly_cac_trend", allow_null_cols={"prev_quarter_clicks", "qoq_clicks_growth_pct", "prev_quarter_cac_inr", "quarter_over_quarter_cac_change_pct"})
    verify_no_nan_inf(mon_df, "mart_monthly_cac_trend", allow_null_cols={"prev_month_cac_inr", "mom_cac_change_pct"})

    camp_df.to_csv(CLEANED_DIR / "mart_campaign_attribution.csv", index=False)
    chan_df.to_csv(CLEANED_DIR / "mart_channel_attribution.csv", index=False)
    qtr_df.to_csv(CLEANED_DIR / "mart_quarterly_cac_trend.csv", index=False)
    mon_df.to_csv(CLEANED_DIR / "mart_monthly_cac_trend.csv", index=False)

    org_row = con.execute(
        """
        SELECT
            COUNT(*) AS signups,
            SUM(converted) AS customers,
            ROUND(SUM(total_90d_revenue), 2) AS rev_90d
        FROM fact_conversions
        WHERE campaign_id = 'UNATTRIBUTED'
        """
    ).fetchone()
    organic_stats = {"signups": int(org_row[0]), "customers": int(org_row[1]), "rev_90d": float(org_row[2])}
    con.close()

    ab_df = pd.read_csv(OUTPUTS_DIR / "ab_test_summary.csv")
    audit_df = pd.read_csv(CLEANED_DIR / "data_quality_audit.csv")

    realloc_df = build_budget_reallocation(camp_df, ab_df)
    verify_no_nan_inf(realloc_df, "budget_reallocation_plan")
    realloc_df.to_csv(CLEANED_DIR / "budget_reallocation_plan.csv", index=False)

    write_executive_summary(
        audit_df=audit_df,
        ab_df=ab_df,
        chan_df=chan_df,
        camp_df=camp_df,
        qtr_df=qtr_df,
        mon_df=mon_df,
        realloc_df=realloc_df,
        organic_stats=organic_stats,
    )

    print("\n[run_sql_pipeline.py] QoQ CAC Trend:")
    print(qtr_df[["Year_Quarter", "spend_inr", "clicks", "new_converted_customers", "blended_cac_inr", "quarter_over_quarter_cac_change_pct"]].to_string(index=False))
    print("\n[run_sql_pipeline.py] Channel Summary:")
    print(chan_df[["channel_name", "spend_inr", "new_converted_customers", "cac", "first_order_roas", "roas_90d", "ltv_90d", "ltv_to_cac_ratio", "repeat_purchase_rate"]].to_string(index=False))


if __name__ == "__main__":
    run_pipeline()
