# Decisions

What we chose and why. "You" means a choice you made; "Claude" means a choice I made while building the data, which you can overturn. Open questions are at the bottom.

## Research question and theory

**Question.** Did hosting 2026 World Cup matches shift a place's vote in the November 2026 midterms?

**Theory (you).** Contact with fans and teams from around the world makes residents less receptive to nationalist politics. The predicted sign is a shift toward Democrats in host places, relative to comparable places that did not host.

**A competing explanation the design cannot rule out.** Immigration enforcement or heavy security around the games could also move votes away from Republicans, through backlash instead of openness. Both predict the same sign, so a positive result supports "hosting moved votes" more strongly than it supports the openness mechanism.

## Unit of analysis

**Metro-state pieces of the 50 largest metro areas (you, details by Claude).** We rank metros by the Census Vintage 2024 population estimates, using the July 2023 metro delineations. Metros that cross state lines are split by state, because each side votes in a different statewide race. Kansas City, for example, becomes `28140_MO` and `28140_KS`. That gives 71 pieces. Election results are reported by county, so each piece is the sum of its counties.

Restricting the sample to large metros means host places are compared with other big metros rather than with rural counties. Host metros are large by construction, so a comparison with all counties would mostly pick up differences between cities and the rest of the country.

**Excluded: Connecticut, DC and Indiana (you).** Their rows stay in the data with an `exclude_reason`, and every model filters them out. That leaves 65 pieces (18 hosts, 47 non-hosts) and 48 states.
- **Connecticut** (Hartford): 2026 results are only available in the old counties, which don't match the planning regions used everywhere else.
- **DC:** no 2026 data, and no D-vs-R race in 2022.
- **Indiana** (Indianapolis, plus the Indiana pieces of Chicago, Cincinnati and Louisville): 2022 results are incomplete. Its 2024 and 2026 data are fine, but dropping it everywhere keeps one sample across all models.

Cost: 2.7% of the population, no hosts, six comparison units. The comparison group's demographics and 2024 margin are unchanged after the cut (bachelor's+ 39.1% both ways, mean 2024 margin +2.0 both ways), so this mainly costs a little precision.

**Some pieces are tiny.** The Maryland piece of Philadelphia is 1.7% of that metro. `share_of_metro_pop` in `metro_pieces.csv` lets you drop small pieces as a robustness check.

**State-level analysis (you).** This is secondary. One stadium in a state of 39 million dilutes any effect, and five states have no statewide race in 2026.

## Treatment

**Host indicator plus a separate games count (you).** `host_metro` = 1 for every piece of a metro that contains a stadium. `games_metro` keeps the match count (78 US matches in total) for later dose-response work.

**The whole metro counts as treated, not only the stadium's county (Claude).** Fans, fan zones and media coverage spread across a metro. The New York piece is treated even though MetLife Stadium is in New Jersey. `stadium_in_piece` marks the piece with the stadium if you want the narrower definition.

**San Jose and San Francisco are both hosts (you).** Levi's Stadium is in Santa Clara County, which the Census places in the San Jose metro. FIFA calls the venue "San Francisco Bay Area", and the fan festival was in San Francisco, so the Bay Area's exposure covers both metros. Both get `host_metro` = 1 and `games_metro` = 6, giving 12 host metros and 18 host pieces. `stadium_in_piece` is 1 for San Jose only. `host_metro_excl_sf` treats San Jose as the only host, for a robustness check.

When you add up games across metros, the venue's 6 matches appear twice, so the sum is 84 instead of 78. Use `data/reference/venues.csv` for the true total.

**A host state is a stadium state, or a state that holds a large part of a host metro (you).** Kansans in the Kansas City suburbs were as exposed to the Arrowhead matches as Missourians, and New Yorkers to the MetLife matches. The column is `host_state_main` in `states.csv`. It covers 11 states: the 9 with a stadium (CA, FL, GA, MA, MO, NJ, PA, TX, WA) plus NY (64% of the New York metro) and KS (41% of Kansas City).

Three states with small pieces of a host metro are left out: Delaware (9.3% of the Philadelphia metro), New Hampshire (9.1% of Boston) and Maryland (1.7% of Philadelphia). These are edges of their metros that few visitors would have reached. The rule, as coded in `01_build_geography.py` (`MIN_HOST_SHARE`), is: a non-stadium state counts if it holds at least 10% of a host metro's population. The cutoff sits in the gap between Kansas (41%) and Delaware (9.3%), so any value from 10% to 40% gives the same 11 states.

