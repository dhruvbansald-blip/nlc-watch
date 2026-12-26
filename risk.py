"""Risk score: a Random Forest that predicts "more than 2% costlier next week".

Experimental. With only a few weeks of history, check the back-test before
trusting it; a simple sort by the last 7 days' gap is often almost as good.
"""
from __future__ import annotations

import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from . import config
from .watchlist import Limits

DAY = pd.Timedelta(days=1)


def features(daily: pd.DataFrame, week_start) -> pd.DataFrame:
    """The five inputs for every product, looking back from `week_start`."""
    ws = pd.Timestamp(week_start)
    w = daily[(daily["DeliveryDate"] >= ws - 28 * DAY) & (daily["DeliveryDate"] < ws)]
    f = w.groupby("Skuid").agg(
        Sku=("Sku", "first"), SubCat=("SubCat", "first"), days_28=("DeliveryDate", "size"),
        rs=("rs_impact", "sum"), base=("agm_value", "sum"),
        swing_28=("gap_pct", "std"), costlier_pct_28=("costlier", "mean"))
    l7 = w[w["DeliveryDate"] >= ws - 7 * DAY].groupby("Skuid")[["rs_impact", "agm_value"]].sum()
    f = f.join(l7, how="inner")
    f = f[(f["days_28"] >= config.MIN_BILLED_DAYS) & (f["base"] > 0) & (f["agm_value"] > 0)].copy()
    f["gap_28"] = f["rs"] / f["base"] * 100
    f["gap_7"] = f["rs_impact"] / f["agm_value"] * 100
    f["costlier_pct_28"] *= 100
    f["swing_28"] = f["swing_28"].fillna(0)
    return f[["Sku", "SubCat"] + config.RISK_FEATURES].reset_index()


def next_week_label(daily: pd.DataFrame, week_start) -> pd.Series:
    ws = pd.Timestamp(week_start)
    n = daily[(daily["DeliveryDate"] >= ws) & (daily["DeliveryDate"] < ws + 7 * DAY)]
    n = n.groupby("Skuid")[["rs_impact", "agm_value"]].sum()
    n = n[n["agm_value"] > 0]
    return (n["rs_impact"] / n["agm_value"] * 100 > config.RISK_TARGET_GAP).astype(int).rename("y")


def history_weeks(daily: pd.DataFrame) -> tuple[pd.Timestamp, list[pd.Timestamp]]:
    """The week to score (the day after the data ends) and the past weeks to learn from."""
    first, last = daily["DeliveryDate"].min(), daily["DeliveryDate"].max()
    score_week = last + DAY
    weeks, k = [], 1
    while True:
        w = score_week - 7 * k * DAY
        if w - 28 * DAY < first:
            break
        if w + 6 * DAY <= last:
            weeks.insert(0, w)
        k += 1
    return score_week, weeks


def _forest(seed: int) -> RandomForestClassifier:
    return RandomForestClassifier(n_estimators=config.RISK_TREES, random_state=seed)


def make_risk(daily: pd.DataFrame, limits: Limits | None = None) -> dict:
    limits = limits or Limits()
    score_week, weeks = history_weeks(daily)
    rows = []
    for w in weeks:
        f = features(daily, w).set_index("Skuid").join(next_week_label(daily, w), how="inner")
        rows.append(f.assign(week=w).reset_index())
    hist = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    if len(weeks) < 2 or len(hist) < 50:
        return {"error": f"Not enough history for a risk score: it needs at least 2 weeks after the first "
                         f"28 days and 50 product-weeks to learn from. This file has {len(weeks)} weeks and "
                         f"{len(hist)} product-weeks."}

    X = config.RISK_FEATURES
    rule = lambda d: ((d["days_28"] >= limits.min_billed_days) & (d["gap_28"] > limits.min_gap_pct)
                      & (d["costlier_pct_28"] >= limits.min_costlier_pct))

    # Back-test: learn without the last weeks, then pick as many products as the watch list
    backtest = []
    if len(weeks) >= config.RISK_TEST_WEEKS + 2:
        test_weeks = weeks[-config.RISK_TEST_WEEKS:]
        train = hist[~hist["week"].isin(test_weeks)]
        model = _forest(config.RISK_SEED).fit(train[X], train["y"])
        for w in test_weeks:
            t = hist[hist["week"] == w].copy()
            t["p"] = model.predict_proba(t[X])[:, 1]
            listed = t[rule(t)]
            n = len(listed) or 10
            backtest.append({
                "week": w, "list_size": n,
                "watch_list_rule": listed["y"].mean() * 100 if len(listed) else None,
                "last_7_days_sort": t.nlargest(n, "gap_7")["y"].mean() * 100,
                "random_forest": t.nlargest(n, "p")["y"].mean() * 100,
            })

    model = _forest(config.RISK_SEED).fit(hist[X], hist["y"])
    scores = features(daily, score_week)
    scores["risk"] = model.predict_proba(scores[X])[:, 1] if len(scores) else []
    scores["band"] = pd.cut(scores["risk"], [-0.01, config.RISK_MEDIUM, config.RISK_HIGH, 1.01],
                            right=False, labels=["Low", "Medium", "High"]).astype(str)
    scores["on_watch_list"] = rule(scores)
    return {
        "score_week": score_week,
        "weeks": weeks,
        "history_rows": len(hist),
        "history_yes_pct": hist["y"].mean() * 100,
        "importance": dict(zip(X, model.feature_importances_)),
        "backtest": pd.DataFrame(backtest),
        "scores": scores.sort_values("risk", ascending=False).reset_index(drop=True),
    }
