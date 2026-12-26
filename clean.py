"""Cleaning rules. Every removed row keeps its reason, for the cleaning log."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from . import config


@dataclass
class CleanResult:
    clean: pd.DataFrame      # rows kept, with rs_impact and agm_value
    removed: pd.DataFrame    # rows removed, with a "reason" column
    total_rows: int
    subcat_merged: int
    subcat_filled: int


def clean(raw: pd.DataFrame) -> CleanResult:
    df = raw.copy()

    # Fix categories (no rows removed)
    merged = df["SubCat"].isin(list(config.SUBCAT_MERGE)).sum()
    df["SubCat"] = df["SubCat"].replace(config.SUBCAT_MERGE)
    fill = df["Skuid"].map(config.SUBCAT_FILL)
    to_fill = df["SubCat"].isna() & fill.notna()
    df.loc[to_fill, "SubCat"] = fill[to_fill]
    df["SubCat"] = df["SubCat"].fillna("Unknown")

    # Delta = our cost - their cost (plus = Ninjacart costlier)
    if "Delta" not in df.columns:
        df["Delta"] = df["FK_NC_NLC"] - df["FK_AGM_NLC"]
    df["Delta"] = df["Delta"].fillna(df["FK_NC_NLC"] - df["FK_AGM_NLC"])

    # Removal rules, applied in order; a row gets the first reason that fits
    sku = df["Sku"].fillna("")
    rules = [
        (config.REASON_NO_DATE, df["DeliveryDate"].isna()),
        (config.REASON_BLANK, df["FK_NC_NLC"].isna() | df["FK_AGM_NLC"].isna()),
        (config.REASON_LOW, df["FK_AGM_NLC"] <= config.MIN_BELIEVABLE_COST),
        (config.REASON_NOT_BILLED, ~(df["Billedlot"] > 0)),
        (config.REASON_ONION,
         sku.str.contains("onion", case=False) & sku.str.contains("premium", case=False)
         & (df["FK_AGM_NLC"] < config.ONION_PREMIUM_MIN_AGM)),
        (config.REASON_APPLE,
         (df["Skuid"] == config.APPLE_BOX_SKUID)
         & (df["DeliveryDate"] >= pd.Timestamp(config.APPLE_BOX_FROM))),
    ]
    reason = pd.Series(pd.NA, index=df.index, dtype="string")
    for why, mask in rules:
        reason = reason.mask(reason.isna() & mask.fillna(False).astype(bool), why)

    removed = df[reason.notna()].assign(reason=reason[reason.notna()])
    removed["rs_impact"] = removed["Delta"] * removed["Billedlot"]
    kept = df[reason.isna()].copy()
    kept["rs_impact"] = kept["Delta"] * kept["Billedlot"]
    kept["agm_value"] = kept["FK_AGM_NLC"] * kept["Billedlot"]

    return CleanResult(kept, removed, len(df), int(merged), int(to_fill.sum()))


def to_daily(clean_df: pd.DataFrame) -> pd.DataFrame:
    """One row per product (Skuid) per day: several pack sizes (FSNs) are added up first."""
    daily = (
        clean_df.groupby(["Skuid", "DeliveryDate"], as_index=False)
        .agg(Sku=("Sku", "first"), SubCat=("SubCat", "first"),
             rs_impact=("rs_impact", "sum"), agm_value=("agm_value", "sum"))
    )
    daily["gap_pct"] = daily["rs_impact"] / daily["agm_value"] * 100
    daily["costlier"] = daily["rs_impact"] > 0
    return daily