Two alternative columns are kept for robustness checks: `host_metro_in_state` (14 states, adding DE, NH and MD) and `host_state` (the 9 stadium states only).

**Not modeled (you).** Team base camps, which national teams played where, and fan festivals. These are too much work for a first pass.

## Outcome and baselines

**Statewide race rule (you).** Use the U.S. Senate race. If there is no Senate race that year, use governor. If there is neither, sum all U.S. House races, dropping uncontested ones.

- **"Uncontested" (Claude).** A district counts only if both a Democrat and a Republican received votes. This also drops D-vs-D and R-vs-R top-two races in California and Washington, which have no D-vs-R margin.
- **States using House votes in 2026:** IN, MO, ND, UT, WA, DC.
- **States using House votes in 2022:** DE, MS, MT, NJ, VA, WV. DC had no Republican in 2022, so it has no 2022 baseline.
- **Fallback (Claude).** If the chosen race has no D-vs-R matchup, the next race in the rule is used. This only came up for DC.
- **Two Senate races in one state** (Oklahoma 2022, California 2022). We use the regular full-term race and exclude the special.
- **Georgia 2022.** We use the November general election, not the December runoff, to match the date of every other state's election.

**Candidates counted as Democrats.** In each of these races, no Democrat was on the ballot and an independent was the main opponent of the Republican.
- Nebraska 2026 Senate: Dan Osborn (you).
- Idaho 2026 Senate: Todd Achilles (you). The other independent in that race, Natalie Fleming, counts as "other".
- South Dakota 2026 Senate: Brian Bengs (you).
- Utah 2022 Senate: Evan McMullin. This applies the same rule by analogy (Claude).

**Ranked-choice states, Maine and Alaska (you).** Use the final-round margin if it's available, otherwise the first round. County-level data are first-round only. Final-round tallies are usually published statewide only, so the state-level analysis can use them if you add them by hand.

**California 2026 governor (you).** The general election was D vs R, so it stays in the sample.

**Margin in percentage points, weighted by total votes (you agreed).** Margin = (D − R) / total votes. Raw D − R vote counts would change mechanically with turnout, which drops between a presidential year and a midterm, and they would let Los Angeles dominate the fit. Weighting a percentage margin by total votes gives large places more influence without those problems.

**Baselines (you).** The 2024 presidential margin is the main baseline, because it is the same race everywhere. The 2022 margin from the same race rule is the secondary baseline. In some states the 2022 race is a different office from the 2026 race. The relative-to-state outcome below absorbs most of that.

**Two analyses (you).**
1. **Overall:** 2026 margin on the 2024 and 2022 margins, host indicator and controls.
2. **Relative to state:** the piece's margin minus the rest of its state's margin in the same race, in 2026 compared with the baseline year. Candidate quality, office type and statewide mood affect the piece and the rest of its state alike, so they cancel out.

## Controls

All controls come from the ACS 2020–2024 5-year estimates. For metro-state pieces we use Census's own state-metro geography (summary level 320), so the medians are exact rather than averages of county medians.

| Variable | Definition | Decided by |
|---|---|---|
| `pop_density_sqmi` | 2024 population estimate / land area (Census Gazetteer) | you |
| `pct_bachelors_plus` | bachelor's degree or higher, age 25+ | you |
| `pct_graduate_plus` | master's, professional or doctorate, age 25+ | you; Claude included professional degrees and doctorates in "master's or higher" |
| `median_hh_income` | median household income | you |
| `pct_white_nh`, `pct_black_nh`, `pct_asian_nh`, `pct_hispanic`, `pct_other_nh` | mutually exclusive shares; Hispanic of any race | you, see the open question |

`pct_graduate_plus` is a subset of `pct_bachelors_plus`, so the two move together. With both in the model, read the graduate coefficient as the effect of more graduate degrees at a fixed bachelor's-or-higher share.

## Standard errors

**Both HC1 and state-clustered standard errors are reported for every model (you).** The coefficients are the same either way. Only the uncertainty around them changes.

