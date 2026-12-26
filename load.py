"""Read the raw NLC comparison export (.xlsx or .csv)."""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from . import config


class InputError(ValueError):
    """The file is not a usable NLC comparison export. The message says why."""


def _norm(name: str) -> str:
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def read_export(source, filename: str | None = None) -> pd.DataFrame:
    """Read the export from a path or an uploaded file and return the raw rows.

    Column names are matched without caring about case, spaces or underscores,
    so "Delivery Date" and "deliverydate" both become "DeliveryDate".
    """
    name = filename or getattr(source, "name", None) or str(source)
    suffix = Path(name).suffix.lower()
    data = source.read() if hasattr(source, "read") else Path(source).read_bytes()
    buf = io.BytesIO(data)

    if suffix == ".csv":
        df = pd.read_csv(buf)
    elif suffix in (".xlsx", ".xlsm", ".xls"):
        sheets = pd.ExcelFile(buf).sheet_names
        sheet = next((s for s in sheets if _norm(s) == "result"), sheets[0])
        df = pd.read_excel(buf, sheet_name=sheet)
    else:
        raise InputError(f"{Path(name).name} is not an .xlsx or .csv file.")

    wanted = {_norm(c): c for c in config.REQUIRED_COLUMNS + config.OPTIONAL_COLUMNS}
    df = df.rename(columns={c: wanted[_norm(c)] for c in df.columns if _norm(c) in wanted})
    missing = [c for c in config.REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        found = ", ".join(map(str, df.columns[:12]))
        raise InputError(
            f"{Path(name).name} is missing {', '.join(missing)}. Columns found: {found}."
        )

    df["DeliveryDate"] = pd.to_datetime(df["DeliveryDate"], errors="coerce", dayfirst=False).dt.normalize()
    for col in ["Billedlot", "FK_NC_NLC", "FK_AGM_NLC", "Delta", "Orderlot"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df["Skuid"] = pd.to_numeric(df["Skuid"], errors="coerce").astype("Int64")
    df["Sku"] = df["Sku"].astype("string").str.strip()
    df["SubCat"] = df["SubCat"].astype("string").str.strip().replace("", pd.NA)
    return df
