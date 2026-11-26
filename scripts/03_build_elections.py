"""County- and state-level D and R vote totals for 2022 (statewide race), 2024 (president) and 2026 (statewide race).

Race rule (see decisions.md): U.S. Senate if the state held one that year, else governor, else the sum of
contested U.S. House races (a district counts only if both a D and an R candidate received votes).
If the chosen race has no D-vs-R matchup after the candidate overrides below, fall back to the next race.

Inputs (all under data/raw/):
  results_2024/2024_US_County_Level_Presidential_Results.csv      tonmcg, from AP/state results
  results_2022/medsl_precinct/*/                                  MEDSL 2022 precinct returns, all states
  results_2022/ca_sos/csv-candidates.xlsx                         CA SoS statement of vote (MEDSL CA file is truncated)
  results_2022/openelections_tn/20221108__tn__general__county.csv  TN governor (missing from MEDSL TN file)
  results_2026/elections-2026/site_data/{county_shifts,overview}.json  NYT-derived county results, fetched 2026-11-26
                                                                   (main 2026 source)
  results_2026/us-2026-election-results/data/*.csv                 pushbuild, unofficial, as of 2026-11-06 (fallback)
  census_geo/ct_cou_to_cousub_crosswalk.xlsx, census_geo/2024_Gaz_counties_national.txt
  manual_2022/<st>.csv   optional, hand-collected; columns county,candidate,party,votes for the chosen 2022 race.
                         Replaces MEDSL for that state.
  manual_2026/<st>.csv   optional, hand-collected; same columns as the pushbuild files (state,level,county,contest,
                         candidate,party,votes; level is "county" or "state"). Takes priority over both 2026 sources.
Outputs (data/processed/):
  election_counties.csv   year, state, county_fips, race, dem_votes, rep_votes, total_votes, source, notes
  election_states.csv     same columns at state level
  coverage_2026.csv       per state: race held in 2026, what the data has, whether manual collection is needed
"""
from pathlib import Path
import glob
import json
import re
import warnings
import pandas as pd

warnings.filterwarnings("ignore", message="This pattern is interpreted as a regular expression")

ROOT = Path(__file__).resolve().parents[1]
RAW, PROC = ROOT / "data/raw", ROOT / "data/processed"

ALL = ("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND "
       "OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY").split()
SENATE = {
    2022: set("AL AK AZ AR CA CO CT FL GA HI ID IL IN IA KS KY LA MD MO NV NH NY NC ND OH OK OR PA SC SD UT VT WA WI".split()),
    2026: set("AL AK AR CO DE FL GA ID IL IA KS KY LA ME MA MI MN MS MT NE NH NJ NM NC OH OK OR RI SC SD TN TX VA WV WY".split()),
}
GOVERNOR = {
    2022: set("AL AK AZ AR CA CO CT FL GA HI ID IL IA KS ME MD MA MI MN NE NV NH NM NY OH OK OR PA RI SC SD TN TX VT WI WY".split()),
    2026: set("AL AK AZ AR CA CO CT FL GA HI ID IL IA KS ME MD MA MI MN NE NV NH NM NY OH OK OR PA RI SC SD TN TX VT WI WY".split()),
}
RCV = {"AK", "ME"}  # county-level data is first-round only; see decisions.md
# Independent candidates treated as the Democratic candidate (no Democrat on the ballot; see decisions.md)
AS_DEM = {(2026, "NE"): ["OSBORN"], (2026, "ID"): ["ACHILLES"], (2026, "SD"): ["BENGS"], (2022, "UT"): ["MCMULLIN"]}
# Data corrections: source files with a missing or wrong party label for a major-party nominee
PARTY_FIX = {(2022, "NM"): {"LUJAN GRISHAM": "D", "RONCHETTI": "R"},   # MEDSL NM has no party column values
             (2022, "WY"): {"LIVINGSTON": "D"}}                         # MEDSL labels the Democratic nominee LIBERTARIAN
