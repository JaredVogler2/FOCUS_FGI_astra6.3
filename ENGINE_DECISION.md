# Choosing the search method on development data

All costs use the same synthetic fleet at the same cutoff. Each screen starts from [the verified four-method study](evidence/second-study/README.md) before its crew preference pass. It cannot establish a delivery time or promote a method. See the [end-to-end decision](FLEET_DECISION.md) for those checks.

## Integer engine

Eight fixed bottleneck windows ran twice per setting. Within each pair the engines received the identical integer matrix with the same bounds and objective. They ran in opposite orders on the two repetitions. Each received one worker and a 20-second solver allowance. A secondary cap of 5,000 applies to MIP nodes or conflicts. These units differ. Elapsed time includes setup and verification. An unproved result keeps the prior plan.

|Run|Engine|Restricted optima|Limits|Radius one proved|Radius two proved|Median elapsed s|Maximum elapsed s|
|---|---|---:|---:|---:|---:|---:|---:|
|[Default](evidence/fleet-solver-windows.jsonl)|highs|15 / 16|1|12 / 12|3 / 4|4.827|36.291|
|[Default](evidence/fleet-solver-windows.jsonl)|cp-sat|1 / 16|15|1 / 12|0 / 4|23.441|26.582|
|[Full CP linearization](evidence/fleet-solver-windows-lp.jsonl)|highs|16 / 16|0|12 / 12|4 / 4|5.667|18.425|
|[Full CP linearization](evidence/fleet-solver-windows-lp.jsonl)|cp-sat-lp|8 / 16|8|8 / 12|0 / 4|22.307|28.458|

HiGHS through SciPy 1.17.0 completed every radius-one window and had the lower median in both comparisons. Increasing linearization in OR-Tools 9.15.6755 improved CP-SAT completion rates. Whenever two runs proved a restricted optimum, they agreed on fleet price and count of changes in time. This conclusion applies to these models on this host.

## Window design

Positive values below are decreases from the capacity schedule. Busy covers the identical priced subset and has an unknown total. Sizes are in grid positions, distinct release times per group and maximum displacement in positions. The last column includes setup. The larger radius reached a limit twice. Wider windows and the extra equations did not improve the three primary cutoffs. The full-interval filter kept the same cost with shorter worst-window time than the initial three-pass model.

|Setting|Width / group / radius|Passes|Initial decrease|Busy subtotal decrease|Removal decrease|Longest window s|
|---|---:|---:|---:|---:|---:|---:|
|[Three passes](evidence/fleet-closeout-base3.jsonl)|30 / 2 / 1|3|21,840|16,575|24,900|6.83|
|[Propagate full intervals](evidence/fleet-closeout-tight3.jsonl)|30 / 2 / 1|3|21,840|16,575|24,900|2.29|
|[Add balance equations](evidence/fleet-closeout-balanced3.jsonl)|30 / 2 / 1|3|21,840|16,575|24,900|7.63|
|[Prune complete domains](evidence/fleet-closeout-domain3.jsonl)|30 / 2 / 1|3|21,840|16,575|24,900|2.36|
|[Longer windows](evidence/fleet-closeout-long3.jsonl)|36 / 2 / 1|3|21,840|16,575|24,900|7.61|
|[Advance selected chains](evidence/fleet-closeout-advance.jsonl)|30 / 2 / 1|3|21,840|16,575|24,900|2.71|
|[One release, larger moves](evidence/fleet-closeout-r2-16.jsonl)|16 / 1 / 2|2|5,820|4,710|4,815|2.80|
|[Two releases, larger moves](evidence/fleet-closeout-r2-24.jsonl)|24 / 2 / 2|2|Limit|19,155|23,010|23.16|
|[Larger moves with domain cuts](evidence/fleet-closeout-domain-r2.jsonl)|24 / 2 / 2|2|Limit|19,155|23,010|22.84|

## Second starting order

Each start went through three passes. Start change compares the unbuffered roster to the original capacity winner. The last two columns compare each refined alternative against the refined capacity winner. Negative changes are lower costs. The unbuffered start won once on a complete forecast and once on a matched subtotal. It qualified for a separate timed challenge. The other roster lost on every cutoff. [All 20 proposals](evidence/fleet-closeout-restart.jsonl) include their prices and coverage.

|Cutoff|Scope|First refined cost|Unbuffered start change|Unbuffered final change|Other roster final change|
|---|---|---:|---:|---:|---:|
|initial|Full (28)|5,599,268|+8,462|+1,877|+9,555|
|quiet|Full (28)|5,735,263|+9,754|-3,726|+2,955|
|busy|Partial (28)|5,835,834|+4,723|-6,312|+2,955|
|late|Partial (24)|4,396,367|+3,576|+681|+7,665|
|removal|Full (30)|7,225,924|+15,703|+5,113|+6,924|
|fallback|Full (30)|7,379,779|+4,896|+1,551|+20,640|
|recovery|Full (29)|7,474,714|Same|Same|+17,316|

Reconcile all tables with `PYTHONPATH=. python experiments/review.py | cmp - ENGINE_DECISION.md`. [Experiment commands and restrictions](CLOSEOUT.md#reproduce-the-development-checks).
