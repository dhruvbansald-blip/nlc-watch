"""Overview numbers: totals, by week and by category.

% gap is always total extra cost / total AGM cost of the billed lots,
never an average of percentages.
"""
from __future__ import annotations

import pandas as pd


def gap_pct(rs: float, base: float) -> float | None:
    return rs / base * 100 if base else None


def add_week(daily: pd.DataFrame) -> pd.DataFrame:
    """Weeks are 7-day blocks counted back from the last date, so the last week is complete."""
    end = daily["DeliveryDate"].max()
    back = (end - daily["DeliveryDate"]).dt.days
    out = daily.copy()
    out["week"] = end - pd.to_timedelta((back // 7) * 7 + 6, unit="D")
    return out


def by_week(daily: pd.DataFrame) -> pd.DataFrame:
    w = add_week(daily).groupby("week", as_index=False)[["rs_impact", "agm_value"]].sum()
    w["gap_pct"] = w["rs_impact"] / w["agm_value"] * 100
    return w.sort_values("week")


def by_category(daily: pd.DataFrame) -> pd.DataFrame:
    c = daily.groupby("SubCat", as_index=False)[["rs_impact", "agm_value"]].sum()
    c["gap_pct"] = c["rs_impact"] / c["agm_value"] * 100
    return c.sort_values("rs_impact", ascending=False)


def by_product(daily: pd.DataFrame) -> pd.DataFrame:
    p = daily.groupby("Skuid", as_index=False).agg(
        Sku=("Sku", "first"), SubCat=("SubCat", "first"), days=("DeliveryDate", "size"),
        rs_impact=("rs_impact", "sum"), agm_value=("agm_value", "sum"),
        costlier_pct=("costlier", "mean"))
    p["gap_pct"] = p["rs_impact"] / p["agm_value"] * 100
    p["costlier_pct"] *= 100
    return p.sort_values("rs_impact", ascending=False)
