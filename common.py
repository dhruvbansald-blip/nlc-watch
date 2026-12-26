"""Shared helpers for the Streamlit pages: data loading, filters, formatting."""
from __future__ import annotations

import io

import pandas as pd
import streamlit as st

from nlc_watch import config, pipeline
from nlc_watch.export import to_excel
from nlc_watch.load import InputError
from nlc_watch.sample import make_sample
from nlc_watch.watchlist import Limits

RED, GREEN, GREY, BLUE = "#C0262D", "#18794E", "#5B6473", "#1E4FBF"


# ---------- data ----------
@st.cache_data(show_spinner=False, max_entries=3)
def _run_bytes(data: bytes, name: str) -> pipeline.Results:
    return pipeline.run_file(io.BytesIO(data), name)


@st.cache_data(show_spinner=False)
def _run_sample() -> pipeline.Results:
    return pipeline.run(make_sample())


def results() -> pipeline.Results | None:
    """The uploaded file's results, or the sample's when nothing is uploaded."""
    up = st.session_state.get("upload")
    if up is None:
        st.session_state["is_sample"] = True
        return _run_sample()
    st.session_state["is_sample"] = False
    try:
        with st.spinner("Cleaning the export, then running K-Means and the Random Forest…"):
            return _run_bytes(up.getvalue(), up.name)
    except InputError as e:
        st.error(str(e))
    except Exception as e:  # noqa: BLE001 - show a plain message, not a stack trace
        st.error(f"Couldn't read {up.name}: {e}")
    return None


@st.cache_data(show_spinner=False, max_entries=4)
def _excel(key: str, lim: tuple, _res: pipeline.Results) -> bytes:
    return to_excel(_res, Limits(*lim))


def excel_for(res: pipeline.Results, lim: Limits) -> bytes:
    up = st.session_state.get("upload")
    key = "sample" if up is None else f"{up.name}:{up.size}"
    return _excel(key, (lim.min_gap_pct, lim.min_costlier_pct, lim.min_billed_days), res)


def limits() -> Limits:
    if "limits" not in st.session_state:
        st.session_state["limits"] = Limits()
    return st.session_state["limits"]


# ---------- layout ----------
def header(title: str, subtitle: str, res: pipeline.Results | None, show_category: bool = True) -> str | None:
    """Breadcrumb, title and the filter bar. Returns the chosen category (None = all)."""
    st.caption(f"Quick Commerce / NLC Watch / **{title}**")
    st.title(title)
    st.write(f":gray[{subtitle}]")
    cat = None
    if res is not None and show_category:
        c1, c2, _ = st.columns([1, 1, 2])
        c1.selectbox("City", ["Mumbai"], help="Other cities are coming later.", key="city")
        cats = ["All categories"] + sorted(res.daily["SubCat"].unique().tolist())
        if st.session_state.get("cat") not in cats:
            st.session_state["cat"] = "All categories"
        choice = c2.selectbox("Category", cats, key="cat")
        cat = None if choice == "All categories" else choice
    if st.session_state.get("is_sample"):
        st.warning("Sample data with made-up numbers. Upload the NLC comparison export "
                   "in the sidebar to see the real ones.", icon=":material/info:")
    return cat


def only(df: pd.DataFrame, cat: str | None, col: str = "SubCat") -> pd.DataFrame:
    return df if cat is None or df.empty else df[df[col] == cat]


# ---------- formatting ----------
def inr(v) -> str:
    """Indian grouping: 1,08,768."""
    if v is None or pd.isna(v):
        return "–"
    n = int(round(abs(v)))
    s = str(n)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("−" if v < 0 else "") + "₹" + s


def lakh(v) -> str:
    if v is None or pd.isna(v):
        return "–"
    if abs(v) < 1e5:
        return inr(v)
    return ("−" if v < 0 else "") + f"₹{abs(v) / 1e5:.2f} lakh"


def pct(v, signed: bool = True) -> str:
    if v is None or pd.isna(v):
        return "–"
    return f"{v:+.1f}%" if signed else f"{v:.0f}%"


def day(d, year: bool = False) -> str:
    d = pd.Timestamp(d)
    return d.strftime("%-d %b %Y" if year else "%-d %b")


def gap_colour(v) -> str:
    if v is None or pd.isna(v):
        return GREY
    return RED if v > config.AT_PAR_BAND else GREEN if v < -config.AT_PAR_BAND else GREY


def style_gaps(df: pd.DataFrame, cols):
    """Colour % gap columns red / green / grey, given their numeric source columns."""
    def colour(v):
        return f"color: {gap_colour(v)}"
    return df.style.map(colour, subset=cols)
