# Forward scheduling with part ECDs

**closeout · best verified plan found.** Synthetic replay of 19 cutoffs across seven workload families. Every one of the 551 eligible aircraft observations had a forecast finish. All 922,684 open SOI observations have a booking. The same work can recur at successive cutoffs. These counts measure coverage, not throughput.

The selected method reduced mean modeled penalty by 29.15% across 12 fully priced cuts relative to baseline. The table compares methods on the same inputs, including identical hold estimates. Seven late cuts lack one tariff each. Those paired subtotals cannot establish a fleet saving. The broadest full gap to the resource lower bound is 9.95%. [Independent integer certificates](FORWARD_QUALITY.md) tighten these limits offline. Fleet optimality is unproved.

## Why this method

An upgrade requires a strictly cheaper fully priced case in development and in the two reserved workloads, no regressions on full totals or matched subtotals, verified hard rules and coverage, no timeout and a complete ordinary board within 900 seconds. Each method starts with the same incumbent and retains its checked improvements. A tie alone does not qualify.

| Method | Compared to | Upgrade | Mean full cost | Full wins / ties / losses vs prior | Reserved full wins vs prior | Worst full increase | Worst partial increase | Board max s | Forecast max s |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | — | Control | 11,246,187.42 | 0 / 12 / 0 | 0 | 0 | 0 | 102.97 | 112.15 |
| delay | baseline | Yes | 8,789,683.83 | 12 / 0 / 0 | 2 | 0 | 0 | 122.90 | 129.62 |
| search | delay | Yes | 8,309,433.67 | 12 / 0 / 0 | 2 | 0 | 0 | 113.90 | 115.46 |
| capacity | search | Yes | 7,978,501.33 | 12 / 0 / 0 | 2 | 0 | 0 | 161.58 | 165.98 |
| closeout | capacity | Yes | 7,968,243.75 | 12 / 0 / 0 | 2 | 0 | 0 | 211.14 | 219.09 |
| restart | closeout | No | 7,966,251.25 | 6 / 6 / 0 | 0 | 0 | 0 | 327.12 | 338.33 |

Versus baseline the selected plan won 12/12 full comparisons and 7/7 like-for-like partial comparisons. Worst increases were 0 full and 0 partial. Methods run first on development. C and D are the reserved variants from the six-method study. This extension reuses their structures with additional dated inputs, independently of the original economic comparison.

## Original estimate, date used and booked time

Times below are Eastern on the 2031 heldout replay. The rolling cap is three calendar weeks at the same local time as the planning cutoff. A date without time starts at local midnight. The synthetic overdue policy provisionally uses the cutoff and flags the part until an actual arrival. A real arrival removes the date restriction. A forecast assumption cannot release an assignment onto the firm board.

| Cut | SOI | Line | Part | Original ECD | Used for projection | Basis | SOI start | Successors |
|---|---|---|---|---|---|---|---|---:|
| busy | A13-0141 | 0013 | SIM-PART | Jan 02 07:00 | Jan 02 07:00 | ECD | Feb 10 14:15 | 7 |
| busy | A29-0141 | 0029 | SIM-VALVE | 2031-02-12 | Jan 23 06:00 | 3-week cap | Feb 05 22:15 | 8 |
| late | A13-0141 | 0013 | SIM-PART | Jan 02 07:00 | Jan 02 14:00 | Overdue | Feb 06 11:30 | 7 |
| late | A29-0141 | 0029 | SIM-VALVE | 2031-01-10 | Jan 10 00:00 | ECD | Feb 01 19:30 | 8 |
| removal | A13-0141 | 0013 | SIM-PART | Jan 02 07:00 | — | In hand Jan 02 21:15 | Feb 11 06:15 | 7 |
| removal | A29-0141 | 0029 | SIM-VALVE | 2031-01-10 | — | In hand Jan 02 21:30 | Feb 06 14:15 | 8 |

Two additional inputs estimate the release of open review and late stop at Jan 3 06:00 and 14:00. They are synthetic forecasts, independent of parts and actual clearances. Without a dated release those holds stay unresolved. Estimates do not change a 744 penalty anchor, count as work performed or lift any certification, calendar, tool or inspection rule.

## Paired results by cutoff

Firm dispatch excludes all dependent jobs and separate inspection allowances. Conditional counts include the affected SOI and downstream jobs once each. Churn counts changed, added and removed firm assignments versus the same-cut baseline. Partial subtotals are shown only on equal priced aircraft. All monetary figures are synthetic units.

