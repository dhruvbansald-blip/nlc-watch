"""Save the pipeline's results as one Excel file (used by the app and the command line)."""
from __future__ import annotations

import io

import pandas as pd

from . import config, metrics
from .groups import summarise
from .pipeline import Results
from .watchlist import Limits


def to_excel(res: Results, limits: Limits | None = None, week_start=None) -> bytes:
    limits = limits or Limits()
    watch = res.watch(week_start, limits)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        readme = pd.DataFrame({"Item": [
            "Data from", "Data to", "Rows in export", "Rows kept", "Rows removed",
            "Watch list week", "Watch list rule", "Product groups", "Risk score"],
            "Value": [
            res.first_date.date(), res.last_date.date(), res.cleaned.total_rows,
            len(res.cleaned.clean), len(res.cleaned.removed), watch["week_start"].date(),
            f"billed {limits.min_billed_days}+ of {config.WINDOW_DAYS} days, gap > {limits.min_gap_pct}%, "
            f"costlier on {limits.min_costlier_pct}%+ of days",
            f"K-Means, K={config.GROUP_K}, products with {config.GROUP_MIN_DAYS}+ billed days",
            "Random Forest, experimental"]})
        readme.to_excel(xw, sheet_name="Read me", index=False)
        watch["list"].to_excel(xw, sheet_name="Watch list", index=False)
        watch["came_off"].to_excel(xw, sheet_name="Came off", index=False)
        metrics.by_category(res.daily).to_excel(xw, sheet_name="By category", index=False)
        metrics.by_week(res.daily).to_excel(xw, sheet_name="By week", index=False)
        summarise(res.groups).to_excel(xw, sheet_name="Groups", index=False)
        res.groups.to_excel(xw, sheet_name="Products", index=False)
        if "scores" in res.risk:
            res.risk["scores"].to_excel(xw, sheet_name="Risk scores", index=False)
            res.risk["backtest"].to_excel(xw, sheet_name="Risk back-test", index=False)
        res.cleaned.removed.to_excel(xw, sheet_name="Removed rows", index=False)
    return buf.getvalue()
