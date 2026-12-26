"""NLC Watch: run with `streamlit run app.py`."""
import streamlit as st

from ui import pages
from ui.common import excel_for, limits, results

st.set_page_config(page_title="NLC Watch", page_icon=":material/monitoring:", layout="wide")

nav = st.navigation([
    st.Page(pages.this_week, title="This week", icon=":material/checklist:", url_path="week", default=True),
    st.Page(pages.overview, title="Overview", icon=":material/dashboard:", url_path="overview"),
    st.Page(pages.product_groups, title="Product groups", icon=":material/bubble_chart:", url_path="groups"),
    st.Page(pages.risk_next_week, title="Risk next week", icon=":material/trending_up:", url_path="risk"),
    st.Page(pages.cleaning_log, title="Cleaning log", icon=":material/filter_alt:", url_path="cleaning"),
    st.Page(pages.guardrails, title="Guardrails", icon=":material/shield:", url_path="guardrails"),
    st.Page(pages.about, title="About", icon=":material/info:", url_path="about"),
])

st.logo("assets/logo.svg", size="large")

with st.sidebar:
    st.file_uploader("NLC comparison export", type=["xlsx", "xls", "csv"], key="upload",
                     help="The weekly export with sheet \"result\". It is processed in memory and not saved.")
    res = results()
    if res is not None:
        st.caption(f"Data {res.first_date:%-d %b} – {res.last_date:%-d %b %Y}")
        st.download_button("Download all results (Excel)", excel_for(res, limits()),
                           "nlc_watch_results.xlsx", width="stretch")
    st.caption("Internal · Quick Commerce")

nav.run()
