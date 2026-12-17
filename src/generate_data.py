"""
generate_data.py
----------------
Generates 6 months (Q1–Q2 2026: 2026-01-01 to 2026-06-30) of realistic,
intentionally messy raw marketing data across 3 source CSVs in `data/raw/`:
  1. ad_spend_logs.csv
  2. user_conversions.csv
  3. campaign_metadata.csv

Key engineered patterns:
- ~₹15,00,000/month average ad spend (~₹90L over 6 months) across 4 paid channels:
  Google Search, Meta, YouTube Ads, Email/Affiliate.
- Visible ~22% Quarter-over-Quarter (Q2 vs Q1) blended CAC spike driven by
  shifting spend into 3 "leaky" top-of-funnel discount/giveaway campaigns.
- ~9% Organic/Unattributed user signups (null campaign_id).
- Statistically significant A/B test lift (Variant_B > Control, p < 0.05).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd


USD_TO_INR = 83.33
RANDOM_SEED = 42

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"


@dataclass(frozen=True)
class CampaignSpec:
    campaign_id: str
    campaign_name: str
    channel: str
    campaign_objective: str  # Brand Awareness | Conversion | Retargeting
    target_region: str       # North | South | West | East | Pan-India
    q1_monthly_spend_inr: float
    q2_monthly_spend_inr: float
    cpc_inr: float
    signup_per_click_rate: float
    base_cvr: float          # Control signup -> purchase conversion rate
    aov_first_inr: float
    repeat_prob_90d: float
    avg_repeat_orders_if_repeat: float
    aov_repeat_inr: float


CAMPAIGN_SPECS: list[CampaignSpec] = [
    # --- Google Search ---
    CampaignSpec(
        campaign_id="CAMP_GS_BRAND",
        campaign_name="GS_Brand_Exact_Search",
        channel="Google Search",
        campaign_objective="Conversion",
        target_region="Pan-India",
        q1_monthly_spend_inr=145_000,
        q2_monthly_spend_inr=125_000,
        cpc_inr=23.0,
        signup_per_click_rate=0.22,
        base_cvr=0.23,
        aov_first_inr=2_150,
        repeat_prob_90d=0.44,
        avg_repeat_orders_if_repeat=1.55,
        aov_repeat_inr=2_250,
    ),
    CampaignSpec(
        campaign_id="CAMP_GS_CORE",
        campaign_name="GS_NonBrand_Skincare_Core",
        channel="Google Search",
        campaign_objective="Conversion",
        target_region="West",
        q1_monthly_spend_inr=185_000,
        q2_monthly_spend_inr=155_000,
        cpc_inr=27.0,
        signup_per_click_rate=0.19,
        base_cvr=0.18,
        aov_first_inr=2_050,
        repeat_prob_90d=0.34,
        avg_repeat_orders_if_repeat=1.35,
        aov_repeat_inr=2_100,
    ),
    CampaignSpec(
        campaign_id="CAMP_GS_SHOP",
        campaign_name="GS_Shopping_Bestsellers",
        channel="Google Search",
        campaign_objective="Conversion",
        target_region="South",
        q1_monthly_spend_inr=130_000,
        q2_monthly_spend_inr=110_000,
        cpc_inr=24.0,
        signup_per_click_rate=0.19,
        base_cvr=0.18,
        aov_first_inr=1_980,
        repeat_prob_90d=0.31,
        avg_repeat_orders_if_repeat=1.30,
        aov_repeat_inr=2_050,
    ),
    # --- Meta ---
    CampaignSpec(
        campaign_id="CAMP_META_RET",
        campaign_name="Meta_DPA_Retargeting",
        channel="Meta",
        campaign_objective="Retargeting",
        target_region="Pan-India",
        q1_monthly_spend_inr=160_000,
        q2_monthly_spend_inr=125_000,
        cpc_inr=18.0,
        signup_per_click_rate=0.20,
        base_cvr=0.21,
        aov_first_inr=2_050,
        repeat_prob_90d=0.38,
        avg_repeat_orders_if_repeat=1.40,
        aov_repeat_inr=2_150,
    ),
    CampaignSpec(
        campaign_id="CAMP_META_LAL",
        campaign_name="Meta_Lookalike_HighLTV",
        channel="Meta",
        campaign_objective="Conversion",
        target_region="North",
        q1_monthly_spend_inr=195_000,
        q2_monthly_spend_inr=160_000,
        cpc_inr=20.0,
        signup_per_click_rate=0.17,
        base_cvr=0.14,
        aov_first_inr=1_950,
        repeat_prob_90d=0.28,
        avg_repeat_orders_if_repeat=1.25,
        aov_repeat_inr=2_000,
    ),
    CampaignSpec(
        campaign_id="CAMP_META_FLASH",
        campaign_name="Meta_Broad_Flash50_Discount",
        channel="Meta",
        campaign_objective="Brand Awareness",
        target_region="Pan-India",
        q1_monthly_spend_inr=115_000,
        q2_monthly_spend_inr=295_000,  # Heavy Q2 ramp -> drives QoQ CAC spike
        cpc_inr=9.5,
        signup_per_click_rate=0.29,     # High signup bait
        base_cvr=0.022,                 # Very low conversion -> high CAC
        aov_first_inr=1_080,            # 50% discount hunters
        repeat_prob_90d=0.018,          # Near-zero 90d repeat orders (Leaky)
        avg_repeat_orders_if_repeat=1.00,
        aov_repeat_inr=1_150,
    ),
    # --- YouTube Ads ---
    CampaignSpec(
        campaign_id="CAMP_YT_CREATOR",
        campaign_name="YT_Creator_Routine_Reviews",
        channel="YouTube Ads",
        campaign_objective="Brand Awareness",
        target_region="South",
        q1_monthly_spend_inr=170_000,
        q2_monthly_spend_inr=135_000,
        cpc_inr=18.5,
        signup_per_click_rate=0.17,
        base_cvr=0.135,
        aov_first_inr=2_050,
        repeat_prob_90d=0.29,
        avg_repeat_orders_if_repeat=1.25,
        aov_repeat_inr=2_100,
    ),
    CampaignSpec(
        campaign_id="CAMP_YT_GIVEAWAY",
        campaign_name="YT_Skippable_Broad_Giveaway",
        channel="YouTube Ads",
        campaign_objective="Brand Awareness",
        target_region="East",
        q1_monthly_spend_inr=105_000,
        q2_monthly_spend_inr=255_000,  # Heavy Q2 ramp -> drives QoQ CAC spike
        cpc_inr=8.5,
        signup_per_click_rate=0.31,     # High giveaway signup rate
        base_cvr=0.016,                 # Very low paid conversion -> high CAC
        aov_first_inr=1_100,
        repeat_prob_90d=0.015,          # Near-zero 90d repeat orders (Leaky)
        avg_repeat_orders_if_repeat=1.00,
        aov_repeat_inr=1_100,
    ),
    # --- Email/Affiliate ---
    CampaignSpec(
        campaign_id="CAMP_EA_PARTNER",
        campaign_name="Aff_Editorial_Wellness_Partners",
        channel="Email/Affiliate",
        campaign_objective="Conversion",
        target_region="West",
        q1_monthly_spend_inr=95_000,
        q2_monthly_spend_inr=80_000,
        cpc_inr=15.0,
        signup_per_click_rate=0.21,
        base_cvr=0.20,
        aov_first_inr=2_100,
        repeat_prob_90d=0.40,
        avg_repeat_orders_if_repeat=1.45,
        aov_repeat_inr=2_200,
    ),
    CampaignSpec(
        campaign_id="CAMP_EA_VIP",
        campaign_name="Email_VIP_Referral_Winback",
        channel="Email/Affiliate",
        campaign_objective="Retargeting",
        target_region="Pan-India",
        q1_monthly_spend_inr=70_000,
        q2_monthly_spend_inr=55_000,
        cpc_inr=12.0,
        signup_per_click_rate=0.24,
        base_cvr=0.24,
        aov_first_inr=2_200,
        repeat_prob_90d=0.47,
        avg_repeat_orders_if_repeat=1.60,
        aov_repeat_inr=2_300,
    ),
    CampaignSpec(
        campaign_id="CAMP_EA_COUPON",
        campaign_name="Aff_Coupon_Aggregator_Blasts",
        channel="Email/Affiliate",
        campaign_objective="Conversion",
        target_region="North",
        q1_monthly_spend_inr=50_000,
        q2_monthly_spend_inr=85_000,   # Q2 promo expansion -> Leaky
        cpc_inr=8.0,
        signup_per_click_rate=0.28,
        base_cvr=0.025,
        aov_first_inr=1_050,
        repeat_prob_90d=0.020,          # Near-zero 90d repeat orders (Leaky)
        avg_repeat_orders_if_repeat=1.00,
        aov_repeat_inr=1_100,
    ),
]


MESSY_CHANNEL_VARIANTS = {
    "Google Search": ["Google_Search", "g_search", "Google Search", "GOOGLE_SEARCH", "google search "],
    "Meta": ["FB_Ads", "Meta", "IG_Meta", "meta_ads", "META "],
    "YouTube Ads": ["YT_Ads", "YouTube", "YouTube Ads", "youtube_ads", "YT "],
    "Email/Affiliate": ["Email_Aff", "Email/Affiliate", "email_affiliate", "AFF_EMAIL", "Email & Affiliate"],
}

DEVICES = np.array(["Mobile", "Desktop", "Tablet"])
DEVICE_PROBS = np.array([0.66, 0.28, 0.06])


def _format_mixed_dates(dates: pd.Series, rng: np.random.Generator) -> list[str]:
    rolls = rng.random(len(dates))
    out: list[str] = []
    for dt, r in zip(dates, rolls):
        if r < 0.72:
            out.append(dt.strftime("%Y-%m-%d"))
        elif r < 0.94:
            out.append(dt.strftime("%d/%m/%Y"))
        else:
            out.append(f" {dt.strftime('%Y-%m-%d')} ")
    return out


def generate_raw_datasets() -> None:
    rng = np.random.default_rng(RANDOM_SEED)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    all_dates = pd.date_range("2026-01-01", "2026-06-30", freq="D")
    days_in_month = {1: 31, 2: 28, 3: 31, 4: 30, 5: 31, 6: 30}

    # 1. campaign_metadata.csv
    meta_df = pd.DataFrame(
        [
            {
                "campaign_id": s.campaign_id,
                "campaign_name": s.campaign_name,
                "campaign_objective": s.campaign_objective,
                "target_region": s.target_region,
            }
            for s in CAMPAIGN_SPECS
        ]
    )

    spend_rows: list[dict] = []
    conv_batches: list[pd.DataFrame] = []
    user_counter = 1

    # Variant_B relative conversion lift (+24% lift -> strongly significant at alpha=0.05)
    variant_b_lift = 1.24

    for dt in all_dates:
        m = dt.month
        is_q2 = m >= 4
        n_days = days_in_month[m]
        dow_mult = 1.08 if dt.day_of_week >= 5 else 0.97

        for spec in CAMPAIGN_SPECS:
            monthly_spend = spec.q2_monthly_spend_inr if is_q2 else spec.q1_monthly_spend_inr
            daily_spend_inr = (monthly_spend / n_days) * dow_mult * rng.uniform(0.92, 1.08)

            # Mild Q2 CPC inflation on scaling campaigns
            cpc_mult = 1.08 if (is_q2 and spec.repeat_prob_90d < 0.05) else (1.03 if is_q2 else 1.0)
            eff_cpc = spec.cpc_inr * cpc_mult * rng.uniform(0.95, 1.05)
            clicks = max(12, int(round(daily_spend_inr / eff_cpc)))
            ctr = rng.uniform(0.015, 0.036) if spec.channel == "Google Search" else rng.uniform(0.008, 0.022)
            impressions = max(clicks * 12, int(round(clicks / ctr)))

            spend_rows.append(
                {
                    "date": dt,
                    "campaign_id": spec.campaign_id,
                    "channel": spec.channel,
                    "impressions": impressions,
                    "clicks": clicks,
                    "spend_inr": round(daily_spend_inr, 2),
                }
            )

            # Paid signups generated by this campaign on this day
            n_signups = max(3, int(round(clicks * spec.signup_per_click_rate * rng.uniform(0.93, 1.07))))
            q2_cvr_decay = 0.90 if (is_q2 and spec.repeat_prob_90d < 0.05) else 1.0

            exp_groups = np.where(rng.random(n_signups) < 0.50, "Control", "Variant_B")
            devices = rng.choice(DEVICES, size=n_signups, p=DEVICE_PROBS)
            # Subtle device factor (Desktop converts slightly higher than Mobile/Tablet)
            dev_mult = np.where(devices == "Desktop", 1.12, np.where(devices == "Mobile", 0.96, 0.92))
            cvr_probs = np.clip(
                spec.base_cvr * q2_cvr_decay * dev_mult * np.where(exp_groups == "Variant_B", variant_b_lift, 1.0),
                0.0,
                0.85,
            )
            converted = (rng.random(n_signups) < cvr_probs).astype(int)

            first_ov = np.where(
                converted == 1,
                np.round(spec.aov_first_inr * rng.uniform(0.80, 1.25, size=n_signups), 2),
                0.0,
            )

            # 90-day repeat orders for converted users
            rep_flag = (converted == 1) & (rng.random(n_signups) < spec.repeat_prob_90d)
            rep_orders = np.zeros(n_signups, dtype=int)
            n_rep_idx = np.where(rep_flag)[0]
            if len(n_rep_idx) > 0:
                if spec.avg_repeat_orders_if_repeat <= 1.05:
                    rep_orders[n_rep_idx] = 1
                else:
                    p_two = min(0.55, max(0.10, spec.avg_repeat_orders_if_repeat - 1.0))
                    rep_orders[n_rep_idx] = 1 + (rng.random(len(n_rep_idx)) < p_two).astype(int)

            rep_rev = np.where(
                rep_orders > 0,
                np.round(rep_orders * spec.aov_repeat_inr * rng.uniform(0.85, 1.25, size=n_signups), 2),
                0.0,
            )

            user_ids = [f"USR_{user_counter + i:06d}" for i in range(n_signups)]
            user_counter += n_signups

            conv_batches.append(
                pd.DataFrame(
                    {
                        "user_id": user_ids,
                        "signup_date": dt,
                        "campaign_id": spec.campaign_id,
                        "device_type": devices,
                        "experiment_group": exp_groups,
                        "converted": converted,
                        "first_order_value": first_ov,
                        "repeat_orders_90d": rep_orders,
                        "repeat_revenue_90d": rep_rev,
                    }
                )
            )

    # Add ~9.2% Organic / Unattributed traffic rows (null campaign_id)
    paid_df = pd.concat(conv_batches, ignore_index=True)
    n_organic = int(round(len(paid_df) * 0.10))
    org_dates = rng.choice(all_dates, size=n_organic)
    org_devices = rng.choice(DEVICES, size=n_organic, p=DEVICE_PROBS)
    org_groups = np.where(rng.random(n_organic) < 0.50, "Control", "Variant_B")
    org_cvr = np.where(org_groups == "Variant_B", 0.115 * variant_b_lift, 0.115)
    org_conv = (rng.random(n_organic) < org_cvr).astype(int)
    org_fov = np.where(org_conv == 1, np.round(2_100 * rng.uniform(0.80, 1.25, size=n_organic), 2), 0.0)
    org_rep_flag = (org_conv == 1) & (rng.random(n_organic) < 0.36)
    org_rep_ord = np.where(org_rep_flag, np.where(rng.random(n_organic) < 0.35, 2, 1), 0)
    org_rep_rev = np.where(
        org_rep_ord > 0,
        np.round(org_rep_ord * 2_150 * rng.uniform(0.85, 1.25, size=n_organic), 2),
        0.0,
    )
    org_df = pd.DataFrame(
        {
            "user_id": [f"USR_{user_counter + i:06d}" for i in range(n_organic)],
            "signup_date": pd.to_datetime(org_dates),
            "campaign_id": np.nan,  # Deliberate null campaign_id for Organic / Unattributed
            "device_type": org_devices,
            "experiment_group": org_groups,
            "converted": org_conv,
            "first_order_value": org_fov,
            "repeat_orders_90d": org_rep_ord,
            "repeat_revenue_90d": org_rep_rev,
        }
    )

    conv_df = pd.concat([paid_df, org_df], ignore_index=True)

    # ------------------------------------------------------------------
    # Inject Deliberate Raw Messiness
    # ------------------------------------------------------------------
    spend_df = pd.DataFrame(spend_rows)

    # A. ad_spend_logs.csv messiness
    messy_spend = spend_df.copy()
    messy_spend["date"] = _format_mixed_dates(messy_spend["date"], rng)

    # Inconsistent channel names
    chan_idx = {c: rng.integers(0, len(v), size=len(messy_spend)) for c, v in MESSY_CHANNEL_VARIANTS.items()}
    messy_spend["channel"] = [MESSY_CHANNEL_VARIANTS[c][chan_idx[c][i]] for i, c in enumerate(messy_spend["channel"])]

    # ~15% currency in USD (converted via 1 USD = 83.33 INR)
    is_usd = rng.random(len(messy_spend)) < 0.15
    messy_spend["currency"] = np.where(is_usd, "USD", "INR")
    messy_spend["spend_amount"] = np.where(
        is_usd,
        np.round(messy_spend["spend_inr"] / USD_TO_INR, 2),
        messy_spend["spend_inr"],
    )
    messy_spend = messy_spend[["date", "campaign_id", "channel", "impressions", "clicks", "spend_amount", "currency"]]

    # Occasional missing dates (~12 rows)
    miss_date_idx = rng.choice(messy_spend.index, size=12, replace=False)
    messy_spend.loc[miss_date_idx, "date"] = np.nan

    # Duplicate rows (~22 rows) and invalid negative QA rows (5 rows)
    dup_spend = messy_spend.dropna(subset=["date"]).sample(n=22, random_state=RANDOM_SEED)
    neg_spend = pd.DataFrame(
        [
            {
                "date": "2026-03-15",
                "campaign_id": "CAMP_GS_BRAND",
                "channel": "Google_Search",
                "impressions": 400,
                "clicks": 20,
                "spend_amount": -350.0,
                "currency": "INR",
            }
            for _ in range(5)
        ]
    )
    messy_spend = pd.concat([messy_spend, dup_spend, neg_spend], ignore_index=True).sample(
        frac=1.0, random_state=RANDOM_SEED
    )

    # B. user_conversions.csv messiness (mixed signup_date formats + duplicate rows)
    messy_conv = conv_df.copy()
    messy_conv["signup_date"] = _format_mixed_dates(messy_conv["signup_date"], rng)
    dup_conv = messy_conv.sample(n=35, random_state=RANDOM_SEED)
    messy_conv = pd.concat([messy_conv, dup_conv], ignore_index=True).sample(
        frac=1.0, random_state=RANDOM_SEED
    )

    # Write 3 raw CSVs
    messy_spend.to_csv(RAW_DIR / "ad_spend_logs.csv", index=False)
    messy_conv.to_csv(RAW_DIR / "user_conversions.csv", index=False)
    meta_df.to_csv(RAW_DIR / "campaign_metadata.csv", index=False)

    print(f"[generate_data.py] 6-month raw datasets written to {RAW_DIR}")
    print(f"  - ad_spend_logs.csv     : {len(messy_spend):,} rows (15% USD, mixed dates/channels, 12 null dates, 22 dups, 5 negative)")
    print(f"  - user_conversions.csv  : {len(messy_conv):,} rows (~{n_organic/len(conv_df)*100:.1f}% null campaign_id organic, 35 dups)")
    print(f"  - campaign_metadata.csv : {len(meta_df):,} rows")


if __name__ == "__main__":
    generate_raw_datasets()