# Kansas City, MO reports as its own election authority; most of the city is in Jackson County.
EXTRA_UNITS = {("MO", "kansascity"): "29095"}
ORDINAL = {w: i for i, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth "
                                       "thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth".split(), 1)}


def district_of(contest):
    m = re.search(r"(\d+)", contest)
    if m:
        return float(m.group(1))
    for w, i in ORDINAL.items():
        if re.search(rf"\b{w}\b", contest, re.I):
            return float(i)
    return float("nan")
NON_CANDIDATE = re.compile(r"^(TOTAL VOTES|OVER ?VOTES?|UNDER ?VOTES?|BLANK|BLANKS|BLANK BALLOTS|TIMES CAST|REGISTERED VOTERS|"
                           r"BALLOTS CAST|CAST VOTES|PUBLIC COUNTER|ABSENTEE / MILITARY|AFFIDAVIT|FEDERAL|VOID|VOIDS)$", re.I)
# MEDSL 2022 files where a cleaner county-level source is used instead, and files known to be incomplete
ALT_2022 = {"CA": "CA Secretary of State SOV 2022", "TN": "OpenElections TN 2022", "MI": "OpenElections MI 2022"}
INCOMPLETE_2022 = {"IN": "MEDSL IN 2022 file covers only some counties; state total not reliable"}


def races_for(year, st):
    order = []
    if st in SENATE[year]:
        order.append("senate")
    if st in GOVERNOR[year]:
        order.append("governor")
    order.append("house_contested")
    return order


