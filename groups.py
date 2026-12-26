"""Product groups with K-Means, on average gap, swing and % of days costlier."""
from __future__ import annotations

import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from . import config

FEATURES = ["gap_pct", "swing", "costlier_pct"]


def make_groups(daily: pd.DataFrame) -> pd.DataFrame:
    """One row per product, with its group. Products with too few billed days get
    "Not enough data"."""
    p = daily.groupby("Skuid", as_index=False).agg(
        Sku=("Sku", "first"), SubCat=("SubCat", "first"), days=("DeliveryDate", "size"),
        rs_impact=("rs_impact", "sum"), agm_value=("agm_value", "sum"),
        swing=("gap_pct", "std"), costlier_pct=("costlier", "mean"))
    p["gap_pct"] = p["rs_impact"] / p["agm_value"] * 100
    p["costlier_pct"] *= 100
    p["swing"] = p["swing"].fillna(0)
    p["group"] = config.NOT_ENOUGH_DATA

    ok = (p["days"] >= config.GROUP_MIN_DAYS) & p["gap_pct"].notna()
    if ok.sum() >= config.GROUP_K * 2:
        x = StandardScaler().fit_transform(p.loc[ok, FEATURES])
        km = KMeans(config.GROUP_K, n_init=config.GROUP_N_INIT, random_state=config.GROUP_SEED)
        lab = km.fit_predict(x)
        sub = p.loc[ok].assign(cluster=lab)
        order = sub.groupby("cluster")["gap_pct"].mean().sort_values().index
        names = {c: config.GROUP_NAMES[i] for i, c in enumerate(order)}
        p.loc[ok, "group"] = sub["cluster"].map(names).values
    return p.sort_values("rs_impact", ascending=False).reset_index(drop=True)


def summarise(groups: pd.DataFrame) -> pd.DataFrame:
    g = groups[groups["group"] != config.NOT_ENOUGH_DATA].groupby("group", as_index=False).agg(
        products=("Skuid", "size"), avg_gap=("gap_pct", "mean"), avg_swing=("swing", "mean"),
        avg_costlier=("costlier_pct", "mean"), rs_impact=("rs_impact", "sum"))
    return g.sort_values("avg_gap").reset_index(drop=True)
