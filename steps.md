# Steps

How to go from the data in this repo to results. The data is collected and cleaned; the analysis is yours. Reasons for each choice are in `decisions.md`.

## Where things stand (2026-11-26)

| Year | Pieces with every county covered | Gaps |
|---|---|---|
| 2024 (president) | 71 of 71 | none |
| 2022 (statewide race) | 66 of 71 | Indiana pieces partly missing (MEDSL file incomplete); DC has no D-vs-R race |
| 2026 (statewide race) | 31 of 71 | 21 states with metro pieces have no county data yet, and NJ, MI, KS and MO are partial; see step 1 |

Of the 12 host metros, Dallas, Houston, Miami, Atlanta, Seattle and the Pennsylvania piece of Philadelphia are complete for 2026. New York, Los Angeles, San Jose, San Francisco, Boston and Kansas City are not, and neither are the New Jersey, Delaware and Maryland pieces of Philadelphia.

We use the latest available 2026 counts, not certified results (see `decisions.md`). Record the date of every count you use.

## Files

**Built by the scripts, in `data/processed/`:**

| File | One row per | What's in it |
|---|---|---|
| `metro_pieces.csv` | metro-state piece (71) | `piece_id`, metro name and rank, population, land area, `pop_density_sqmi`, `share_of_metro_pop`, `host_metro`, `games_metro`, `stadium_in_piece`, `host_metro_excl_sf` |
| `metro_counties.csv` | county in a top-50 metro (420) | county → `piece_id` crosswalk, county population, `stadium_in_county` |
| `acs_pieces.csv` | piece | income, education and race shares (ACS 2020–2024) |
| `states.csv`, `acs_states.csv` | state + DC | `host_state`, `games_state`, `host_metro_in_state`, ACS controls |
| `election_counties.csv` | county × year | `dem_votes`, `rep_votes`, `total_votes`, which race was used, source, notes |
| `election_states.csv` | state × year | same, statewide |
| `coverage_2026.csv` | state | what the 2026 data has and whether manual collection is needed |
| `piece_coverage.csv` | piece | share of population with results each year, and the missing counties |

**Inputs and scripts:**
- `data/reference/venues.csv`: the 11 US stadiums, their counties and match counts, entered by hand from the FIFA schedule.
- `scripts/`: the build scripts, numbered 01–04. Run them in order from the repo root with `.venv/bin/python scripts/0X_....py`.

## Step 0: setup

1. Install the regression library: `.venv/bin/pip install statsmodels`. `pandas` and `openpyxl` are already installed.
2. If `data/raw/` is ever deleted, every source in it can be downloaded again. The URLs are in the docstrings at the top of each script.

## Step 1: fill the 2026 gaps

Do this before any 2026 analysis. Work in priority order.

1. **Pull the latest version of the automatic source first,** in case it has added states since Nov 6:
   `git -C data/raw/results_2026/us-2026-election-results pull`
   Then rerun scripts 03 and 04 and check `piece_coverage.csv` again.
2. **Collect what is still missing from each state's official results page.** Use the latest posted counts, certified or not, and note the date you retrieved them. Save each state as `data/raw/manual_2026/<st>.csv` with the columns `state,level,county,contest,candidate,party,votes`:
   - `level` is `county` for county rows, plus one set of `state` rows with statewide totals.
   - `contest` must name the race, e.g. "U.S. Senate" or "Governor". For House states, include the district number, e.g. "U.S. House District 5".
   - The script reads that file instead of the pushbuild one, then checks that the county rows add up to the statewide rows.

   Priority order:
   - **Host-metro states:** CA (governor; covers LA, San Jose and San Francisco), NY (governor), NJ (Senate), MA (Senate), NH (Senate), KS (Senate), MO (House; only Jackson and Clay counties are missing, both in MO-5), DE (Senate), MD (governor).
   - **Other states with metro pieces:** IL, AZ, MI, WI, NV, OR, KY, TN, MS, OK, UT, AL, RI, CT, DC, WV. The California file also covers Riverside, San Diego, Sacramento and Fresno.
   - **Statewide totals only, for the state-level analysis:** every state with `state_total = False` in `coverage_2026.csv`.