def norm_name(s):
    s = str(s).lower().replace("saint ", "st ").replace("ste. ", "ste ").replace("gd. ", "grand ")
    s = re.sub(r"\b(county|parish|borough|census area|municipality)\b", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


gaz = pd.read_csv(RAW / "census_geo/2024_Gaz_counties_national.txt", sep="\t", dtype=str)
gaz.columns = gaz.columns.str.strip()
NAME2FIPS = {(r.USPS, norm_name(r.NAME)): r.GEOID for r in gaz.itertuples()}
# Virginia independent cities share names with counties: "Fairfax city" -> "fairfaxcity", "Fairfax County" -> "fairfax".
ct = pd.read_excel(RAW / "census_geo/ct_cou_to_cousub_crosswalk.xlsx", dtype=str)
CT_TOWN2REGION = dict(zip(ct["OLD_COUSUB_GEOID"], ct["NEW_COUSUB_GEOID"].str[:5]))


def party_dr(party, candidate, year, st):
    for key in AS_DEM.get((year, st), []):
        if key in str(candidate).upper():
            return "D"
    for key, val in PARTY_FIX.get((year, st), {}).items():
        if key in str(candidate).upper():
            return val
    p = str(party).upper().strip()
    if p in {"D", "DFL", "DEM-NPL"} or p.startswith("DEM") or "DEMOCRAT" in p:
        return "D"
    if p in {"R", "GOP"} or p.startswith("REP"):
        return "R"
    return "O"


def fusion(df, group_cols):
    """Fusion voting (NY, CT): a candidate on several party lines counts toward their major party on every line."""
    cand = df.groupby(group_cols + ["candidate"], dropna=False).dr.agg(lambda s: "D" if (s == "D").any() else ("R" if (s == "R").any() else "O"))
    return df.drop(columns="dr").merge(cand.rename("dr").reset_index(), on=group_cols + ["candidate"])


def collapse(df, keys):
    """df has columns keys + dr + votes -> one row per keys with dem/rep/total."""
    g = df.pivot_table(index=keys, columns="dr", values="votes", aggfunc="sum", fill_value=0)
    for c in "DRO":
        if c not in g:
            g[c] = 0
    g = g.rename(columns={"D": "dem_votes", "R": "rep_votes"})
    g["total_votes"] = g.dem_votes + g.rep_votes + g.O
    return g.drop(columns="O").reset_index()


def contested_house(df, district_col):
    """Keep districts where both D and R received votes (district-wide)."""
    s = df.groupby([district_col, "dr"]).votes.sum().unstack(fill_value=0).reindex(columns=["D", "R"], fill_value=0)
    ok = s.index[((s.D > 0) & (s.R > 0)).to_numpy()]
    return df[df[district_col].isin(ok)], len(ok), len(s)


# ---------------------------------------------------------------- 2024 president
p24 = pd.read_csv(RAW / "results_2024/2024_US_County_Level_Presidential_Results.csv", dtype={"county_fips": str})
p24["county_fips"] = p24.county_fips.str.zfill(5)
abbr = gaz.assign(sf=gaz.GEOID.str[:2]).drop_duplicates("sf").set_index("sf").USPS.to_dict()
c24 = pd.DataFrame({"year": 2024, "state_abbr": p24.county_fips.str[:2].map(abbr), "county_fips": p24.county_fips,
                    "race": "president", "dem_votes": p24.votes_dem, "rep_votes": p24.votes_gop,
                    "total_votes": p24.total_votes, "source": "tonmcg/US_County_Level_Election_Results_08-24", "notes": ""})
s24 = c24.groupby("state_abbr", as_index=False)[["dem_votes", "rep_votes", "total_votes"]].sum()
s24 = s24.assign(year=2024, race="president", source=c24.source.iloc[0], notes="sum of counties")

# ---------------------------------------------------------------- 2022
OFFICE = {"senate": "US SENATE", "governor": "GOVERNOR", "house_contested": "US HOUSE"}


def medsl_state(st):
    f = glob.glob(str(RAW / f"results_2022/medsl_precinct/2022-{st.lower()}-*/*.csv"))[0]
    cols = ["precinct", "office", "party_simplified", "party_detailed", "mode", "votes", "county_fips", "jurisdiction_fips",
            "candidate", "district", "stage", "special"]
    d = pd.read_csv(f, dtype=str, usecols=lambda c: c in cols, low_memory=False)
    d = d[d.office.isin(OFFICE.values()) & (d.stage == "GEN")]
    d = d[~d.candidate.fillna("").str.strip().str.match(NON_CANDIDATE)]
    d = d[~d.precinct.fillna("").str.contains(r"\bTOTALS?\b", case=False)]   # county total rows (NJ, ID)
    d = d.drop_duplicates()
    d["votes"] = pd.to_numeric(d.votes, errors="coerce").fillna(0)
    # If a precinct reports a TOTAL row alongside mode rows for the same candidate, keep only TOTAL.
    k = ["precinct", "office", "district", "candidate", "county_fips", "jurisdiction_fips", "special"]
    has_total = d[d["mode"] == "TOTAL"].groupby(k, dropna=False).size().rename("ht").reset_index()
    d = d.merge(has_total, on=k, how="left")
    d = d[(d.ht.isna()) | (d["mode"] == "TOTAL")].drop(columns="ht")
    if st == "CT":
        d["county_fips"] = d.jurisdiction_fips.map(CT_TOWN2REGION)
    else:
        d["county_fips"] = d.county_fips.str.zfill(5)
    return d


rows_c, rows_s, notes22 = [], [], {}
for st in ALL:
    if st == "CA":
        x = pd.read_excel(RAW / "results_2022/ca_sos/csv-candidates.xlsx", dtype=str)
        x = x[x["Contest Name"] == "US Senate - 1"]   # full-term race (the other is the partial-term special)
        x = pd.DataFrame({"county_fips": "06" + (x["County Id"].astype(int) * 2 - 1).astype(str).str.zfill(3),
                          "candidate": x["Candidate Name"], "party": x["Party Name"],
                          "votes": pd.to_numeric(x["Vote Total"])})
        x["dr"] = [party_dr(p, c, 2022, st) for p, c in zip(x.party, x.candidate)]
        g = collapse(x, ["county_fips"]).assign(race="senate", source="CA Secretary of State SOV 2022", notes="")
        rows_c.append(g.assign(year=2022, state_abbr=st))
        continue
    manual = RAW / f"manual_2022/{st.lower()}.csv"
    if manual.exists() or st in ("TN", "MI"):
        if manual.exists():
            x = pd.read_csv(manual, dtype=str)
            ALT_2022[st] = "manual: data/raw/manual_2022/" + manual.name
            INCOMPLETE_2022.pop(st, None)
        else:
            x = pd.read_csv(RAW / f"results_2022/openelections_{st.lower()}/20221108__{st.lower()}__general__county.csv", dtype=str)
            x = x[x.office == "Governor"]
        x["county_fips"] = [NAME2FIPS.get((st, norm_name(c))) for c in x.county]
        assert x.county_fips.notna().all(), x[x.county_fips.isna()].county.unique()
        x["votes"] = pd.to_numeric(x.votes, errors="coerce").fillna(0)
        x["dr"] = [party_dr(p, c, 2022, st) for p, c in zip(x.party, x.candidate)]
        race22 = races_for(2022, st)[0] if manual.exists() else "governor"
        g = collapse(x, ["county_fips"]).assign(race=race22, source=ALT_2022[st], notes="")
        rows_c.append(g.assign(year=2022, state_abbr=st))
        continue
    d = medsl_state(st)
    party = d.party_detailed.fillna(d.party_simplified)   # MEDSL codes DFL / Dem-NPL as OTHER in party_simplified
    d["dr"] = [party_dr(p, c, 2022, st) for p, c in zip(party, d.candidate)]
    d = fusion(d, ["office", "district", "special"])
    for race in races_for(2022, st):
        x = d[d.office == OFFICE[race]]
        note = ""
        if race == "senate" and (x.special == "TRUE").any() and (x.special == "FALSE").any():
            x, note = x[x.special == "FALSE"], "regular-term race used; special excluded"
        if race == "house_contested":
            x, n_ok, n_all = contested_house(x, "district")
            note = f"{n_ok} of {n_all} districts contested by both D and R"
        tot = x.groupby("dr").votes.sum()
        if x.empty or tot.get("D", 0) == 0 or tot.get("R", 0) == 0:
            notes22[st] = notes22.get(st, "") + f"{race}: no D-vs-R matchup, fell back; "
            continue
        if (2022, st) in AS_DEM:
            note += f"; independent {AS_DEM[(2022, st)]} counted as D"
        if st in RCV:
            note += "; ranked-choice state, first-round votes"
        if st in INCOMPLETE_2022:
            note += "; " + INCOMPLETE_2022[st]
        note = (notes22.get(st, "") + note).strip("; ")
        src = "MEDSL 2022-elections-official (precinct, aggregated)"
        sx = collapse(x, []).assign(race=race, source=src, notes=note, year=2022, state_abbr=st)
        if st not in INCOMPLETE_2022:
            rows_s.append(sx)
        if x.county_fips.notna().any():
            g = collapse(x[x.county_fips.notna()], ["county_fips"])
            rows_c.append(g.assign(race=race, source=src, notes=note, year=2022, state_abbr=st))
        break
c22 = pd.concat(rows_c, ignore_index=True)
# State totals for CA/TN come from their county sums.
s22 = pd.concat(rows_s + [c22[c22.state_abbr.isin(list(ALT_2022))].groupby(["state_abbr", "race", "source"], as_index=False)
                          [["dem_votes", "rep_votes", "total_votes"]].sum().assign(year=2022, notes="sum of counties")],
                ignore_index=True)

# ---------------------------------------------------------------- 2026
RX = {
    "senate": re.compile(r"(U\.?\s*S\.?\s*SENAT|UNITED STATES SENAT|US SENATE|MEMBER, UNITED STATES SENATE)", re.I),
    "governor": re.compile(r"^\s*(FOR\s+)?GOVERNOR\s*$", re.I),
    "house_contested": re.compile(r"(U\.?\s*S\.?\s*(HOUSE|REP)|UNITED STATES REP|REPRESENTATIVE IN CONGRESS|CONGRESSIONAL DISTRICT|"
                                  r"MEMBER, HOUSE OF REPRESENTATIVES|US HOUSE)", re.I),
}
EXCLUDE = re.compile(r"(STATE SENAT|STATE REP|STATE HOUSE|REGENT|LIEUTENANT|DELEGATE)", re.I)
counties_per_state = gaz.groupby("USPS").size()

def from_feed(st, f, src):
    """Manual or pushbuild CSV (state,level,county,contest,candidate,party,votes) -> county rows, state rows, coverage."""
    intended = races_for(2026, st)[0]
    rec = {"state_abbr": st, "race_2026": intended, "rcv": st in RCV, "source": src}
    if not f.exists():
        return None, None, {**rec, "county_rows": 0, "counties_matched": 0, "counties_in_state": counties_per_state.get(st, 0),
                            "state_total": False, "source_note": "no file in pushbuild repo"}
    d = pd.read_csv(f, dtype=str, low_memory=False).drop_duplicates()
    d = d[~d.candidate.fillna("").str.strip().str.match(NON_CANDIDATE)]
    d["votes"] = pd.to_numeric(d.votes, errors="coerce").fillna(0)
    d["dr"] = [party_dr(p, c, 2026, st) for p, c in zip(d.party, d.candidate)]
    d = fusion(d, ["contest"])
    x = d[d.contest.fillna("").str.contains(RX[intended]) & ~d.contest.fillna("").str.contains(EXCLUDE)]
    note = ""
    if intended == "house_contested" and not x.empty:
        x = x.assign(district=x.contest.map(district_of))
        base = x[x.level == "state"] if (x.level == "state").any() else x
        s = base.groupby(["district", "dr"]).votes.sum().unstack(fill_value=0).reindex(columns=["D", "R"], fill_value=0)
        ok = s.index[((s.D > 0) & (s.R > 0)).to_numpy()]
        x = x[x.district.isin(ok)]
        note = f"{len(ok)} of {len(s)} districts contested by both D and R"
    if (2026, st) in AS_DEM:
        note = (note + f"; independent {AS_DEM[(2026, st)]} counted as D").strip("; ")
    if st == "MO":
        note = (note + "; Kansas City election authority added to Jackson County").strip("; ")
    if st in RCV:
        note = (note + "; ranked-choice state, first-round votes").strip("; ")
    xc = x[x.level == "county"].copy()
    xc["county_fips"] = [NAME2FIPS.get((st, norm_name(c)), EXTRA_UNITS.get((st, norm_name(c)))) for c in xc.county]
    unmatched = sorted(xc[xc.county_fips.isna()].county.dropna().astype(str).unique())
    xc = xc[xc.county_fips.notna()]
    # Consistency check: per contest, county rows must add up to the statewide row for D and R (within 1%).
    # Counties in a contest that fails are dropped and listed, rather than kept with wrong numbers.
    xs_all = x[x.level == "state"]
    bad_counties, bad_contests = set(), []
    if not xs_all.empty and not xc.empty:
        sc = xs_all.groupby(["contest", "dr"]).votes.sum().unstack(fill_value=0).reindex(columns=["D", "R"], fill_value=0)
        cc = xc.groupby(["contest", "dr"]).votes.sum().unstack(fill_value=0).reindex(columns=["D", "R"], fill_value=0)
        cc = cc.reindex(sc.index, fill_value=0)
        for contest in sc.index:
            for p in "DR":
                if sc.loc[contest, p] > 0 and abs(cc.loc[contest, p] / sc.loc[contest, p] - 1) > 0.01:
                    bad_contests.append(contest)
                    bad_counties |= set(xc[xc.contest == contest].county_fips)
                    break
    if bad_counties:
        xc = xc[~xc.county_fips.isin(bad_counties)]
        note = (note + f"; county rows dropped (county sum != state total in: {', '.join(sorted(set(bad_contests)))})").strip("; ")
    no_dem = (not x.empty) and (x[x.dr == "D"].votes.sum() == 0)
    if no_dem:
        note = (note + "; no Democratic candidate in this race (decision needed)").strip("; ")
    g = collapse(xc, ["county_fips"]).assign(race=intended, source=src, notes=note, year=2026, state_abbr=st) \
        if not xc.empty else None
    xs = x[x.level == "state"]
    gs = collapse(xs, []).assign(race=intended, source=src, notes=note, year=2026, state_abbr=st) if not xs.empty else None
    return g, gs, {**rec, "county_rows": len(xc), "counties_matched": xc.county_fips.nunique(),
                "counties_in_state": counties_per_state.get(st, 0), "state_total": not xs.empty,
                "dropped_counties": ";".join(sorted(bad_counties)), "no_democrat": no_dem,
                "source_note": ("unmatched county names: " + ", ".join(unmatched))[:200] if unmatched else ""}


# NYT-derived county results (mike10010100/elections-2026, county_shifts.json). Shares are stored to 0.01 points
# with total votes, so vote counts are reconstructed as share x total. "i" holds an independent's share.
NYT_DIR = RAW / "results_2026/elections-2026/site_data"
NYT_FIELD = {"senate": "s26", "governor": "g26", "house_contested": "h26"}
NYT_SRC = "NYT results via mike10010100/elections-2026 (fetched 2026-11-26)"
nyt = json.load(open(NYT_DIR / "county_shifts.json"))["counties"] if (NYT_DIR / "county_shifts.json").exists() else {}
_ov = json.load(open(NYT_DIR / "overview.json")) if (NYT_DIR / "overview.json").exists() else {}
nyt_house = _ov.get("house_races", [])
NYT_STATEWIDE = {"senate": _ov.get("senate_races", []), "governor": _ov.get("governor_races", [])}
VALID_FIPS = set(gaz.GEOID)


def from_nyt(st):
    intended = races_for(2026, st)[0]
    field = NYT_FIELD[intended]
    recs = [c for c in nyt.values() if c["state"] == st and field in c]
    if not recs:
        return None, None, None
    note = ""
    if intended == "house_contested":
        races = [r for r in nyt_house if r.get("state") == st and not r.get("is_special")]
        contested = [r for r in races if {"DEM", "GOP"} <= {c.get("party") for c in r.get("candidates", [])}]
        if not races or len(contested) < len(races):
            return None, None, None   # county House totals would include uncontested districts
        note = f"{len(contested)} of {len(races)} districts contested by both D and R"
    as_dem = (2026, st) in AS_DEM
    if as_dem:
        note = (note + f"; independent {AS_DEM[(2026, st)]} counted as D").strip("; ")
    if st in RCV:
        note = (note + "; ranked-choice state, first-round votes").strip("; ")
    rows = []
    for c in recs:
        r = c[field]
        dem_pct = r["d"] + (r.get("i") or 0 if as_dem else 0)
        rows.append({"county_fips": c["fips"], "dem_votes": round(dem_pct / 100 * r["v"]),
                     "rep_votes": round(r["r"] / 100 * r["v"]), "total_votes": r["v"],
                     "pct_expected_vote": r.get("eevp")})
    g = pd.DataFrame(rows)
    gs = g[["dem_votes", "rep_votes", "total_votes"]].sum().to_frame().T
    gs = gs.assign(race=intended, source=NYT_SRC, notes=(note + "; sum of counties").strip("; "), year=2026, state_abbr=st)
    if as_dem:
        # County "i" shares add up every independent on the ballot (ID: Achilles + Fleming; NE: Osborn + Marvin).
        # Statewide, use candidate-level votes so only the named candidate counts as D.
        race = [r for r in NYT_STATEWIDE[intended] if r.get("state") == st and not r.get("is_special")]
        if race:
            cands = race[0]["candidates"]
            dem = sum(c["votes"] for c in cands if any(k in c["name"].upper() for k in AS_DEM[(2026, st)]))
            rep_ = sum(c["votes"] for c in cands if c.get("party") == "GOP")
            gs = pd.DataFrame([{"dem_votes": dem, "rep_votes": rep_, "total_votes": sum(c["votes"] for c in cands)}])
            gs = gs.assign(race=intended, source=NYT_SRC, notes=(note + "; candidate-level statewide totals").strip("; "),
                           year=2026, state_abbr=st)
        n_ind = sum(1 for c in race[0]["candidates"] if c.get("party") == "IND") if race else 0
        if n_ind > 1:
            note = (note + "; county D share includes all independents, not only the named one").strip("; ")
    min_eevp = g.pct_expected_vote.min()
    g = g[g.county_fips.isin(VALID_FIPS)]   # Connecticut is reported in its old counties; those do not match
    g = g.assign(race=intended, source=NYT_SRC, notes=note, year=2026, state_abbr=st)
    cov_rec = {"state_abbr": st, "race_2026": intended, "rcv": st in RCV, "source": NYT_SRC,
               "county_rows": len(g), "counties_matched": g.county_fips.nunique(),
               "counties_in_state": counties_per_state.get(st, 0), "state_total": True,
               "min_pct_expected_vote": min_eevp, "dropped_counties": "",
               "no_democrat": bool(gs.dem_votes.iloc[0] == 0),
               "source_note": "" if len(g) else "NYT counties do not match current county codes (CT planning regions)"}
    return (g if len(g) else None), gs, cov_rec


# Source priority for 2026: hand-collected file, then NYT-derived, then pushbuild.
rows_c, rows_s, cov = [], [], []
for st in ALL:
    manual = RAW / f"manual_2026/{st.lower()}.csv"
    if manual.exists():
        g, gs, rec = from_feed(st, manual, "manual: data/raw/manual_2026/" + manual.name)
    else:
        g, gs, rec = from_nyt(st)
        if rec is None or rec["counties_matched"] < rec["counties_in_state"]:
            pg, pgs, prec = from_feed(st, RAW / f"results_2026/us-2026-election-results/data/{st.lower()}.csv",
                                      "pushbuild/us-2026-election-results (unofficial, as of 2026-11-06)")
            if rec is None or prec["counties_matched"] > rec["counties_matched"]:
                g, rec = pg, prec
                gs = gs if gs is not None else pgs
    if g is not None:
        rows_c.append(g)
    if gs is not None:
        rows_s.append(gs)
    cov.append(rec)

c26 = pd.concat(rows_c, ignore_index=True)
s26 = pd.concat(rows_s, ignore_index=True)

cols = ["year", "state_abbr", "county_fips", "race", "dem_votes", "rep_votes", "total_votes", "pct_expected_vote",
        "source", "notes"]
counties = pd.concat([c22, c24, c26], ignore_index=True).reindex(columns=cols).sort_values(["year", "county_fips"])
states = pd.concat([s22, s24, s26], ignore_index=True).reindex(columns=[c for c in cols if c not in ("county_fips", "pct_expected_vote")])
states = states.sort_values(["year", "state_abbr"])
for df in (counties, states):
    df[["dem_votes", "rep_votes", "total_votes"]] = df[["dem_votes", "rep_votes", "total_votes"]].astype(int)
counties.to_csv(PROC / "election_counties.csv", index=False)
states.to_csv(PROC / "election_states.csv", index=False)

cov = pd.DataFrame(cov)
cov["needs_manual"] = (cov.counties_matched < cov.counties_in_state) | ~cov.state_total
cov.to_csv(PROC / "coverage_2026.csv", index=False)
print(counties.groupby("year").size().to_string())
print(states.groupby("year").size().to_string())
print("2022 fallbacks:", notes22)
