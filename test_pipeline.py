"""Run with:  python -m pytest"""
import io

import pandas as pd
import pytest

from nlc_watch import config
from nlc_watch.clean import clean, to_daily
from nlc_watch.export import to_excel
from nlc_watch.load import InputError, read_export
from nlc_watch.pipeline import run
from nlc_watch.sample import make_sample
from nlc_watch.watchlist import Limits, make_watch


def row(day, skuid, sku, cat, nc, agm, billed=10):
    return {"DeliveryDate": pd.Timestamp("2026-10-01") + pd.Timedelta(days=day), "Skuid": skuid,
            "Sku": sku, "SubCat": cat, "Billedlot": billed, "FK_NC_NLC": nc, "FK_AGM_NLC": agm}


@pytest.fixture(scope="module")
def sample_results():
    return run(make_sample(products=120, seed=1))


def test_each_cleaning_rule():
    raw = pd.DataFrame([
        row(0, 1, "Palak", "leaves", 11, 10),                       # kept, spelling merged
        row(0, 111185, "Water Chestnut", None, 11, 10),              # kept, SubCat filled
        row(0, 2, "Kaffir", "Leaves", None, 10),                     # blank cost
        row(0, 3, "Coriander", "Leaves", 30, 1),                     # AGM cost Rs 1
        row(0, 4, "Tomato", "Tomato", 11, 10, billed=0),             # nothing billed
        row(54, 5, "Onion -Premium", "Onion", 25, 6.02),             # 24 Nov, AGM below Rs 10
        row(54, config.APPLE_BOX_SKUID, "Apple box", "Apple", 59.75, 120),  # from 24 Nov
        row(52, config.APPLE_BOX_SKUID, "Apple box", "Apple", 139.75, 120), # 22 Nov, kept
    ])
    c = clean(raw)
    assert len(c.clean) == 3
    assert c.removed["reason"].tolist() == [config.REASON_BLANK, config.REASON_LOW, config.REASON_NOT_BILLED,
                                            config.REASON_ONION, config.REASON_APPLE]
    assert set(c.clean["SubCat"]) == {"Leaves", "Veg", "Apple"}
    assert (c.subcat_merged, c.subcat_filled) == (1, 1)


def test_gap_is_weighted_not_averaged():
    raw = pd.DataFrame([row(0, 1, "A", "Veg", 11, 10, billed=100), row(0, 1, "A", "Veg", 30, 20, billed=1)])
    d = to_daily(clean(raw).clean)                  # two pack sizes added up into one day
    assert len(d) == 1
    assert d["gap_pct"].iloc[0] == pytest.approx((100 * 1 + 1 * 10) / (100 * 10 + 1 * 20) * 100)


def test_watch_list_rule():
    rows = []
    for i in range(28):
        rows.append(row(i, 1, "Always 20% dearer", "Veg", 12, 10))
        rows.append(row(i, 2, "Only 5% dearer", "Veg", 10.5, 10))
        if i < 10:
            rows.append(row(i, 3, "Too few days", "Veg", 20, 10))
    daily = to_daily(clean(pd.DataFrame(rows)).clean)
    w = make_watch(daily, "2026-10-29")
    assert w["list"]["Sku"].tolist() == ["Always 20% dearer"]
    assert make_watch(daily, "2026-10-29", Limits(min_gap_pct=4))["list"]["Skuid"].tolist() == [1, 2]


def test_full_pipeline_on_sample(sample_results):
    res = sample_results
    groups = res.groups[res.groups["group"] != config.NOT_ENOUGH_DATA]
    assert set(groups["group"]) == set(config.GROUP_NAMES)
    assert "scores" in res.risk and res.risk["scores"]["risk"].between(0, 1).all()
    assert len(res.risk["backtest"]) == config.RISK_TEST_WEEKS
    assert len(res.watch()["list"]) > 0


def test_excel_and_csv_read_the_same(tmp_path):
    raw = make_sample(products=20, seed=2)
    raw.to_excel(tmp_path / "x.xlsx", sheet_name="result", index=False)
    raw.to_csv(tmp_path / "x.csv", index=False)
    a, b = read_export(tmp_path / "x.xlsx"), read_export(tmp_path / "x.csv")
    assert len(a) == len(b) == len(raw)


def test_missing_columns_are_explained():
    buf = io.BytesIO(b"Date,Product\n2026-10-01,Palak\n")
    with pytest.raises(InputError, match="missing"):
        read_export(buf, "bad.csv")


def test_excel_export(sample_results):
    sheets = pd.ExcelFile(io.BytesIO(to_excel(sample_results))).sheet_names
    assert {"Watch list", "Products", "Risk scores", "Removed rows"} <= set(sheets)
