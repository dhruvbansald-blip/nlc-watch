"""The weekly watch list: products that have been steadily costlier than AGM."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from . import config


@dataclass
class Limits:
    min_gap_pct: float = config.MIN_GAP_PCT
    min_costlier_pct: float = config.MIN_COSTLIER_PCT
    min_billed_days: int = config.MIN_BILLED_DAYS


def window_stats(daily: pd.DataFrame, week_start, days: int = config.WINDOW_DAYS) -> pd.DataFrame:
    """Per product, over the `days` days before `week_start`."""
    ws = pd.Timestamp(week_start)
    w = daily[(daily["DeliveryDate"] >= ws - pd.Timedelta(days=days)) & (daily["DeliveryDate"] < ws)]
    s = w.groupby("Skuid", as_index=False).agg(
        Sku=("Sku", "first"), SubCat=("SubCat", "first"),
        days_28=("DeliveryDate", "size"), rs_impact=("rs_impact", "sum"),
        agm_value=("agm_value", "sum"), costlier_pct=("costlier", "mean"))
    s["gap_pct"] = s["rs_impact"] / s["agm_value"] * 100
    s["costlier_pct"] *= 100
    return s


def on_list(stats: pd.DataFrame, limits: Limits) -> pd.Series:
    return ((stats["days_28"] >= limits.min_billed_days)
            & (stats["gap_pct"] > limits.min_gap_pct)
            & (stats["costlier_pct"] >= limits.min_costlier_pct))


def make_watch(daily: pd.DataFrame, week_start, limits: Limits | None = None) -> dict:
    """Watch list for the week starting `week_start`, compared with the week before.

    Returns the list (with status New / Still on), the products that came off,
    and how many products were checked.
    """
    limits = limits or Limits()
    ws = pd.Timestamp(week_start)
    cur = window_stats(daily, ws)
    prev = window_stats(daily, ws - pd.Timedelta(days=7))
    prev_ids = set(prev.loc[on_list(prev, limits), "Skuid"])
    listed = cur[on_list(cur, limits)].copy()
    listed["status"] = listed["Skuid"].map(lambda s: "Still on" if s in prev_ids else "New")
    came_off = cur[cur["Skuid"].isin(prev_ids) & ~cur["Skuid"].isin(listed["Skuid"])]
    return {
        "week_start": ws,
        "list": listed.sort_values("rs_impact", ascending=False).reset_index(drop=True),
        "came_off": came_off.sort_values("rs_impact", ascending=False).reset_index(drop=True),
        "checked": int((cur["days_28"] >= limits.min_billed_days).sum()),
    }