- **HC1** lets the size of the error differ across pieces, which is needed because small pieces miss by more than large ones. It assumes each piece's error is independent of the others.
- **Clustered by state** also lets errors be correlated within a state. Pieces in the same state share a race, candidates and statewide mood. If the Texas Republican ran ahead everywhere in Texas, Dallas, Houston, San Antonio and Austin all miss in the same direction. HC1 would count them as four independent observations, and clustering counts them closer to one. When that correlation is real, clustered standard errors are larger, because there is less independent information than the row count suggests.

Neither is clearly right for this sample, which is why both are reported. The sample has about 40 states, and most contain a single piece. Cluster-robust standard errors are unreliable with few, uneven clusters and tend to be biased downward. A clustered standard error smaller than the HC1 one is therefore read as noise in the cluster estimate, not as extra precision.

**Rule:** each finding is graded on the larger of the two standard errors. If they differ by much, the write-up says so.

## Data sources and the fixes applied

| Year | Source | Fixes |
|---|---|---|
| 2024 | tonmcg county presidential results (AP-based) | none needed; Connecticut is already in planning regions |
| 2022 | MIT Election Lab (MEDSL) precinct returns, summed to counties | dropped county-total rows mixed into precinct rows (NJ, ID); dropped junk "candidate" rows (NY, MI); used TOTAL rows where both totals and vote-mode rows existed (AZ, GA); fixed party labels (MN DFL, ND Dem-NPL, NM missing parties, WY nominee mislabeled); fusion voting (NY, CT) counts every party line toward the candidate's major party; CT towns mapped to the new planning regions with the Census crosswalk |
| 2022 | California Secretary of State | MEDSL's CA file is cut off at Excel's 1,048,575-row limit and has no Senate rows |
| 2022 | OpenElections TN and MI | MEDSL's TN file has no governor rows; MEDSL's MI file has duplicate and junk rows |
| 2026 | NYT results, as collected by `mike10010100/elections-2026` (`county_shifts.json`, `overview.json`), fetched 2026-11-26 | main source. The file stores D and R shares to 0.01 points with total votes, so vote counts are rebuilt as share × total. For House-vote states, every district is checked to have both a D and an R. Its independent share adds up all independents, so statewide totals for NE, ID and SD use candidate-level votes for the named independent only. Connecticut is in the old counties and can't be used for Hartford |
| 2026 | pushbuild/us-2026-election-results (as of 2026-11-06) | fallback only, used when the NYT data lacks a state; currently none. Compared with the NYT data, it agrees within 0.05 points on average in most states, but it has stale counts (CO, WA), shifted county names (NC) and missing votes (MO-5, Miami County KS) |

**Validation.** 2022 statewide D and R shares match the certified results to within about 0.2 points in every state checked. Indiana's 2022 MEDSL file covers only 39 of 92 counties, so Indiana has no 2022 state total and its metro pieces are partly missing.

## How results are reported

This follows the evidence-grading approach in So (2026), "It Is Not a Style, It Is a Register":

- Every estimate states its design, its N (pieces, and how many are hosts), the effect size in percentage points, and a 95% confidence interval.
- Every claim is labeled as one of: **supported** (survives the robustness checks and the placebo), **suggestive** (right sign, wide interval or fragile), or **not supported**.
- A finding is never stated more strongly than its design allows. With 12 host metros, "we cannot rule out effects of up to X points" is often the honest summary.
- Write-ups use plain prose and say each thing once, with no stock phrases or reframing constructions.

## Open questions

1. **Race variables: shares or threshold dummies?** You suggested dummies for White/Black/Asian/Hispanic above 30/40/50%. I recommend continuous shares, for three reasons:
   - Cutoffs throw away information (a 49% and a 31% Hispanic piece look the same).
   - The 30/40/50 cutoffs are arbitrary, and results can change depending on which one you pick.
   - Four groups × three cutoffs is 12 nested, highly correlated dummies on about 70 units.

   If you want a categorical version, use one variable for the largest group, or one cutoff per group. Leave one category out either way.

## Resolved

- **2026 results: use the counts available now (you).** By Nov 26 almost all ballots are counted, and certified totals should differ only slightly. Every write-up states the date of the counts used (2026-11-26 for the NYT-derived data).
- **2026 source: NYT-derived data (you asked; Claude checked it).** AP's results require a paid license, so we use a public repo that collects NYT's county results. It is a secondary source with no license file. Vote counts are facts, and we cite both the NYT and the repo. We keep the raw files out of git and don't redistribute them.
