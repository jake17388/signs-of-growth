"""Clean the City of Mesa building permit export for the Signs of Growth app.

Usage:
    python prepare_data.py                      # download the latest export from data.mesaaz.gov
    python prepare_data.py Building_Permits.csv  # or clean a CSV you already downloaded

Writes data/permits_clean.parquet and prints a cleaning log.
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAW_URL = "https://data.mesaaz.gov/api/views/dzpk-hxfb/rows.csv?accessType=DOWNLOAD"
OUT_PATH = Path(__file__).parent / "data" / "permits_clean.parquet"
START_DATE = "2006-01-01"  # sign permits are recorded consistently from 2006 on

# Rough bounding box around Mesa, used to drop bad coordinates
LAT_RANGE = (33.25, 33.52)
LON_RANGE = (-111.95, -111.55)

SIGN_FEATURES = {
    "illuminated": r"(?<!NON-)(?<!NON )(?<!NON)ILLUM",
    "channel_letters": r"CHANNEL",
    "monument": r"MONUMENT",
    "cabinet": r"CABINET",
    "led": r"\bLED\b|\bLEDS\b",
}

COMPANY_SUFFIXES = r"\b(LLC|L L C|INC|INCORPORATED|CO|COMPANY|CORP|CORPORATION|LTD|DBA)\b"


def load_raw(source=None):
    return pd.read_csv(source or RAW_URL, low_memory=False)


def _contractor_key(name):
    if not isinstance(name, str) or not name.strip():
        return None
    name = name.upper().split("/")[0]
    name = re.sub(r"[^A-Z0-9 ]", " ", name)
    name = re.sub(COMPANY_SUFFIXES, " ", name)
    return re.sub(r"\s+", "", name) or None


def normalize_contractors(names):
    """Merge spelling variants (SUMMIT WEST SIGNS vs SUMMITWEST SIGNS LLC) under the most common spelling."""
    keys = names.map(_contractor_key)
    clean_names = names.str.upper().str.split("/").str[0].str.strip()
    canonical = (
        pd.DataFrame({"key": keys, "name": clean_names})
        .dropna()
        .groupby("key")["name"]
        .agg(lambda s: s.value_counts().index[0])
    )
    return keys.map(canonical)


def clean(raw):
    log = [("Raw export", len(raw), raw.shape[1])]
    df = raw.copy()

    # 1. Label categories. Signs live in two systems: "Type of Work" before 2017, "Record Type" after.
    is_sign = df["Type of Work"].eq("Svc (PSF) -- Sign Permits") | df["Record Type"].eq("Sign Permit")
    df["category"] = np.select(
        [is_sign, df["Permit Type"].eq("COM"), df["Permit Type"].eq("RES")],
        ["Sign", "Commercial", "Residential"],
        "Other",
    )

    # 2. Remove duplicate permit numbers
    df = df.drop_duplicates(subset="Permit Number", keep="first")
    log.append(("Remove duplicate permit numbers", len(df), None))

    # 3. Dates to datetime
    df["issued"] = pd.to_datetime(df["Issued Date"], format="%m/%d/%Y", errors="coerce")
    df["finaled"] = pd.to_datetime(df["Finaled Date"], format="%m/%d/%Y", errors="coerce")
    df["opened"] = pd.to_datetime(df["Opened Date"], format="%Y %b %d %I:%M:%S %p", errors="coerce").dt.normalize()

    # 4. Drop records missing key fields (never issued, or no permit category)
    df = df[df["issued"].notna()]
    log.append(("Drop permits with no issued date", len(df), None))
    df = df[df["category"] != "Other"]
    log.append(("Drop non-sign service permits (use permits, C of O records)", len(df), None))

    # 5. Analysis window
    df = df[df["issued"] >= START_DATE]
    log.append((f"Keep permits issued since {START_DATE[:4]}", len(df), None))

    # 6. Council district: 0 means unassigned, anything outside 0-6 is a typo
    df = df[df["Council District"].between(0, 6)]
    df["district"] = np.where(df["Council District"].eq(0), "Unassigned", "District " + df["Council District"].astype(str))
    log.append(("Drop invalid council district codes", len(df), None))

    # 7. Only trust "Finaled Date" when the status says the permit is complete. In the newer system
    #    (PMT permits, 2017 on) the field holds the date of the latest status change, so a permit
    #    still in "Issued" status would otherwise look finaled on the day it was issued.
    status = df["Status"].fillna("")
    is_final = status.str.startswith("Finaled") | status.isin(["C of C Issued", "C of O Issued", "CofO Issued"])
    df.loc[~is_final, "finaled"] = pd.NaT
    log.append(("Blank 'Finaled Date' on permits whose status is not complete", len(df), None))

    # 8. Durations. Open permits are flagged, not dropped. Negative durations are data entry errors.
    df["days_to_final"] = (df["finaled"] - df["issued"]).dt.days
    df["review_days"] = (df["issued"] - df["opened"]).dt.days
    for col in ["days_to_final", "review_days"]:
        df.loc[df[col] < 0, col] = np.nan
    df["is_open"] = ~is_final

    # 9. Time parts for trend and seasonality analysis
    df["year"] = df["issued"].dt.year
    df["month"] = df["issued"].dt.month
    df["quarter"] = df["issued"].dt.quarter

    # 10. Coordinates outside Mesa become missing
    lat, lon = df["Latitude"], df["Longitude"]
    bad = ~(lat.between(*LAT_RANGE) & lon.between(*LON_RANGE))
    df["lat"] = lat.mask(bad)
    df["lon"] = lon.mask(bad)

    # 11. Sign details pulled from the free-text description
    desc = df["Description of work"].fillna("").str.upper()
    for feature, pattern in SIGN_FEATURES.items():
        df[feature] = desc.str.contains(pattern, regex=True) & df["category"].eq("Sign")

    # 12. Contractor names and valuation
    df["contractor"] = normalize_contractors(df["Contractor Name"])
    df["valuation"] = pd.to_numeric(df["Total Valuation"].str.replace(r"[$,]", "", regex=True), errors="coerce")
    df.loc[df["valuation"] <= 0, "valuation"] = np.nan

    out = pd.DataFrame({
        "permit_number": df["Permit Number"],
        "category": df["category"],
        "type_of_work": df["Type of Work"].fillna(df["Record Type"]),
        "status": df["Status"],
        "district": df["district"],
        "address": df["Property Address"],
        "issued": df["issued"],
        "finaled": df["finaled"],
        "opened": df["opened"],
        "year": df["year"].astype("int16"),
        "month": df["month"].astype("int8"),
        "quarter": df["quarter"].astype("int8"),
        "days_to_final": df["days_to_final"],
        "review_days": df["review_days"],
        "is_open": df["is_open"],
        "lat": df["lat"],
        "lon": df["lon"],
        "contractor": df["contractor"],
        "valuation": df["valuation"],
        # keep descriptions for sign permits only, to keep the file small
        "description": df["Description of work"].where(df["category"].eq("Sign")).str.slice(0, 200),
        **{f: df[f] for f in SIGN_FEATURES},
    }).reset_index(drop=True)
    for col in ["category", "district", "status", "type_of_work"]:
        out[col] = out[col].astype("category")
    log.append(("Clean dataset", len(out), out.shape[1]))
    return out, log


def main():
    source = sys.argv[1] if len(sys.argv) > 1 else None
    print(f"Loading {source or RAW_URL}")
    raw = load_raw(source)
    df, log = clean(raw)
    OUT_PATH.parent.mkdir(exist_ok=True)
    df.to_parquet(OUT_PATH, index=False, compression="zstd")
    print("\nCleaning log")
    for step, rows, cols in log:
        print(f"  {step:<62} {rows:>8,} rows" + (f", {cols} columns" if cols else ""))
    print(f"\nWrote {OUT_PATH} ({OUT_PATH.stat().st_size / 1e6:.1f} MB)")
    print(df["category"].value_counts().to_string())


if __name__ == "__main__":
    main()
