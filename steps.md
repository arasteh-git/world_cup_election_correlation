# Analysis plan

How the data in this repo becomes results, and what is still to do. The reasons for each choice are in `decisions.md`.

## Sample

The analysis sample is **65 metro-state pieces (18 hosts, 47 non-hosts)** and **48 states**. Connecticut, DC and Indiana are excluded (see `decisions.md`). Their rows are still in `metro_pieces.csv` and `states.csv`, flagged in `exclude_reason`.

| Year | Pieces in the sample with every county covered |
|---|---|
| 2024 (president) | 65 of 65 |
| 2022 (statewide race) | 65 of 65 |
| 2026 (statewide race) | 65 of 65 |

The 2026 source is New York Times results, collected by the `mike10010100/elections-2026` repo, as of 2026-11-26. A few states were still counting then: in their least-counted county, Oregon was at 82% of the expected vote, Maine 84%, Illinois 86% and New York 91%. `pct_expected_vote` in `election_counties.csv` records this for every county. Every 2026 result is labeled "as of 2026-11-26".

## Progress (2026-11-27)

**Done:** the piece table (in `analysis.ipynb`) and models A and B, each with HC1 and state-clustered standard errors. Results are in `writeup.md`.

| Model | N (hosts) | Host effect | 95% CI (larger SE) | Grade |
|---|---|---|---|---|
| A. Overall | 64 (18) | +4.0 pts | −0.4 to +8.4 | suggestive |
| B. Relative to state | 64 (18) | −1.6 pts | −5.2 to +1.9 | not supported |

**Next, in order:**
1. **Rerun model A on all 65 pieces.** It currently uses `metro_acs_results_rel`, which drops Rhode Island. Only model B needs that drop.
2. **Placebo (model E).** `margin_2024 ~ margin_2022 + host_metro + controls`. A host "effect" here means model A is picking up an existing trend in host metros.
3. **Statewide effect or state confounding?** Model B can't see an effect that lifts a whole state, because it subtracts the state out. So model A's +4 has two explanations the current models can't separate: hosting moved the whole state, or host states shifted for unrelated reasons (candidates, races). Three checks:
   - **Model A with a host-state indicator added.** A host state is a stadium state, or a state with at least 10% of a host metro: the `host_state_main` column in `states.csv` (see `decisions.md`). That's 11 states: the 9 with stadiums plus NY and KS. Merge it onto the piece table by `state_abbr`, then fit `margin_2026 ~ ... + host_metro + host_state_main`. `host_metro` is then identified mainly from the 13 non-host pieces in host states: Riverside, San Diego, Sacramento, Fresno (CA); Tampa, Orlando, Jacksonville (FL); San Antonio, Austin (TX); St. Louis (MO); Pittsburgh (PA); Portland's WA piece; Providence's MA piece. Philadelphia's DE and MD pieces and Boston's NH piece are host pieces in non-host states.
     - The +4 moves onto `host_state_main` and `host_metro` drops to about 0: the shift is statewide. That fits either explanation, but rules out a local-only effect.
     - `host_metro` stays positive: there is something local on top.
   - **Robustness:** swap in `host_metro_in_state` (14 states, adds DE, NH and MD) and the stadium-only `host_state` (9 states).
   - **Placebo with the host-state indicator.** Run the placebo with `host_state_main` added. If host states already shifted toward D from 2022 to 2024, before any games, unrelated state trends become the more likely explanation.
   - **Model F (state level)** with `host_state_main`. It tests the statewide version directly, but it's weak: 11 host states out of 48, and each state's swing depends heavily on its own candidates.

   A statewide effect needs a mechanism that reaches voters far from any stadium (Pensacola for Miami, El Paso for Houston). The write-up should say so if it presents one.
4. **Charts.** Save to `figures/` for the write-up:
   - A coefficient plot: the host estimate and 95% CI (larger SE) from each model (A, B, placebo, A with host state) side by side.
   - A scatter of 2024 vs 2026 margin, one dot per piece, hosts highlighted, sized by votes.
5. **Model B variants:**
   - Add `relative_margin_2024` as a control, since pieces far from their state's margin tend to move back toward it.
   - Rebuild the rest of state by subtracting all host pieces in the state, not just the current piece. This matters for CA (LA, SF, SJ) and TX (Dallas, Houston). If the host coefficient moves toward model A's, other hosts in the comparison group were hiding an effect.
   - Use `relative_swing_vs2022` as the outcome.
6. **Robustness (D)** on A and B, leave-one-host-metro-out first. With 12 host metros, one metro could drive the result.
7. **Dose (C).**
8. **VIFs** for model A: `host_metro`'s, and the education pair's.
9. **Side finding, only if it goes in the write-up:** the Asian-share coefficient in model B (−0.42, precise). Check that it survives dropping the Bay Area pieces first.
10. **Update `writeup.md` and the status line in `README.md`** with the new results and final grades.

## Files

**Built by the scripts, in `data/processed/`:**

