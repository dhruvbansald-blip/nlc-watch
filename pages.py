"""The seven pages of NLC Watch."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from nlc_watch import config, pipeline
from nlc_watch.groups import summarise
from nlc_watch.watchlist import Limits

from .common import (BLUE, GREEN, RED, day, gap_colour, header, inr, lakh, limits, only, pct,
                     results)


def _table(df: pd.DataFrame, money=(), gaps=(), pcts=(), dec=(), height="auto"):
    """Show a table with rupee, gap and percent formatting."""
    fmt = ({c: inr for c in money} | {c: pct for c in gaps} | {c: (lambda v: pct(v, False)) for c in pcts}
           | {c: "{:.1f}" for c in dec})
    sty = df.style.format(fmt, na_rep="–")
    if gaps:
        sty = sty.map(lambda v: f"color: {gap_colour(v)}", subset=list(gaps))
    if money:
        sty = sty.map(lambda v: f"color: {RED if v > 0 else GREEN}" if pd.notna(v) else "", subset=list(money))
    st.dataframe(sty, hide_index=True, width="stretch", height=height)


# ---------------------------------------------------------------- This week
def this_week():
    res = results()
    cat = header("This week", "What to raise with the buying team this week", res)
    if res is None:
        return
    lim = limits()
    first_ok = (res.first_date + pd.Timedelta(days=config.WINDOW_DAYS)).date()
    ws = st.date_input("Watch list for the week starting", value=res.next_week.date(),
                       min_value=first_ok, max_value=res.next_week.date(), format="DD/MM/YYYY",
                       help=f"The list looks at the {config.WINDOW_DAYS} days before this date.")
    w = res.watch(ws, lim)
    rows, off = only(w["list"], cat), only(w["came_off"], cat)
    top = rows.head(10)
    total = rows["rs_impact"].sum()

    if len(rows):
        st.subheader(f"The top {len(top)} products cost {lakh(top['rs_impact'].sum())} extra in the last "
                     f"28 days, {top['rs_impact'].sum() / total * 100:.0f}% of the watch list's total.")
    else:
        st.subheader("No products on the watch list for this category.")

    k = st.columns(4)
    k[0].metric("Extra cost (₹ lakh)", f"{total / 1e5:.2f}", help="Last 28 days", border=True)
    k[1].metric("Products on the list", len(rows), border=True)
    k[2].metric("New this week", int((rows["status"] == "New").sum()), border=True)
    k[3].metric("Came off", len(off), border=True)

    with st.container(border=True):
        show_all = st.toggle(f"Show the full watch list ({len(rows)})", value=False)
        st.markdown("**Full watch list**" if show_all else "**Top 10 to raise with the buying team**")
        t = (rows if show_all else top)[["Sku", "SubCat", "rs_impact", "gap_pct", "costlier_pct",
                                          "days_28", "status"]].rename(columns={
            "Sku": "Product", "SubCat": "Category", "rs_impact": "Extra cost", "gap_pct": "Gap",
            "costlier_pct": "Costlier on (% of days)", "days_28": "Billed days", "status": "Status"})
        t.insert(0, "#", range(1, len(t) + 1))
        _table(t, money=["Extra cost"], gaps=["Gap"], pcts=["Costlier on (% of days)"])
        st.caption(f"On the list: billed on {lim.min_billed_days}+ of the last 28 days, gap above "
                   f"{lim.min_gap_pct:g}%, costlier on {lim.min_costlier_pct:g}%+ of days (see Guardrails). "
                   f"{w['checked']} products checked between {day(w['week_start'] - pd.Timedelta(days=28))} "
                   f"and {day(w['week_start'] - pd.Timedelta(days=1), True)}.")
        st.download_button("Download this list (CSV)", rows.to_csv(index=False).encode(),
                           f"watch_list_{pd.Timestamp(ws).date()}.csv", "text/csv")

    with st.container(border=True):
        st.markdown("**Came off this week**")
        st.caption("Coming off does not always mean fixed: a product can drop just under a limit.")
        if len(off):
            _table(off[["Sku", "SubCat", "gap_pct", "rs_impact"]].rename(columns={
                "Sku": "Product", "SubCat": "Category", "gap_pct": "Gap now",
                "rs_impact": "Extra cost, 28 days"}), money=["Extra cost, 28 days"], gaps=["Gap now"])
        else:
            st.write(":gray[Nothing came off the list this week.]")


# ---------------------------------------------------------------- Overview
def overview():
    res = results()
    cat = header("Overview", "Where the gap is, and whether it is growing", res)
    if res is None:
        return
    o = pipeline.overview(res, cat)
    weeks = o["weeks"]
    where = f" in {cat}" if cat else ""
    if len(weeks) > 1:
        st.subheader(f"Ninjacart paid {lakh(o['rs'])} {'more' if o['rs'] >= 0 else 'less'} than AGM{where}, "
                     f"a {pct(o['gap'])} gap; the weekly gap moved from {pct(weeks['gap_pct'].iloc[0])} "
                     f"to {pct(weeks['gap_pct'].iloc[-1])}.")
    k = st.columns(4)
    k[0].metric("Extra cost (₹ lakh)", f"{o['rs'] / 1e5:.2f}", help=f"{day(res.first_date)} – {day(res.last_date, True)}", border=True)
    k[1].metric("Overall gap", pct(o["gap"]), help="Extra cost ÷ AGM cost of the billed lots", border=True)
    if len(weeks):
        k[2].metric(f"Gap, week of {day(weeks['week'].iloc[-1])}", pct(weeks["gap_pct"].iloc[-1]),
                    delta=f"{weeks['gap_pct'].iloc[-1] - weeks['gap_pct'].iloc[-2]:+.1f} pts" if len(weeks) > 1 else None,
                    delta_color="inverse", border=True)
    prods = o["products"]
    k[3].metric("Products costlier", f"{int((prods['rs_impact'] > 0).sum())} of {len(prods)}", border=True)

    with st.container(border=True):
        st.markdown("**% gap by week**" + (f" – {cat}" if cat else ""))
        st.caption("Above the dashed line, Ninjacart is costlier.")
        base = alt.Chart(weeks).encode(x=alt.X("week:T", title=None, axis=alt.Axis(format="%-d %b")))
        line = base.mark_line(point=True, color=BLUE).encode(
            y=alt.Y("gap_pct:Q", title="% gap"),
            tooltip=[alt.Tooltip("week:T", title="Week of", format="%-d %b %Y"),
                     alt.Tooltip("gap_pct:Q", title="% gap", format="+.1f"),
                     alt.Tooltip("rs_impact:Q", title="Extra cost (Rs)", format=",.0f")])
        zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#5B6473").encode(y="y:Q")
        st.altair_chart((line + zero).properties(height=280), width="stretch")

    with st.container(border=True):
        st.markdown("**Extra cost by category**")
        st.caption(f"{day(res.first_date)} – {day(res.last_date, True)}. Red: Ninjacart costlier; green: cheaper.")
        c = o["categories"].assign(lakh=lambda d: d["rs_impact"] / 1e5,
                                   colour=lambda d: d["rs_impact"].map(lambda v: "costlier" if v > 0 else "cheaper"))
        bars = alt.Chart(c).mark_bar().encode(
            y=alt.Y("SubCat:N", sort="-x", title=None),
            x=alt.X("lakh:Q", title="Extra cost (Rs lakh)"),
            color=alt.Color("colour:N", scale=alt.Scale(domain=["costlier", "cheaper"], range=[RED, GREEN]), legend=None),
            opacity=alt.condition(alt.datum.SubCat == cat, alt.value(1), alt.value(1 if cat is None else .35)),
            tooltip=[alt.Tooltip("SubCat:N", title="Category"), alt.Tooltip("rs_impact:Q", title="Extra cost (Rs)", format=",.0f"),
                     alt.Tooltip("gap_pct:Q", title="% gap", format="+.1f")])
        st.altair_chart(bars.properties(height=max(220, 26 * len(c))), width="stretch")


# ---------------------------------------------------------------- Product groups
def product_groups():
    res = results()
    cat = header("Product groups", "Which products are always a problem", res)
    if res is None:
        return
    g = only(res.groups, cat)
    s = summarise(g)
    if s.empty:
        st.info("No products with enough billed days in this category.")
        return
    worst = s.sort_values("rs_impact", ascending=False).iloc[0]
    st.subheader(f"{worst['group']} is the costliest group: {lakh(worst['rs_impact'])} extra.")
    cols = st.columns(len(s))
    for col, (_, r) in zip(cols, s.iterrows()):
        with col.container(border=True):
            st.markdown(f"**{r['group']}**")
            st.markdown(f"<span style='font-size:2rem;font-weight:700'>{r['products']}</span> products",
                        unsafe_allow_html=True)
            st.caption(f"Average gap {r['avg_gap']:+.1f}% · {lakh(r['rs_impact'])} extra cost")
    pick = st.segmented_control("Show products in", s["group"].tolist(), default=worst["group"])
    if pick:
        t = g[g["group"] == pick][["Sku", "SubCat", "gap_pct", "swing", "costlier_pct", "days", "rs_impact"]]
        _table(t.rename(columns={"Sku": "Product", "SubCat": "Category", "gap_pct": "Average gap",
                                 "swing": "Swing", "costlier_pct": "Costlier on (% of days)",
                                 "days": "Billed days", "rs_impact": "Extra cost"}),
               money=["Extra cost"], gaps=["Average gap"], pcts=["Costlier on (% of days)"], dec=["Swing"])
    n_out = int((g["group"] == config.NOT_ENOUGH_DATA).sum())
    st.caption(f"K-Means (K = {config.GROUP_K}, best of {config.GROUP_N_INIT} starts) on products with "
               f"{config.GROUP_MIN_DAYS}+ billed days, using average gap, swing and % of days costlier, each "
               f"scaled first. Groups are named by average gap. {n_out} products had fewer than "
               f"{config.GROUP_MIN_DAYS} billed days and are shown as \"not enough data\". "
               "Swing = how much the daily gap jumps around.")


# ---------------------------------------------------------------- Risk
def risk_next_week():
    res = results()
    cat = header("Risk next week", "What might join the watch list next", res)
    if res is None:
        return
    r = res.risk
    if "error" in r:
        st.info(r["error"])
        return
    lim = limits()
    sc = only(r["scores"], cat).copy()
    sc["on_watch_list"] = ((sc["days_28"] >= lim.min_billed_days) & (sc["gap_28"] > lim.min_gap_pct)
                           & (sc["costlier_pct_28"] >= lim.min_costlier_pct))
    hi_not = int(((sc["band"] == "High") & ~sc["on_watch_list"]).sum())
    st.subheader(f":orange-badge[Experimental] {hi_not} high-risk products are not on the watch list yet.")
    st.caption(f"A Random Forest scores each product's chance of being more than {config.RISK_TARGET_GAP:g}% "
               f"costlier next week, from its 28-day and 7-day gap, swing and % of days costlier. Trained on "
               f"{len(r['weeks'])} weeks of history ({day(r['weeks'][0])} to {day(r['weeks'][-1])}, "
               f"{r['history_rows']:,} product-weeks, {r['history_yes_pct']:.0f}% of them costlier the next week). "
               f"Scores are for the week of {day(r['score_week'], True)}. Use it as a hint, not a verdict.")
    c1, c2 = st.columns([1, 2])
    band = c1.selectbox("Risk", ["High", "Medium", "Low", "All"])
    not_listed = c2.checkbox("Only products not on the watch list", value=True)
    t = sc if band == "All" else sc[sc["band"] == band]
    if not_listed:
        t = t[~t["on_watch_list"]]
    st.dataframe(
        t[["Sku", "SubCat", "risk", "gap_7", "on_watch_list"]].rename(columns={
            "Sku": "Product", "SubCat": "Category", "risk": "Risk next week",
            "gap_7": "Gap, last 7 days", "on_watch_list": "On watch list"}),
        hide_index=True, width="stretch",
        column_config={"Risk next week": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
                       "Gap, last 7 days": st.column_config.NumberColumn(format="%+.1f%%")})

    bt = r["backtest"]
    if len(bt):
        with st.container(border=True):
            st.markdown("**How good is it?**")
            st.caption("Back-test: the forest was trained without the last weeks, then asked to pick the same "
                       "number of products as the watch list. The share that really were more than 2% costlier "
                       "the next week:")
            show = pd.DataFrame({"Method": ["Watch list rule", "Sort by last 7 days' gap", "Random Forest"]})
            for _, b in bt.iterrows():
                show[f"Week of {day(b['week'])} (top {b['list_size']})"] = [
                    pct(b["watch_list_rule"], False), pct(b["last_7_days_sort"], False), pct(b["random_forest"], False)]
            st.dataframe(show, hide_index=True, width="stretch")
            imp = ", ".join(f"{k} {v:.2f}" for k, v in sorted(r["importance"].items(), key=lambda x: -x[1]))
            st.caption(f"Only {len(bt)} test weeks, so this is weak evidence. If the simple sort does as well, it is "
                       f"the easier one to explain. What the forest leans on: {imp}.")


# ---------------------------------------------------------------- Cleaning log
def cleaning_log():
    res = results()
    cat = header("Cleaning log", "What was removed before any number was calculated", res)
    if res is None:
        return
    c = res.cleaned
    rm = only(c.removed, cat)
    st.subheader(f"{c.total_rows:,} rows in the export: {len(c.removed):,} removed, {len(c.clean):,} kept.")
    st.caption(f"Also fixed, without removing rows: {c.subcat_merged} rows with a SubCat spelling merged "
               f"(for example \"leaves\" to \"Leaves\"), and {c.subcat_filled} blank SubCats filled by Skuid.")
    counts = rm["reason"].value_counts().rename_axis("Reason").reset_index(name="Rows")
    if counts.empty:
        st.info("Nothing was removed from this file.")
        return
    with st.container(border=True):
        st.markdown("**Rows removed, by reason**")
        st.altair_chart(alt.Chart(counts).mark_bar(color=BLUE).encode(
            y=alt.Y("Reason:N", sort="-x", title=None, axis=alt.Axis(labelLimit=380)),
            x=alt.X("Rows:Q"), tooltip=["Reason", "Rows"]).properties(height=max(160, 48 * len(counts))),
            width="stretch")
    reason = st.selectbox("Reason", ["All reasons"] + counts["Reason"].tolist())
    t = rm if reason == "All reasons" else rm[rm["reason"] == reason]
    t = t[["DeliveryDate", "Sku", "SubCat", "reason", "FK_NC_NLC", "FK_AGM_NLC", "Billedlot", "rs_impact"]]
    st.dataframe(t.rename(columns={"DeliveryDate": "Date", "Sku": "Product", "SubCat": "Category",
                                   "reason": "Reason", "FK_NC_NLC": "Our cost", "FK_AGM_NLC": "AGM cost",
                                   "Billedlot": "Billed lots", "rs_impact": "Rs it would have added"}),
                 hide_index=True, width="stretch",
                 column_config={"Date": st.column_config.DateColumn(format="D MMM YYYY")})


# ---------------------------------------------------------------- Guardrails
def guardrails():
    res = results()
    header("Guardrails", "The limits behind the watch list", res, show_category=False)
    lim = limits()
    st.write("Change a limit and the watch list and risk page update at once.")
    c = st.columns(3)
    gap = c[0].number_input("Gap over the last 28 days, above (%)", 0.0, 100.0, float(lim.min_gap_pct), 1.0, format="%.0f",
                            help="Small gaps move week to week. Above this, it is a real cost problem.")
    cp = c[1].number_input("Costlier on at least (% of billed days)", 0.0, 100.0, float(lim.min_costlier_pct), 5.0, format="%.0f",
                           help="Keeps out products that were costlier for only a few bad days.")
    days = c[2].number_input("Billed on at least (of the last 28 days)", 1, 28, int(lim.min_billed_days), 1,
                             help="Too few days and the gap is mostly noise.")
    st.session_state["limits"] = Limits(gap, cp, int(days))
    if st.button("Reset to 10% / 80% / 14 days"):
        st.session_state["limits"] = Limits()
        st.rerun()
    st.divider()
    f = st.columns(3)
    f[0].metric("At par band", f"±{config.AT_PAR_BAND:g}%", help="Shown grey. To confirm with the manager.", border=True)
    f[1].metric("Product groups need", f"{config.GROUP_MIN_DAYS}+ billed days", border=True)
    f[2].metric("High risk", f"{config.RISK_HIGH:.0%}+ chance", help="Experimental", border=True)
    st.caption("The fixed settings live in nlc_watch/config.py.")


# ---------------------------------------------------------------- About
def about():
    header("About", "What this is and how to read it", None, show_category=False)
    st.markdown("""
#### The problem
In Mumbai, Ninjacart's net landing cost (NLC) to Flipkart Minutes is often higher than the other
vendor's (AGM) for the same lots, and the gap has grown each month. No one can review 350 products
every week, so this app gives a short list of what to fix, with numbers that can be traced back.

#### How to read each page
- **This week:** the top 10 products by extra cost over the last 28 days, then the full watch list.
  *New* joined this week; *Came off* left it.
- **Overview:** extra cost and % gap by week and by category. % gap = total extra cost ÷ total AGM
  cost of the billed lots, never an average of percentages.
- **Product groups:** four groups from K-Means, based on average gap, swing and % of days costlier.
- **Risk next week:** a Random Forest score for "more than 2% costlier next week". Experimental.
- **Cleaning log:** every row removed before any number was calculated, with its reason.

#### How the numbers are made
Upload the weekly NLC comparison export. The app cleans it, adds up pack sizes per product per day,
and runs every page from that, including K-Means and the Random Forest (pandas and scikit-learn).
Uploaded files are processed in memory and not saved.

#### Not in v1
Other cities · wrong-price and sudden-jump alerts · AI summary in plain English ·
status tracking per product (raised / action taken) · gross margin.
""")
