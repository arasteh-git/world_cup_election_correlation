# Did hosting World Cup matches shift the 2026 midterm vote?

**Status: preliminary.** Two of the planned models have been run. The placebo and robustness checks have not, so no result here is final. 2026 results are counts as of 2026-11-26, before certification.

## Question

Eleven U.S. stadiums hosted 78 matches of the 2026 World Cup in June and July 2026. Did the metro areas around them vote differently in the November 2026 midterms than comparable metros that did not host?

The outcome is the Democratic-minus-Republican margin, so a positive host effect means host places moved toward Democrats relative to comparable places. One possible channel is that contact with visiting fans and teams makes residents less receptive to nationalist politics. Others predict the same sign, such as a backlash against immigration enforcement or security around the games, and this design cannot tell them apart. The question here is only whether the vote moved.

## Data and design

- **Units:** the 50 largest metro areas, split where they cross state lines, because each side votes in a different statewide race. After excluding Connecticut, DC and Indiana for missing data, 65 metro-state pieces remain. 18 of them belong to the 12 host metros.
- **Treatment:** `host_metro` = 1 for every piece of a metro with a stadium. San Francisco and San Jose both count as hosts for the Levi's Stadium matches.
- **Outcome:** the margin, (D − R) / total votes, in each state's top race: Senate, else governor, else contested House races combined.
- **Baselines:** the 2024 presidential margin and the 2022 margin under the same race rule.
- **Controls (ACS 2020–2024):** log population density, bachelor's+ share, graduate+ share, log median household income, and race and ethnicity shares (white non-Hispanic as the reference).
- **Estimation:** weighted least squares, weighted by 2026 total votes. Standard errors are computed both heteroskedasticity-robust (HC1) and clustered by state. Each result is graded on the larger of the two.

The full list of choices and the reasons for them is in [`decisions.md`](decisions.md).

Two models were run:

- **A. Overall:** 2026 margin on the baselines, host indicator and controls. This compares host pieces with non-host pieces anywhere in the country.
- **B. Relative to state:** the change from 2024 to 2026 in the piece's margin minus the margin in the rest of its state. This compares each piece with its own state, so candidates, the office on the ballot and statewide mood cancel out.

Rhode Island is dropped from model B because the Providence metro's Rhode Island piece is the whole state, leaving no rest of state to compare with. As run so far, model A also used the 64-piece table. It will be rerun on all 65.

## Results

| Model | N (hosts) | Host effect, points | 95% CI | SE used | Grade |
|---|---|---|---|---|---|
| A. Overall | 64 (18) | +4.0 | −0.4 to +8.4 | clustered by state | suggestive |
| B. Relative to state | 64 (18) | −1.6 | −5.2 to +1.9 | HC1 | not supported |

Positive numbers mean a shift toward Democrats. The two standard-error types gave nearly the same intervals in both models (A with HC1: −0.3 to +8.3; B clustered: −5.1 to +1.9).

**Model A.** At the same past margins and demographics, host pieces voted 4.0 points more Democratic in 2026 than non-host pieces. The interval includes zero and extends to effects of about 8 points.

**Model B.** Compared with the rest of their own states, host pieces moved 1.6 points toward Republicans from 2024 to 2026. The interval includes zero, and its upper end (+1.9) is below model A's point estimate.

## Interpretation

The two models disagree. Model B compares each piece with the rest of its own state, and there the gap disappears: host metros did not shift relative to their states, and a local effect larger than about 2 points is unlikely.

That leaves two explanations for model A's +4, which these models cannot separate:

1. **Hosting moved the whole state**, for example through statewide media coverage. Model B subtracts the state, so it cannot detect this.
2. **Host states shifted for unrelated reasons**, such as their candidates or races in 2026.

The second needs no new mechanism. The first needs one that reaches voters far from any stadium. Tests that separate the two are in progress (see `steps.md`).

Current reading: **no evidence of a local host effect; a statewide shift in host states, of unknown cause.**

Two features of model B could also bias it toward zero, and these are being tested:

1. **Other hosts sit in the comparison group.** The rest of California, compared with Los Angeles, includes the San Francisco and San Jose host pieces, and the rest of Texas, compared with Dallas, includes Houston. Any real host effect would then appear on both sides of the subtraction.
2. **Statewide spillover is differenced out.** If hosting moved votes across the whole state, through media coverage for example, model B removes that by design. That would be a different mechanism from local contact.

## Limits

- **12 host metros.** Results can depend on one or two metros. The leave-one-out checks have not been run yet.
- **Place-level data.** The results describe places, not voters, and say nothing about how any individual voted.
- **Counts as of 2026-11-26.** A few states were still counting. In the least-counted county, Oregon was at 82% of the expected vote, Maine 84%, Illinois 86% and New York 91%.
- **Different offices across states and years.** Some states' 2022 or 2026 race is governor or House instead of Senate. Model B absorbs this. Model A does not.
- **Hosting was not random.** Host cities were chosen for their stadiums and size, and the controls may not capture every way they differ from other large metros.

## Still to run

The placebo test (2024 on 2022, before any games), model A with a host-state indicator (to separate a statewide effect from a local one), model B with the 2024 relative margin as a control, model B with all host pieces removed from the rest of state, the dose model (number of matches), the state-level model, and the robustness checks listed in [`steps.md`](steps.md).
