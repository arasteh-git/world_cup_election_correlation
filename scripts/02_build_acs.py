"""Demographic and economic controls from the ACS 2020-2024 5-year estimates (table-based summary file).

Inputs : data/raw/acs/acsdt5y2024-{b01003,b03002,b15003,b19013}.dat
         data/processed/metro_pieces.csv, data/processed/states.csv (from 01_build_geography.py)
Outputs: data/processed/acs_pieces.csv    metro-state pieces (Census summary level 320, exact, not averaged)
         data/processed/acs_states.csv    states + DC
         data/processed/acs_counties.csv  all counties (for checks or county-level work)
Shares are proportions (0-1). Race groups are mutually exclusive: Hispanic of any race, then non-Hispanic groups.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, PROC = ROOT / "data/raw/acs", ROOT / "data/processed"

def load(table, cols):
    usecols = ["GEO_ID"] + [f"{table.upper()}_E{c:03d}" for c in cols]
    d = pd.read_csv(RAW / f"acsdt5y2024-{table}.dat", sep="|", dtype=str, usecols=usecols)
    d = d[d.GEO_ID.str.match(r"^(0400000US|0500000US|320M700US)")].set_index("GEO_ID")
    d = d.apply(pd.to_numeric, errors="coerce")
    d.columns = [int(c[-3:]) for c in d.columns]
    return d

pop = load("b01003", [1])
race = load("b03002", [1, 3, 4, 5, 6, 7, 8, 9, 12])
edu = load("b15003", [1, 22, 23, 24, 25])
inc = load("b19013", [1])

out = pd.DataFrame(index=pop.index)
out["acs_pop"] = pop[1]
out["median_hh_income"] = inc[1].where(inc[1] > 0)
out["pct_bachelors_plus"] = edu[[22, 23, 24, 25]].sum(axis=1) / edu[1]
out["pct_graduate_plus"] = edu[[23, 24, 25]].sum(axis=1) / edu[1]   # master's, professional, doctorate
out["pct_white_nh"] = race[3] / race[1]
out["pct_black_nh"] = race[4] / race[1]
out["pct_asian_nh"] = race[6] / race[1]
out["pct_hispanic"] = race[12] / race[1]
out["pct_other_nh"] = race[[5, 7, 8, 9]].sum(axis=1) / race[1]      # AIAN, NHPI, some other race, two or more
out = out.reset_index()

pieces = pd.read_csv(PROC / "metro_pieces.csv", dtype={"cbsa": str, "state_fips": str})
pieces["GEO_ID"] = "320M700US" + pieces.state_fips + pieces.cbsa
ap = pieces[["piece_id", "GEO_ID"]].merge(out, on="GEO_ID", how="left").drop(columns="GEO_ID")
missing = ap[ap.acs_pop.isna()].piece_id.tolist()
assert not missing, f"no ACS row for pieces: {missing}"
ap.to_csv(PROC / "acs_pieces.csv", index=False)

states = pd.read_csv(PROC / "states.csv", dtype={"state_fips": str})
states["GEO_ID"] = "0400000US" + states.state_fips
ast = states[["state_abbr", "GEO_ID"]].merge(out, on="GEO_ID", how="left").drop(columns="GEO_ID")
assert ast.acs_pop.notna().all()
ast.to_csv(PROC / "acs_states.csv", index=False)

ac = out[out.GEO_ID.str.startswith("0500000US")].copy()
ac.insert(0, "county_fips", ac.pop("GEO_ID").str[-5:])
ac.to_csv(PROC / "acs_counties.csv", index=False)
print(f"pieces {len(ap)}, states {len(ast)}, counties {len(ac)}")
print(ap.head(3).to_string())
