"""Run the pipeline without the app and save every result to one Excel file.

    python scripts/run_pipeline.py data/FK_AGM_vs_NC_NLC_Comp_-_base_2026_12_15.xlsx
    python scripts/run_pipeline.py data/export.xlsx --week 2026-12-10 --out outputs/week_10_dec.xlsx
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nlc_watch.export import to_excel  # noqa: E402
from nlc_watch.pipeline import run_file  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export", help="the NLC comparison export (.xlsx or .csv)")
    ap.add_argument("--week", help="watch list week start, YYYY-MM-DD (default: the day after the data ends)")
    ap.add_argument("--out", default="outputs/nlc_watch_results.xlsx", help="where to save the Excel file")
    a = ap.parse_args()

    res = run_file(a.export)
    c = res.cleaned
    w = res.watch(a.week)
    print(f"Rows in export: {c.total_rows:,}  kept: {len(c.clean):,}  removed: {len(c.removed):,}")
    for reason, n in c.removed["reason"].value_counts().items():
        print(f"  {n:>6,}  {reason}")
    print(f"Data: {res.first_date:%d %b} – {res.last_date:%d %b %Y}, {res.daily['Skuid'].nunique()} products")
    print(f"Watch list, week of {w['week_start']:%d %b %Y}: {len(w['list'])} products, "
          f"Rs {w['list']['rs_impact'].sum() / 1e5:.2f} lakh ({w['checked']} checked)")
    print("Product groups:", res.groups["group"].value_counts().sort_index().to_dict())
    if "scores" in res.risk:
        r = res.risk
        print(f"Risk: {len(r['weeks'])} weeks, {r['history_rows']:,} rows, {r['history_yes_pct']:.1f}% yes; "
              f"{(r['scores']['band'] == 'High').sum()} high risk of {len(r['scores'])} scored")
    else:
        print("Risk:", res.risk["error"])

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(to_excel(res, week_start=a.week))
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
