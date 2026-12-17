"""
clean_and_ab_test.py
--------------------
1. Cleans and standardizes the 3 messy raw CSVs from `data/raw/`:
   - Standardizes channel names into 4 paid channels (Google Search, Meta,
     YouTube Ads, Email/Affiliate) + Organic / Unattributed.
   - Normalizes mixed date formats (YYYY-MM-DD, DD/MM/YYYY) to ISO YYYY-MM-DD
     and drops missing/invalid dates with full console logging.
   - Converts USD spend rows to INR (`spend_inr` at 1 USD = 83.33 INR) and
     removes duplicates and invalid negative rows.
   - Maps null `campaign_id` rows in `user_conversions` to "UNATTRIBUTED".
2. Runs a two-proportion Z-test (scipy.stats.norm) comparing `Variant_B` vs.
   `Control` conversion rates (overall, by device_type, and by channel).
3. Saves cleaned CSVs to `data/cleaned/` and A/B test JSON + CSV to `outputs/`.
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats


USD_TO_INR = 83.33
ALPHA = 0.05

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEANED_DIR = PROJECT_ROOT / "data" / "cleaned"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"

CHANNEL_MAP = {
    "google_search": "Google Search",
    "g_search": "Google Search",
    "google search": "Google Search",
    "fb_ads": "Meta",
    "meta": "Meta",
    "ig_meta": "Meta",
    "meta_ads": "Meta",
    "yt_ads": "YouTube Ads",
    "youtube": "YouTube Ads",
    "youtube ads": "YouTube Ads",
    "youtube_ads": "YouTube Ads",
    "yt": "YouTube Ads",
    "email_aff": "Email/Affiliate",
    "email/affiliate": "Email/Affiliate",
    "email_affiliate": "Email/Affiliate",
    "aff_email": "Email/Affiliate",
    "email & affiliate": "Email/Affiliate",
}


def parse_mixed_dates(series: pd.Series) -> pd.Series:
    s = series.astype("string").str.strip()
    parsed = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    mask = parsed.isna() & s.notna()
    if mask.any():
        parsed.loc[mask] = pd.to_datetime(s.loc[mask], format="%d/%m/%Y", errors="coerce")
    mask = parsed.isna() & s.notna()
    if mask.any():
        parsed.loc[mask] = pd.to_datetime(s.loc[mask], errors="coerce")
    return parsed


def two_proportion_z_test(
    conv_ctrl: int, n_ctrl: int, conv_varb: int, n_varb: int, alpha: float = ALPHA
) -> dict[str, float | bool | str]:
    p_ctrl = conv_ctrl / n_ctrl
    p_varb = conv_varb / n_varb
    abs_diff = p_varb - p_ctrl
    rel_lift = (abs_diff / p_ctrl) if p_ctrl > 0 else 0.0

    p_pool = (conv_ctrl + conv_varb) / (n_ctrl + n_varb)
    se_pool = float(np.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n_ctrl + 1.0 / n_varb)))
    z_stat = float(abs_diff / se_pool) if se_pool > 0 else 0.0
    p_value = float(2.0 * stats.norm.sf(abs(z_stat)))

    se_unpooled = float(np.sqrt((p_ctrl * (1.0 - p_ctrl) / n_ctrl) + (p_varb * (1.0 - p_varb) / n_varb)))
    z_crit = float(stats.norm.ppf(1.0 - alpha / 2.0))
    ci_low = abs_diff - z_crit * se_unpooled
    ci_high = abs_diff + z_crit * se_unpooled

    passed = bool(p_value < alpha and abs_diff > 0)
    return {
        "control_users": int(n_ctrl),
        "control_conversions": int(conv_ctrl),
        "control_cvr_pct": round(p_ctrl * 100.0, 3),
        "variant_b_users": int(n_varb),
        "variant_b_conversions": int(conv_varb),
        "variant_b_cvr_pct": round(p_varb * 100.0, 3),
        "abs_lift_pp": round(abs_diff * 100.0, 3),
        "rel_lift_pct": round(rel_lift * 100.0, 2),
        "z_statistic": round(z_stat, 4),
        "p_value": float(round(p_value, 8)),
        "ci_95_low_pp": round(ci_low * 100.0, 3),
        "ci_95_high_pp": round(ci_high * 100.0, 3),
        "verdict": "PASS (Statistically Significant)" if passed else "FAIL (Not Significant)",
        "is_significant": bool(p_value < alpha),
    }


def run_cleaning_and_ab_test() -> None:
    CLEANED_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    audit_rows: list[dict] = []

    # 1. Campaign Metadata
    meta = pd.read_csv(RAW_DIR / "campaign_metadata.csv")
    meta["campaign_id"] = meta["campaign_id"].astype(str).str.strip()
    meta["campaign_name"] = meta["campaign_name"].astype(str).str.strip()
    meta["campaign_objective"] = meta["campaign_objective"].astype(str).str.strip()
    meta["target_region"] = meta["target_region"].astype(str).str.strip()
    meta.to_csv(CLEANED_DIR / "campaign_metadata_cleaned.csv", index=False)

    # 2. Ad Spend Logs
    raw_spend = pd.read_csv(RAW_DIR / "ad_spend_logs.csv")
    n_raw_spend = len(raw_spend)
    spend = raw_spend.copy()

    spend["parsed_date"] = parse_mixed_dates(spend["date"])
    missing_dates_dropped = int(spend["parsed_date"].isna().sum())
    spend = spend[spend["parsed_date"].notna()].copy()

    spend["spend_amount"] = pd.to_numeric(spend["spend_amount"], errors="coerce")
    invalid_neg_dropped = int((spend["spend_amount"].isna() | (spend["spend_amount"] <= 0)).sum())
    spend = spend[spend["spend_amount"] > 0].copy()

    spend["currency"] = spend["currency"].astype(str).str.strip().str.upper()
    usd_rows_converted = int((spend["currency"] == "USD").sum())
    spend["spend_inr"] = np.where(
        spend["currency"] == "USD",
        np.round(spend["spend_amount"] * USD_TO_INR, 2),
        np.round(spend["spend_amount"], 2),
    )

    spend["campaign_id"] = spend["campaign_id"].astype(str).str.strip()
    spend["channel"] = (
        spend["channel"].astype(str).str.strip().str.lower().map(CHANNEL_MAP).fillna("Organic / Unattributed")
    )
    spend["date"] = spend["parsed_date"].dt.strftime("%Y-%m-%d")

    before_dedup_spend = len(spend)
    spend = spend.sort_values(["date", "campaign_id"]).drop_duplicates(subset=["date", "campaign_id"], keep="first")
    dup_spend_dropped = before_dedup_spend - len(spend)

    spend["impressions"] = pd.to_numeric(spend["impressions"], errors="coerce").fillna(0).astype(int)
    spend["clicks"] = pd.to_numeric(spend["clicks"], errors="coerce").fillna(0).astype(int)
    spend_out = spend[["date", "campaign_id", "channel", "impressions", "clicks", "spend_inr"]].reset_index(drop=True)
    spend_out.to_csv(CLEANED_DIR / "ad_spend_cleaned.csv", index=False)

    audit_rows.append(
        {
            "table": "ad_spend_logs",
            "raw_rows": n_raw_spend,
            "cleaned_rows": len(spend_out),
            "duplicates_removed": dup_spend_dropped,
            "missing_dates_dropped": missing_dates_dropped,
            "invalid_neg_removed": invalid_neg_dropped,
            "notes": f"{usd_rows_converted} USD rows converted to INR @ {USD_TO_INR}",
        }
    )

    # 3. User Conversions
    raw_conv = pd.read_csv(RAW_DIR / "user_conversions.csv")
    n_raw_conv = len(raw_conv)
    conv = raw_conv.copy()

    conv["user_id"] = conv["user_id"].astype(str).str.strip().str.upper()
    before_dedup_conv = len(conv)
    conv = conv.drop_duplicates(subset=["user_id"], keep="first").copy()
    dup_conv_dropped = before_dedup_conv - len(conv)

    conv["parsed_date"] = parse_mixed_dates(conv["signup_date"])
    missing_conv_dates = int(conv["parsed_date"].isna().sum())
    conv = conv[conv["parsed_date"].notna()].copy()
    conv["signup_date"] = conv["parsed_date"].dt.strftime("%Y-%m-%d")

    null_camp_mask = conv["campaign_id"].isna() | (conv["campaign_id"].astype(str).str.strip().isin(["", "nan", "None"]))
    unattributed_count = int(null_camp_mask.sum())
    conv["campaign_id"] = conv["campaign_id"].fillna("UNATTRIBUTED").astype(str).str.strip()
    conv.loc[conv["campaign_id"] == "", "campaign_id"] = "UNATTRIBUTED"

    # Map channel cleanly from campaign_id so Organic never inflates paid ROAS
    camp_to_channel = spend_out[["campaign_id", "channel"]].drop_duplicates().set_index("campaign_id")["channel"].to_dict()
    conv["channel"] = conv["campaign_id"].map(camp_to_channel).fillna("Organic / Unattributed")

    conv["device_type"] = conv["device_type"].astype(str).str.strip().str.title()
    conv["experiment_group"] = conv["experiment_group"].astype(str).str.strip()
    conv["converted"] = pd.to_numeric(conv["converted"], errors="coerce").fillna(0).astype(int)
    conv["first_order_value"] = pd.to_numeric(conv["first_order_value"], errors="coerce").fillna(0.0).round(2)
    conv["repeat_orders_90d"] = pd.to_numeric(conv["repeat_orders_90d"], errors="coerce").fillna(0).astype(int)
    conv["repeat_revenue_90d"] = pd.to_numeric(conv["repeat_revenue_90d"], errors="coerce").fillna(0.0).round(2)
    conv["total_90d_revenue"] = (conv["first_order_value"] + conv["repeat_revenue_90d"]).round(2)

    conv_out = conv[
        [
            "user_id",
            "signup_date",
            "campaign_id",
            "channel",
            "device_type",
            "experiment_group",
            "converted",
            "first_order_value",
            "repeat_orders_90d",
            "repeat_revenue_90d",
            "total_90d_revenue",
        ]
    ].sort_values(["signup_date", "user_id"]).reset_index(drop=True)
    conv_out.to_csv(CLEANED_DIR / "user_conversions_cleaned.csv", index=False)

    audit_rows.append(
        {
            "table": "user_conversions",
            "raw_rows": n_raw_conv,
            "cleaned_rows": len(conv_out),
            "duplicates_removed": dup_conv_dropped,
            "missing_dates_dropped": missing_conv_dates,
            "invalid_neg_removed": 0,
            "notes": f"{unattributed_count:,} null campaign_id mapped to UNATTRIBUTED",
        }
    )

    audit_df = pd.DataFrame(audit_rows)
    audit_df.to_csv(CLEANED_DIR / "data_quality_audit.csv", index=False)

    print("[clean_and_ab_test.py] Data Quality Cleaning Summary:")
    print(audit_df.to_string(index=False))

    # 4. Statistical Two-Proportion Z-Test (Control vs Variant_B)
    ab_rows: list[dict] = []

    def eval_segment(segment_type: str, segment_name: str, sub: pd.DataFrame) -> None:
        ctrl = sub[sub["experiment_group"] == "Control"]
        varb = sub[sub["experiment_group"] == "Variant_B"]
        res = two_proportion_z_test(
            int(ctrl["converted"].sum()),
            len(ctrl),
            int(varb["converted"].sum()),
            len(varb),
            alpha=ALPHA,
        )
        ab_rows.append({"segment_type": segment_type, "segment_name": segment_name, **res})

    eval_segment("Overall", "All Traffic", conv_out)
    eval_segment("Traffic_Type", "Paid Campaigns Only", conv_out[conv_out["campaign_id"] != "UNATTRIBUTED"])
    for dev in ["Mobile", "Desktop", "Tablet"]:
        eval_segment("Device", dev, conv_out[conv_out["device_type"] == dev])
    for ch in sorted(conv_out["channel"].unique()):
        eval_segment("Channel", ch, conv_out[conv_out["channel"] == ch])

    ab_df = pd.DataFrame(ab_rows)
    ab_df.to_csv(OUTPUTS_DIR / "ab_test_summary.csv", index=False)

    overall = ab_rows[0]
    summary_json = {
        "alpha": ALPHA,
        "overall": overall,
        "by_segment": ab_rows,
    }
    (OUTPUTS_DIR / "ab_test_summary.json").write_text(json.dumps(summary_json, indent=2), encoding="utf-8")

    print("\n[clean_and_ab_test.py] A/B Test Two-Proportion Z-Test (Overall):")
    print(
        f"  Control: {overall['control_conversions']:,}/{overall['control_users']:,} ({overall['control_cvr_pct']:.2f}%) | "
        f"Variant_B: {overall['variant_b_conversions']:,}/{overall['variant_b_users']:,} ({overall['variant_b_cvr_pct']:.2f}%) | "
        f"Rel Lift: +{overall['rel_lift_pct']:.2f}% | Z = {overall['z_statistic']:.4f} | "
        f"p = {overall['p_value']:.8f} | 95% CI: [{overall['ci_95_low_pp']:+.3f}pp, {overall['ci_95_high_pp']:+.3f}pp] | "
        f"Verdict: {overall['verdict']}"
    )


if __name__ == "__main__":
    run_cleaning_and_ab_test()