| Workload | Cut | Finished / eligible | Priced | Booked / open | Conditional | Firm | Churn | Baseline full | Selected full | Partial baseline → selected | Board / forecast s |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| development | busy | 30/30 | 30 | 50,000/50,000 | 1,674 | 379 | 720 | 10,289,106 | 6,916,546 | — | 211.14 / 219.09 |
| development | late | 28/28 | 27 | 47,067/47,067 | 2,927 | 379 | 364 | Unknown | Unknown | 8,365,755 → 5,608,701 | 120.34 / 124.18 |
| heldout | initial | 28/28 | 28 | 46,668/46,668 | 0 | 401 | 758 | 9,597,204 | 6,555,800 | — | 92.76 / 95.36 |
| heldout | quiet | 28/28 | 28 | 46,660/46,660 | 0 | 401 | 758 | 9,752,799 | 6,709,700 | — | 102.26 / 106.33 |
| heldout | busy | 30/30 | 30 | 50,000/50,000 | 1,673 | 390 | 733 | 11,364,423 | 7,983,336 | — | 107.09 / 108.90 |
| heldout | late | 28/28 | 27 | 47,067/47,067 | 2,926 | 390 | 734 | Unknown | Unknown | 9,471,292 → 6,547,822 | 100.32 / 103.41 |
| heldout | removal | 30/30 | 30 | 49,979/49,979 | 0 | 411 | 773 | 11,723,133 | 8,347,125 | — | 127.29 / 129.55 |
| heldout | fallback | 30/30 | 30 | 49,964/49,964 | 0 | 389 | 736 | 11,901,243 | 8,541,060 | — | 148.96 / 153.21 |
| heldout | recovery | 29/29 | 29 | 49,944/49,944 | 0 | 411 | 786 | 12,009,920 | 8,632,305 | — | 85.09 / 86.80 |
| stress | busy | 30/30 | 30 | 50,000/50,000 | 1,674 | 387 | 732 | 9,784,537 | 6,418,909 | — | 78.01 / 83.97 |
| stress | late | 28/28 | 27 | 47,067/47,067 | 2,927 | 387 | 730 | Unknown | Unknown | 8,798,942 → 5,468,156 | 59.71 / 62.21 |
| challenge_a | busy | 30/30 | 30 | 50,000/50,000 | 1,674 | 388 | 733 | 11,470,354 | 8,765,791 | — | 121.16 / 125.17 |
| challenge_a | late | 28/28 | 27 | 47,067/47,067 | 2,927 | 387 | 729 | Unknown | Unknown | 9,834,499 → 7,532,236 | 60.22 / 65.10 |
| challenge_b | busy | 30/30 | 30 | 50,000/50,000 | 1,671 | 387 | 733 | 11,802,402 | 8,687,321 | — | 163.33 / 168.94 |
| challenge_b | late | 28/28 | 27 | 47,067/47,067 | 2,924 | 387 | 731 | Unknown | Unknown | 9,872,450 → 7,374,903 | 130.32 / 131.89 |
| challenge_c | busy | 30/30 | 30 | 50,000/50,000 | 1,674 | 388 | 736 | 13,427,612 | 9,228,924 | — | 114.24 / 120.31 |
| challenge_c | late | 28/28 | 27 | 47,067/47,067 | 2,927 | 388 | 462 | Unknown | Unknown | 11,407,413 → 7,890,779 | 164.58 / 168.59 |
| challenge_d | busy | 30/30 | 30 | 50,000/50,000 | 1,674 | 385 | 735 | 11,831,516 | 8,832,108 | — | 106.92 / 109.29 |
| challenge_d | late | 28/28 | 27 | 47,067/47,067 | 2,927 | 385 | 457 | Unknown | Unknown | 9,155,308 → 6,838,026 | 132.78 / 137.32 |

Versus the prior cutoff’s projection, the next firm shift kept 97 assignments unchanged, changed 88, added 4,520 and removed 3,921. Every protected commitment was retained. Performance is scored separately against the prior frozen dispatch and the following completion facts.

Approved experience preferences satisfied 5,745/6,517 critical and 172/265 development seats with 265 verified delayed starts. The synthetic training threshold is 150 minutes. Economic price, appointment times and protected work were checked before and after seat selection. Touch history alone never proves proficiency.

| Outcome | Reason | Seats |
|---|---|---:|
| skipped | missing approved assessment | 344 |
| skipped | no distinct assessed alternative | 18 |
| skipped | outside configured roles | 255 |
| skipped | protected | 152 |
| skipped | required lead or mentor | 42 |
| unmet | competing assignments or activation limit | 859 |
| unmet | preferred crew unavailable, fixed or duty limited | 6 |

Real SOIs per active credited day averaged 1,094.6–1,138.0 by cut, including partial days. Peak 1,214. The 600–1,200 reference band is workload calibration only.

## End-to-end delivery

117/117 ordinary paths met 900 seconds from the earlier of input pull and cutoff, including 8 forced verified rebuilds. Worst ordinary board 327.12 s and separate forecast 338.33 s. Nine initial snapshots and nine exceptional recoveries are timed outside the gate. Each path included complete desktop and phone Chromium readback. These are local synthetic times.

| Paths | Ordinary | Median board s | Max board s | Max forecast s | Fallback scene board s | Initial board s | Recovery board s |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 117 | 90.85 | 327.12 | 338.33 | 159.59 | 149.66 | 148.64 |
| Selected | 17 | 120.34 | 211.14 | 219.09 | 148.96 | 92.76 | 85.09 |
| full | 5 | 140.34 | 236.22 | 241.61 | 140.34 | 149.66 | 132.32 |
| delta | 5 | 102.44 | 141.80 | 149.58 | 141.80 | 104.57 | 93.36 |
| reuse | 5 | 129.97 | 159.59 | 164.87 | 159.59 | 100.66 | 96.25 |

The three refresh modes reproduced identical board, crew, forecast, availability and closure artifacts over the same seven heldout shifts. delta had the lowest ordinary median. Full rebuild is the clean comparison on the fault-injection shift. Both incremental paths pay for invalidation, recovery and independent reconstruction. All six methods use identical source mode per cut.

Measured at `3e32406b4e1898da8e78a06752fca612b6cc459e`. The command `python forward_study.py --measure results/forward-new` runs 135 paths and reopens every file. Use `python forward_decision.py --markdown` to regenerate this table, or `python forward_archive.py --verify` for the heldout physical recheck. See [the assumptions](FORWARD.md) and [the earlier arrivals-only study](FLEET_DECISION.md).
