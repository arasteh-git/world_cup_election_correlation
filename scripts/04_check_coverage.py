"""For each metro-state piece and election year, report the share of the piece's population whose counties have results.

Inputs : data/processed/metro_counties.csv, data/processed/election_counties.csv
Output : data/processed/piece_coverage.csv  (pop_covered_YYYY = 1.0 means every county in the piece has results)
Rerun this after adding manually collected results to see what is still missing.
"""
from pathlib import Path
import pandas as pd

PROC = Path(__file__).resolve().parents[1] / "data/processed"
mc = pd.read_csv(PROC / "metro_counties.csv", dtype={"county_fips": str, "cbsa": str})
ec = pd.read_csv(PROC / "election_counties.csv", dtype={"county_fips": str})

out = mc.groupby(["piece_id", "metro_name", "metro_rank", "state_abbr"], as_index=False).county_pop2024.sum()
for year in (2022, 2024, 2026):
    have = set(ec.loc[ec.year == year, "county_fips"])
    cov = (mc.assign(has=mc.county_fips.isin(have)).query("has")
           .groupby("piece_id").county_pop2024.sum())
    out[f"pop_covered_{year}"] = (out.piece_id.map(cov).fillna(0) / out.county_pop2024).round(3)
    missing = mc[~mc.county_fips.isin(have)].groupby("piece_id").county_fips.agg(";".join)
    out[f"missing_counties_{year}"] = [missing.get(p, "") for p in out.piece_id]
out = out.sort_values(["metro_rank", "county_pop2024"], ascending=[True, False])
out.to_csv(PROC / "piece_coverage.csv", index=False)
for y in (2022, 2024, 2026):
    print(y, "pieces fully covered:", (out[f"pop_covered_{y}"] == 1).sum(), "of", len(out))