| File | One row per | What's in it |
|---|---|---|
| `metro_pieces.csv` | metro-state piece (71) | `piece_id`, metro name and rank, population, land area, `pop_density_sqmi`, `share_of_metro_pop`, `host_metro`, `games_metro`, `stadium_in_piece`, `host_metro_excl_sf` |
| `metro_counties.csv` | county in a top-50 metro (420) | county → `piece_id` crosswalk, county population, `stadium_in_county` |
| `acs_pieces.csv` | piece | income, education and race shares (ACS 2020–2024) |
| `states.csv`, `acs_states.csv` | state + DC | `host_state_main` (main), `host_metro_in_state`, `host_state` (stadium only), `games_state`, ACS controls |
| `election_counties.csv` | county × year | `dem_votes`, `rep_votes`, `total_votes`, `pct_expected_vote` (2026 only), which race was used, source, notes |
| `election_states.csv` | state × year | same, statewide |
| `coverage_2026.csv` | state | the 2026 source used, county coverage, the least-counted county's share of expected vote |
| `piece_coverage.csv` | piece | share of population with results each year, and the missing counties |

**Inputs and scripts:**
- `data/reference/venues.csv`: the 11 US stadiums, their counties and match counts, entered by hand from the FIFA schedule.
- `scripts/`: the build scripts, numbered 01–04, run in order from the repo root. Each docstring lists its sources and download URLs.

## Refreshing the 2026 counts

`git -C data/raw/results_2026/elections-2026 pull`, then rerun scripts 03 and 04 and update the "as of" date. For Maine and Alaska, final-round statewide totals can be added by hand if published; county data stay first-round. Neither has a top-50 metro, so only the state-level model is affected.

## Building the analysis table (one row per piece)

1. Join `election_counties.csv` to `metro_counties.csv` on `county_fips`. Sum `dem_votes`, `rep_votes` and `total_votes` by `piece_id` and `year`.
2. Drop pieces with a non-empty `exclude_reason`, and the same for states. Check that `piece_coverage.csv` shows `pop_covered_YYYY == 1.0` for every remaining piece and year. A partly covered piece gives a wrong margin.
   For a robustness check, also drop pieces where any county has `pct_expected_vote` under 95. Late-counted ballots often lean one way, so incomplete counts can bias a margin.
3. Compute for each year `margin_YYYY = (dem - rep) / total`, and the two-party version `(dem - rep) / (dem + rep)` as a robustness check.
4. Pivot to wide format: `margin_2022`, `margin_2024`, `margin_2026`, `total_votes_2026`.
5. Merge `metro_pieces.csv` and `acs_pieces.csv` on `piece_id`.
6. Build the relative-to-state outcome:
   - Statewide totals come from `election_states.csv`.
   - For each year, `rest_of_state = state totals − piece totals`, and `relative_margin_YYYY = margin_piece − margin_rest_of_state`.
   - `relative_swing = relative_margin_2026 − relative_margin_2024`, and a second version against 2022.
   - Rhode Island's piece is the whole state, so its relative margin is undefined and it drops out of model B.
7. Check the table: number of rows, number of hosts, no missing values in the model variables, and the margins of a few familiar metros.

## Models

Weighted least squares with `weights = total_votes_2026`, with HC1 and state-clustered standard errors (see `decisions.md`).

**A. Overall (main model)**
`margin_2026 ~ margin_2024 + margin_2022 + host_metro + log(pop_density_sqmi) + pct_bachelors_plus + pct_graduate_plus + log(median_hh_income) + race shares (white non-Hispanic left out)`

**B. Relative to state**
`relative_swing ~ host_metro + the same controls`

**C. Dose:** replace `host_metro` with `games_metro`, measured in matches. Expect little difference from A, because game counts barely vary (6 to 9).

**D. Robustness, run on A and B:**
- Swap in `host_metro_excl_sf` (San Jose as the only Bay Area host).
- Drop pieces with `share_of_metro_pop < 0.05`.
- Only `stadium_in_piece == 1` treated, with the other host pieces dropped.
- Leave one host metro out at a time.
- A lean model with only the baseline margins, density, bachelor's+ and Hispanic share.
- Two-party margin instead of total-vote margin.

**E. Placebo:** model A with `margin_2024` as the outcome and `margin_2022` as the baseline, before any games were played. Hosts were announced in June 2022, but nothing happened on the ground until 2026. A "host effect" here means host metros were already trending differently, and the main estimate is confounded by it.

**F. State level (secondary):** the same structure as A, using `election_states.csv` and `acs_states.csv`, with `host_state_main` (11 host states of 48). `host_metro_in_state` (14) and the stadium-only `host_state` (9) serve as robustness checks. `games_state` counts stadium-state games only.

## Reporting

Following the rules in `decisions.md`, each model reports:
- N, the number of hosts, and the design (overall or relative-to-state; WLS, and the standard-error type).
- The host coefficient in percentage points with its 95% CI.
- Whether the placebo passed.
- A grade: supported, suggestive or not supported.

Robustness results go in one table, so a reader can see whether the sign and size hold up. The write-up also states what the result does not show: it can't tell openness apart from enforcement backlash, and it says nothing about individual voters.
