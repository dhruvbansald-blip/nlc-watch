"""A made-up export in the same format as the real one, for demos and tests.

Every number here is random. Nothing comes from real Ninjacart data.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

CATEGORIES = ["Veg", "Leaves", "Fruits-Domestic", "Onion", "Potato", "Tomato",
              "GGC", "Flowers", "Banana", "Exotic-Veg"]
# kind: cheap, mixed, steady (costlier), jumpy, rising (costlier only lately)
MEAN_GAP = {"cheap": -6, "mixed": 0, "steady": 11, "jumpy": 22}
NOISE = {"cheap": 3, "mixed": 4, "steady": 3, "jumpy": 18, "rising": 3}


def make_sample(products: int = 300, start: str = "2026-10-01", days: int = 75,
                seed: int = 5) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    d0 = pd.Timestamp(start)
    rows = []
    for s in range(products):
        kind = rng.choice(["cheap", "mixed", "steady", "jumpy", "rising"], p=[.3, .3, .25, .08, .07])
        billed_share = rng.choice([.95, .9, .7, .4, .25])
        agm, gap = rng.uniform(15, 120), 0.0
        cat = CATEGORIES[s % len(CATEGORIES)]
        for i in range(days):
            if rng.random() > billed_share:
                continue
            if rng.random() < .15:
                agm *= rng.uniform(.9, 1.1)
            mean = (0 if i < days - 20 else 12) if kind == "rising" else MEAN_GAP[kind]
            if i == 0 or rng.random() < .2:
                gap = mean + rng.normal(0, NOISE[kind])
            nc = agm * (1 + gap / 100)
            lots = int(rng.integers(10, 300))
            rows.append([d0 + pd.Timedelta(days=i), "Mumbai", f"FSN{1000 + s}", "1 - Pc",
                         1000 + s, f"Sample product {s + 1}", cat, lots, lots, lots,
                         round(nc, 2), round(agm, 2), round(nc - agm, 2)])
    df = pd.DataFrame(rows, columns=[
        "DeliveryDate", "City", "FSN", "WeightUnit", "Skuid", "Sku", "SubCat", "Orderlot",
        "Billedlot", "Fulfilledlot", "FK_NC_NLC", "FK_AGM_NLC", "Delta"])
    # Add the kinds of mess the real export has, so the cleaning log has something to show
    idx = rng.permutation(len(df))
    df.loc[idx[:int(len(df) * .04)], ["Billedlot", "Fulfilledlot"]] = 0          # nothing billed
    df.loc[idx[-3:], "FK_AGM_NLC"] = 1.0                                         # unbelievable cost
    df.loc[idx[-5:-3], "FK_NC_NLC"] = None                                       # blank cost
    leaves = df.index[df["SubCat"] == "Leaves"]
    df.loc[leaves[: len(leaves) // 10], "SubCat"] = "leaves"                     # spelling
    return df
