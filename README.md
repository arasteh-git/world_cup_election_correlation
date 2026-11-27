# World Cup hosting and the 2026 midterms

Did metro areas that hosted 2026 FIFA World Cup matches vote differently in the November 2026 midterms than comparable metros that did not?

**Status:** preliminary. The data pipeline is complete, and the first two models have been run. Results and their limits are in [`writeup.md`](writeup.md). The short version so far: host metros voted about 4 points more Democratic than other large metros (95% CI −0.4 to +8.4), but compared with the rest of their own states they showed no shift (−1.6 points, 95% CI −5.2 to +1.9). Placebo and robustness checks are still to come.

## Design in brief

- **Units:** the 50 largest U.S. metro areas, split into metro-state pieces where they cross state lines. 65 pieces after exclusions, 18 of them in the 12 host metros.
- **Outcome:** each piece's 2026 margin in its state's top race (Senate, else governor, else contested House).
- **Baselines:** the 2024 presidential and 2022 margins.
- **Controls:** density, education, income, and race and ethnicity shares from the ACS 2020–2024.
- **Models:** weighted least squares, run overall and relative to the rest of the state, with heteroskedasticity-robust and state-clustered standard errors.

Every choice and the reason for it is in [`decisions.md`](decisions.md).

## Repository

| Path | Contents |
|---|---|
| `scripts/01_build_geography.py` | top-50 metros, their counties and metro-state pieces; host flags from `data/reference/venues.csv` |
| `scripts/02_build_acs.py` | ACS controls for pieces, states and counties |
| `scripts/03_build_elections.py` | county and state vote totals for 2022, 2024 and 2026 under the race rule |
| `scripts/04_check_coverage.py` | share of each piece's population with results, by year |
| `data/reference/venues.csv` | the 11 U.S. stadiums, their counties and match counts |
| `data/processed/` | outputs of the scripts |
| `analysis.ipynb` | analysis: builds the piece table and runs the models |
| `steps.md` | the analysis plan and what remains to be done |
| `decisions.md` | decisions and reasons |
| `writeup.md` | results so far |

## Reproducing

Raw inputs go in `data/raw/`, which is not tracked. Each script's docstring lists the sources and download URLs.

```
python -m venv .venv
.venv/bin/pip install pandas openpyxl statsmodels jupyter
.venv/bin/python scripts/01_build_geography.py
.venv/bin/python scripts/02_build_acs.py
.venv/bin/python scripts/03_build_elections.py
.venv/bin/python scripts/04_check_coverage.py
```

Then run `analysis.ipynb`.

The processed county and state vote counts are tracked in `data/processed/`, so the notebook runs without the raw downloads.

## How I used AI tools

I used Claude Code to help find sources, write the data-cleaning scripts and check their output against certified results. I set the research design, made the decisions recorded in `decisions.md`, and wrote and ran the analysis.

## Data sources

- **2026 results:** New York Times county results, as collected by [mike10010100/elections-2026](https://github.com/mike10010100/elections-2026), counts as of 2026-11-26.
- **2024 results:** county presidential results compiled by tonmcg (AP-based).
- **2022 results:** MIT Election Data and Science Lab precinct returns, with the California Secretary of State and OpenElections (Tennessee, Michigan) where the MEDSL files were incomplete.
- **Geography and demographics:** U.S. Census Bureau CBSA delineations (July 2023), Vintage 2024 population estimates, Gazetteer files, and ACS 2020–2024 5-year estimates.
- **Venues and match counts:** FIFA World Cup 2026 schedule.
