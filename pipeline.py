"""Run the whole pipeline: raw export in, every table the app shows out."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from . import groups as groups_mod
from . import metrics, risk
from .clean import CleanResult, clean, to_daily
from .load import read_export
from .watchlist import Limits, make_watch


@dataclass
class Results:
    cleaned: CleanResult
    daily: pd.DataFrame
    groups: pd.DataFrame
    risk: dict

    @property
    def first_date(self):
        return self.daily["DeliveryDate"].min()

    @property
    def last_date(self):
        return self.daily["DeliveryDate"].max()

    @property
    def next_week(self):
        return self.last_date + pd.Timedelta(days=1)

    def watch(self, week_start=None, limits: Limits | None = None) -> dict:
        return make_watch(self.daily, week_start or self.next_week, limits)


def run(raw: pd.DataFrame) -> Results:
    cleaned = clean(raw)
    if cleaned.clean.empty:
        raise ValueError("No rows were left after cleaning. Check that this is the NLC comparison export.")
    daily = to_daily(cleaned.clean)
    return Results(cleaned, daily, groups_mod.make_groups(daily), risk.make_risk(daily))


def run_file(source, filename: str | None = None) -> Results:
    return run(read_export(source, filename))


def overview(res: Results, category: str | None = None) -> dict:
    d = res.daily if not category else res.daily[res.daily["SubCat"] == category]
    return {
        "rs": d["rs_impact"].sum(),
        "gap": metrics.gap_pct(d["rs_impact"].sum(), d["agm_value"].sum()),
        "weeks": metrics.by_week(d) if len(d) else pd.DataFrame(),
        "categories": metrics.by_category(res.daily),
        "products": metrics.by_product(d) if len(d) else pd.DataFrame(),
    }