3. **Ranked-choice states (ME, AK):** add the final-round statewide totals if they are published. County data stay first-round.
4. **Indiana 2022:** collect county-level 2022 Senate results (Young vs McDermott) from the Indiana Election Division. Save them as `data/raw/manual_2022/in.csv` with the columns `county,candidate,party,votes`.
5. Rerun `03_build_elections.py` and `04_check_coverage.py`. Write down the date of the counts you used.
6. Settle the open question at the bottom of `decisions.md`: whether to code race as shares or as categories.

You can run the analysis on the complete pieces now, as a dry run. Label those results preliminary, because the missing pieces are not missing at random: most are hosts or are in large blue states.

## Step 2: build the analysis table (one row per piece)

1. Join `election_counties.csv` to `metro_counties.csv` on `county_fips`. Sum `dem_votes`, `rep_votes` and `total_votes` by `piece_id` and `year`.
2. Keep only pieces where `piece_coverage.csv` shows `pop_covered_YYYY == 1.0` for every year you use. A partly covered piece gives a wrong margin.
3. Compute for each year: `margin_YYYY = (dem - rep) / total`. Also compute the two-party version, `(dem - rep) / (dem + rep)`, as a robustness check.
4. Pivot to wide format: `margin_2022`, `margin_2024`, `margin_2026`, `total_votes_2026`.
5. Merge `metro_pieces.csv` and `acs_pieces.csv` on `piece_id`.
6. Build the relative-to-state outcome:
   - Statewide totals come from `election_states.csv`.
   - For each year, `rest_of_state = state totals − piece totals`, and `rel_margin_YYYY = margin_piece − margin_rest_of_state`.
   - `rel_swing = rel_margin_2026 − rel_margin_2024`, and a second version against 2022.
   - Subtract the piece from the state total first. Otherwise large pieces, such as LA at about a third of California, are partly compared with themselves.
7. If you code race as categories (the open question in `decisions.md`), build them here.
8. Check the table: number of rows, number of hosts, no missing values in the model variables. Look at the margins of a few metros you know.

## Step 3: models

Use weighted least squares with `weights = total_votes_2026`. Use heteroskedasticity-robust standard errors (HC1), and also try clustering by state. Many states contain only one piece, so cluster-robust standard errors will be unstable; report both.

**A. Overall (main model)**
`margin_2026 ~ margin_2024 + margin_2022 + host_metro + log(pop_density_sqmi) + pct_bachelors_plus + pct_graduate_plus + log(median_hh_income) + race variables`

**B. Relative to state**
`rel_swing ~ host_metro + the same controls` (baseline margins are optional here)

**C. Dose:** replace `host_metro` with `games_metro`. Its scale is matches. Expect little difference from A, because game counts barely vary (6 to 9).

**D. Robustness, run on A and B:**
- Swap in `host_metro_excl_sf` (San Jose as the only Bay Area host).
- Drop pieces with `share_of_metro_pop < 0.05`.
- Only `stadium_in_piece == 1` treated, with the other host pieces dropped.
- Leave one host metro out at a time.
- A lean model with only the baseline margins, density, bachelor's+ and Hispanic share.
- Two-party margin instead of total-vote margin.

**E. Placebo:** run model A with `margin_2024` as the outcome and `margin_2022` as the baseline, before any games were played. Hosts were announced in June 2022, but nothing happened on the ground until 2026. A "host effect" here means host metros were already trending differently, and the main estimate is confounded by it.

**F. State level (secondary):** the same structure as A, using `election_states.csv` and `acs_states.csv`, with `host_state` or `games_state`. That's about 45 usable states, of which about 8 to 9 hosts have data.

## Step 4: report

Follow the reporting rules in `decisions.md`. For each model, report:
- N, the number of hosts, and the design (overall or relative-to-state; WLS, and the standard-error type).
- The host coefficient in percentage points with its 95% CI.
- Whether the placebo passed.
- A grade: supported, suggestive or not supported.

Put the robustness results in one table, so a reader can see whether the sign and size hold up. Say what the result does not show: it can't tell openness apart from enforcement backlash, and it says nothing about individual voters.

## When to ask Claude

These are good points to bring me in:
- Parsing a state's official results file into the `manual_2026` format.
- Checking a model specification or reading output you're unsure about.
- Reviewing the write-up against the reporting rules.
