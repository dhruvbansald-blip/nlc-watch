# NLC Watch

A web app that shows where Ninjacart's net landing cost (NLC) to Flipkart Minutes in Mumbai is
higher than the other vendor's (AGM), and which products to raise with the buying team each week.

Upload the weekly **NLC comparison export** (`.xlsx` with sheet `result`, or `.csv`). The app cleans
it and works out every page:

| Page | What it answers |
| --- | --- |
| This week | Top 10 products by extra cost over the last 28 days, the full watch list, what came off |
| Overview | Extra cost and % gap by week and by category |
| Product groups | K-Means groups: usually cheaper, mixed, steadily costlier, much costlier and jumps around |
| Risk next week | Random Forest score for "more than 2% costlier next week", with a back-test (experimental) |
| Cleaning log | Every removed row and its reason |
| Guardrails | The watch list limits, editable |
| About | How to read it, and what is not in v1 |

With no file uploaded, the app shows **made-up sample data**, clearly labelled.

---

## Project layout

```
app.py                  Streamlit entry point (navigation + sidebar)
ui/                     the pages and shared helpers (formatting, filters)
nlc_watch/              the data pipeline (no Streamlit in here)
    config.py           EVERY rule and setting: cleaning fixes, limits, model settings
    load.py             read .xlsx / .csv, check columns
    clean.py            cleaning rules -> kept rows + removed rows with reasons
    metrics.py          totals by week / category / product
    watchlist.py        the weekly watch list (new / still on / came off)
    groups.py           K-Means product groups
    risk.py             Random Forest risk score + back-test
    pipeline.py         runs all of the above
    export.py           saves all results to one Excel file
    sample.py           made-up export for demos and tests
scripts/run_pipeline.py run the pipeline from the terminal, save Excel
tests/                  pytest tests (run automatically on GitHub)
.streamlit/config.toml  colours and upload size
```

**To change a rule or a limit, edit `nlc_watch/config.py`.** For example, the Onion premium and
Apple Shimla box fixes are one-off fixes for the Oct–Dec 2026 file; remove or change them there.

---

## Run it on your computer

Needs **Python 3.11 or newer** (Streamlit requires it). On a Mac, install Python 3.12 from
[python.org](https://www.python.org/downloads/) if `python3 --version` shows 3.9 or 3.10.

```bash
cd nlc-watch
python3.12 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
streamlit run app.py                 # opens http://localhost:8501
```

Check that everything still works after a change:

```bash
python -m pytest
```

Run the pipeline without the app (saves `outputs/nlc_watch_results.xlsx`):

```bash
python scripts/run_pipeline.py data/FK_AGM_vs_NC_NLC_Comp_-_base_2026_12_15.xlsx
python scripts/run_pipeline.py data/export.xlsx --week 2026-12-10
```

Put real exports in a `data/` folder. It is in `.gitignore`, so **real data never goes to GitHub.**

### Check against the notebook (Dec file, 1 Oct – 14 Dec 2026)

| Check | Notebook |
| --- | --- |
| Rows in export → kept | 21,152 → 20,572 |
| Watch list, week of 10 Dec | 58 products, Rs 12.08 lakh, 291 checked |
| Product groups | 81 / 70 / 84 / 21 from 256 products |
| Risk history | 6 weeks (3 Nov – 8 Dec), 1,458 rows, 47.7% yes |

Risk scores can differ by a few products from the notebook, because the forest's random choices differ.

---

## Put it online for free (own link, no Claude needed)

### 1. Put the code on GitHub
1. Sign in at [github.com](https://github.com) → **New repository** → name it `nlc-watch` → **Create**.
2. On the new repo page, click **uploading an existing file**.
3. Drag in **everything inside** the `nlc-watch` folder (including the `.streamlit`, `.github`,
   `nlc_watch`, `ui`, `scripts`, `tests` and `assets` folders) → **Commit changes**.
   On a Mac, press `Cmd + Shift + .` in Finder to see the folders that start with a dot.

### 2. Deploy on Streamlit Community Cloud (free)
1. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
2. **Create app** and choose to deploy from a GitHub repository.
3. Repository: `your-name/nlc-watch` · Branch: `main` · Main file: `app.py`.
4. Optional: choose a custom address, e.g. `nlc-watch.streamlit.app`.
5. **Advanced settings → Python version: 3.12** → **Deploy**.

After a minute or two you get a link like `https://nlc-watch.streamlit.app` that anyone can open.
Every time you change a file on GitHub, the app updates by itself.

Good to know:
- A free app goes to sleep after a few days with no visitors; the next visitor wakes it in about 30 seconds.
- Uploaded files are processed in memory and not saved, but they are processed on Streamlit's servers.
  **Ask your manager before uploading real Ninjacart data to the public app.** To limit who can open it,
  use the app's **Settings → Sharing** to make it private and invite people by email, if your account offers it.

---

## Making changes later

- Small edit: open the file on GitHub → pencil icon → edit → **Commit changes**. The app redeploys.
- Bigger change: edit on your computer, run `python -m pytest`, then upload the changed files.
- The **Actions** tab on GitHub runs the tests on every change and shows a red cross if something broke.

## Not in v1
Other cities · wrong-price and sudden-jump alerts · AI summary in plain English ·
status tracking per product (raised / action taken) · gross margin · saved models so months can be compared.
