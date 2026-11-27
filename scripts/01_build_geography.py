"""Build the top-50 metro list, the county -> metro-state piece crosswalk, and host flags.

Inputs : data/raw/census_geo/cbsa-est2024-alldata.csv (Census Vintage 2024 CBSA estimates, 2023 delineations)
         data/raw/census_geo/2024_Gaz_counties_national.txt (land area)
         data/reference/venues.csv (hand-entered; FIFA schedule)
Outputs: data/processed/metro_counties.csv  one row per county in a top-50 metro
         data/processed/metro_pieces.csv    one row per metro-state piece (the unit of analysis)
         data/processed/states.csv          one row per state + DC with host flags
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, PROC, REF = ROOT / "data/raw", ROOT / "data/processed", ROOT / "data/reference"
PROC.mkdir(parents=True, exist_ok=True)
TOP_N = 50

est = pd.read_csv(RAW / "census_geo/cbsa-est2024-alldata.csv", dtype=str, encoding="latin-1")
est["pop2024"] = est.POPESTIMATE2024.astype(int)
gaz = pd.read_csv(RAW / "census_geo/2024_Gaz_counties_national.txt", sep="\t", dtype=str)
gaz.columns = gaz.columns.str.strip()
gaz = gaz.rename(columns={"GEOID": "county_fips", "USPS": "state_abbr"})
gaz["land_sqmi"] = gaz.ALAND_SQMI.astype(float)
fips2abbr = gaz.assign(sf=gaz.county_fips.str[:2]).drop_duplicates("sf").set_index("sf").state_abbr.to_dict()

metros = (est[est.LSAD == "Metropolitan Statistical Area"]
          .sort_values("pop2024", ascending=False).head(TOP_N)
          .assign(metro_rank=lambda d: range(1, len(d) + 1))
          [["CBSA", "NAME", "pop2024", "metro_rank"]]
          .rename(columns={"CBSA": "cbsa", "NAME": "metro_name", "pop2024": "metro_pop2024"}))

counties = (est[(est.LSAD == "County or equivalent") & est.CBSA.isin(metros.cbsa)]
            [["CBSA", "STCOU", "NAME", "pop2024"]]
            .rename(columns={"CBSA": "cbsa", "STCOU": "county_fips", "NAME": "county_name", "pop2024": "county_pop2024"}))
counties["state_fips"] = counties.county_fips.str[:2]
counties["state_abbr"] = counties.state_fips.map(fips2abbr)
counties["piece_id"] = counties.cbsa + "_" + counties.state_abbr
counties = counties.merge(gaz[["county_fips", "land_sqmi"]], on="county_fips", how="left")
assert counties.land_sqmi.notna().all(), counties[counties.land_sqmi.isna()]
counties = counties.merge(metros, on="cbsa")

venues = pd.read_csv(REF / "venues.csv", dtype={"stadium_county_fips": str, "cbsa": str})
metro_games = venues.groupby("cbsa").games.sum()
counties["stadium_in_county"] = counties.county_fips.isin(venues.stadium_county_fips).astype(int)
counties.to_csv(PROC / "metro_counties.csv", index=False)

pieces = (counties.groupby(["piece_id", "cbsa", "metro_name", "metro_rank", "metro_pop2024", "state_fips", "state_abbr"], as_index=False)
          .agg(piece_pop2024=("county_pop2024", "sum"), land_sqmi=("land_sqmi", "sum"),
               n_counties=("county_fips", "size"), stadium_in_piece=("stadium_in_county", "max")))
pieces["pop_density_sqmi"] = pieces.piece_pop2024 / pieces.land_sqmi
pieces["share_of_metro_pop"] = pieces.piece_pop2024 / pieces.metro_pop2024
# Levi's Stadium sits in the San Jose CBSA; FIFA brands the venue "San Francisco Bay Area" and the fan festival
# was in San Francisco. Both metros count as hosts and both get the venue's 6 matches (see decisions.md).
SHARED_HOST = {"41860": "41940"}   # San Francisco CBSA -> San Jose CBSA
host_cbsas = set(venues.cbsa) | set(SHARED_HOST)
pieces["host_metro"] = pieces.cbsa.isin(host_cbsas).astype(int)
pieces["games_metro"] = pieces.cbsa.map(lambda c: metro_games.get(SHARED_HOST.get(c, c), 0)).astype(int)
# Robustness check: San Jose only, as the Census geography alone would assign it.
pieces["host_metro_excl_sf"] = (pieces.host_metro.astype(bool) & ~pieces.cbsa.isin(SHARED_HOST)).astype(int)
# Units left out of every model (see decisions.md). Rows are kept and flagged so the cut is visible and reversible.
EXCLUDE_STATES = {
    "CT": "2026 results only available in Connecticut's old counties, not the current planning regions",
    "DC": "no 2026 data, and no D-vs-R race in 2022",
    "IN": "2022 results incomplete (MEDSL file covers only some counties)",
}
pieces["exclude_reason"] = pieces.state_abbr.map(EXCLUDE_STATES).fillna("")
pieces = pieces.sort_values(["metro_rank", "piece_pop2024"], ascending=[True, False])
pieces.to_csv(PROC / "metro_pieces.csv", index=False)

states = (gaz.assign(state_fips=gaz.county_fips.str[:2]).groupby(["state_fips", "state_abbr"], as_index=False)
          .agg(land_sqmi=("land_sqmi", "sum")))
states = states[states.state_abbr != "PR"]
st_games = venues.groupby("stadium_state").games.sum()
states["host_state"] = states.state_abbr.isin(venues.stadium_state).astype(int)
states["games_state"] = states.state_abbr.map(st_games).fillna(0).astype(int)
host_piece_states = set(pieces.loc[pieces.host_metro == 1, "state_abbr"])
states["host_metro_in_state"] = states.state_abbr.isin(host_piece_states).astype(int)
# Main host-state definition (see decisions.md): a stadium state, or a state holding at least
# MIN_HOST_SHARE of a host metro's population. Adds NY and KS; leaves out DE, NH and MD (each under 10%).
MIN_HOST_SHARE = 0.10
big_host_piece_states = set(pieces.loc[(pieces.host_metro == 1) & (pieces.share_of_metro_pop >= MIN_HOST_SHARE),
                                       "state_abbr"])
states["host_state_main"] = (states.host_state.astype(bool)
                             | states.state_abbr.isin(big_host_piece_states)).astype(int)
states["exclude_reason"] = states.state_abbr.map(EXCLUDE_STATES).fillna("")
states.to_csv(PROC / "states.csv", index=False)

print(f"{len(metros)} metros, {len(pieces)} metro-state pieces ({(pieces.exclude_reason == '').sum()} kept), {len(counties)} counties")
print(f"host metros: {pieces[pieces.host_metro==1].cbsa.nunique()}, host pieces: {pieces.host_metro.sum()}, venue games: {venues.games.sum()}")
