# Fleet scheduling and verification

The economic experiment is synthetic. Its unit of cost has no currency conversion. It makes no inference about a production tariff, crew assessment, branch protection, outage frequency or network latency.

## Reproduce the experiment

Use Python 3.12, IANA time zones, Playwright and a local Chromium. The scheduler, oracle and artifact checks use the standard library. Chromium is needed to pass the display test. Set `CHROMIUM` if the executable differs from `/usr/bin/chromium`. No solver service or commercial license is required. Use new output directories. The benchmark refuses to replace an existing run.

```sh
python -m unittest -q
python fleet_oracle.py | cmp - evidence/oracle.json
python fleet_probe.py | cmp - evidence/fleet-small-dev.json
python fleet_benchmark.py --suite development --out results/fleet-dev
python audit_fleet.py results/fleet-dev/report.json --files --witnesses
python fleet_probe.py --held-out
python fleet_benchmark.py --suite heldout --offset 1 --out results/fleet-held
python audit_fleet.py results/fleet-held/report.json --files --witnesses
python fleet_benchmark.py --suite stress --offset 2 --out results/fleet-stress
python audit_fleet.py results/fleet-stress/report.json --files --witnesses
python fleet_decision.py results/fleet-{dev,held,stress}/report.json --markdown
python fleet_benchmark.py --suite heldout --matrix refresh --out results/fleet-refresh
python audit_fleet.py results/fleet-refresh/report.json --files --witnesses
```

Brace expansion in the decision command is Bash syntax. `--jobs 9000` and `--jobs 18000` select smaller integration exercises. The selection script requires 50,000 jobs. Each method gets the same seven snapshots, protected assignments and clock. Rotate the first method by one position each shift to reduce order effects. Inputs are exogenous replay facts. Later completions are fixed across methods and are not predictions of what people would have done under each alternate assignment.

Each output directory contains the synthetic inputs, settings, and a folder per cutoff and method. A completed folder has a frozen `dispatch.json`, interactive `lead.html`, separate `forecast.json`, `crew.json` audit detail and `cycle.json` receipt. The board supports site times, UTC, crew and BEMSID search, protected work and inspection filters, job details, a shift guide and CSV. Only real SOIs earn completion credit. The board contains the scheduled appointments as separate unscored duties. Estimated CI tags stay in the forecast.

## What the scheduler minimizes

At a cutoff, first determine the eligible aircraft from the **physical site date**, the latest scheduled 744 and open SOIs. Keep completed predecessors and external bookings. A missing scheduled day creates an exception. Actual unload and a next-day shift credit cannot admit an aircraft. The case uses the complete visible history, including corrections and removals. `first_scheduled_date` retains the earliest known nonempty scheduled date in effective history.

The synthetic objective is

```text
late[a] = max(0, finish[a] − anchor[a])
penalty[a] = integral of the configured marginal rate over [0, late[a])
fleet cost = sum of penalty[a] over the entire eligible set
```

`Rule.curve` is an ordered sequence of integer lateness thresholds and nonnegative marginal rates per elapsed minute. Thresholds can increase or decrease the rate. A release is the latest finish of every remaining required activity on that aircraft, including any required inspection sequence. The alternative handoff milestone adds an explicit nonnegative lag. This contract allows deadline tiers and free periods. Discontinuous fixed fees, uncertain probabilities, other stop events, contract caps with special rounding, pause rules and any negotiated relief need an approved model before use.

`PenaltyClock` chooses the original scheduled date by default. Select `current_744` only to model explicit rebasing, `fixed` for an independently supplied contractual date, or `unconfirmed` to withhold cost. A day offset and local minute set the time. Nonexistent or repeated wall minutes and missing fixed anchors withhold pricing. The legacy reference workloads explicitly retain their previous current-date behavior. If only a revision is available and there is no reliable original history, supply a fixed approved anchor or mark the clock unconfirmed.

For example, a synthetic rule can be written as follows.

```python
from model import Rule, PenaltyClock

rule = Rule(
    curve=((0, 2), (150, 11), (1440, 4)),
    milestone="handoff",
    lag=45,
    clock=PenaltyClock(basis="original_744", day_offset=1, minute_of_day=0),
)
```

A missing finish, rule or clock makes the fleet total unknown. Each plan carries the priced names and the known finishes separately. `fleet_cost.compare` reports membership changes and suppresses the cost difference when either set changes. Identical partial sets allow only a **common priced subtotal** comparison. No claim follows about what happened economically to the unknown aircraft. The incumbent guard also rejects a newly unplaced operation on any aircraft.

## Why ordering matters

The six-aircraft regression reconstructs the specified totals using generic jobs because no source instance for those totals was provided. One certified worker and a shared fixture give six 75-minute turns, including transfer space. Aircraft A's first 150 late minutes cost one unit each, followed by eleven per minute. B costs ten per minute. The frozen policy sees A's high peak and also tries alphabetical ties on remaining count.

|Order|A|B|C|D|E|F|Fleet|
|---|---:|---:|---:|---:|---:|---:|---:|
|A B C D E F|75|1,500|900|300|375|450|3,600|
|B A C D E F|150|750|900|300|375|450|2,925|

Giving B the first turn costs 75 on A and saves 750 on B. The 675-unit saving is 18.75% of the control cost. The control's gap relative to the optimum is 23.08%. Reversing only the relevant tiers in the two-aircraft pair reverses the preferred move. Both optima are 375.

## Algorithms and controls

1. **Frozen baseline.** `fleet_baseline.py` pins the policy from `96ecfd6a26b09792db259154fc0093c2ff654c1f` by source content. It retains the original count, peak-rate density, small permutation, crew, locking and packing logic. All methods receive the same upgraded clock and hard-input contract. An observer retains the first independently verified incumbent during the control solve.
2. **Integrated delay dispatch.** Estimate the workload from scarce capacity and longest downstream chains. Recalculate the cost of an additional representative delay at the expected completion time after each aircraft choice. Propagate urgency to cross-aircraft prerequisites. Group interchangeable ready work, then use the hard ledger at real slot starts. A rejected raw proposal remains in the trial list. The measured delay method includes its verified fallback.
3. **Bounded search.** Start from the same verified control and test the delay proposal. Solve overlapping subset ordering problems on the duration estimate. Work backward from estimated releases to prioritize scarce pools, tools and upstream tasks. Try two eligible crew orderings. The backward schedule and dynamic program are ranking devices. Only the actual forward bookings, complete fleet repricing and independent verification can change the incumbent.
4. **Exact restricted exchange.** Match compatible aircraft to whole reservation patterns using an integer minimum-cost assignment. Check the primal cost and dual certificate. Exclude protected aircraft, external or cross-aircraft anchors, differing calendars, nonidentical resource and dependency signatures and unknown outcomes. A relabeling preserves same-aircraft versus different-aircraft transfers. Reverify the proposed fleet. The assignment proof applies only inside that restricted class.
5. **Small oracle.** Enumerate starts and named crews subject to hard locks and occupied seats. Check every surviving leaf with `verify.py`. Every non-forced job must be present. Exhaustion on fully priced cases can prove an optimum. A forced unknown, node limit, time limit or restricted domain gets a distinct status. A timeout preserves the checked incumbent and gives no optimality certificate. The extra small-case comparison disables final enumeration so the search cannot borrow the answer from the oracle.

The measured policy omits wider beam proposals, repeated nearby swaps, fully backward packing and overlap variants that did not improve the fixed reference screens. See [first screen](evidence/fleet-first-screen.jsonl), [resource ranking](evidence/fleet-reverse-screen.jsonl) and [beam study](evidence/fleet-beam-screen.jsonl). These are development probes without publication timing. Match them at their recorded revisions in [PROGRESS](PROGRESS.md).

## Large-instance lower bound

For a fixed priced set, compute a relaxed earliest finish from mandatory edges, hard starts, slot boundaries and milestone lag. Count the slots consumed by each trade and tool per aircraft. At any physical minute the set already finished must fit within the cumulative capacity of **each** such resource. Capacity includes the shift activation ceiling and removes external bookings. A slot contributes at its earliest possible end for the given resource. Omitted contention can only increase the available relaxation.

Partition elapsed time at releases of this optimistic capacity, tariff boundaries and relaxed earliest finishes. For each resource solve a knapsack maximizing the current charge rate that could already have stopped. For large rates use the rational fractional upper bound on retired rate. Take the smallest upper bound across resources and subtract it from the total active rate. Integrate that unavoidable rate plus cost accrued at cutoff. Letting each interval choose a different finished set relaxes the actual problem, so the result is a lower bound. This is independently checked against small enumerated optima. For a positive bound `L` and feasible cost `C`, `(C − L) / L` is an upper limit on relative suboptimality. A partial bound describes only its enumerated priced names.

## Assignment evidence and verified opportunities

Apply `fleet_crew.prefer` after the economic plan. The measured policy uses a synthetic 150-minute threshold and only the configured work and specialist roles. A populated BEMSID, exact team and on-shift roster, valid task credentials for the entire job, calendars, travel, duty budget and activation apply first. A required mentor or experienced lead occupies a distinct authorized seat, held fixed during preference matching. Authorization is a normalized source fact. An assessment cannot create a qualification. Mixed pools, inferred mentoring or a lead requirement expressed only in source prose are unsupported.

A training opportunity needs an actual later slot, qualified crew and tooling while holding all other bookings fixed, including downstream work on other aircraft. The latest feasible delay cannot pass the existing aircraft release. Every reported development opportunity is materialized and the entire rescheduled witness independently verified before publication. The witness is a counterfactual and never changes the accepted time. Missing downstream placement, missing price or unknown finish withholds training. The example favors higher approved skill below 150 minutes, lower approved skill at or above 150 minutes. Exactly 150 qualifies. No production threshold is implied.

Each assessment has an employee, task or approved family, role, level, effective and recorded times, expiration and approval status. Future records, revocations and incomplete evidence do not provide a rank. Historical touches remain available for exposure reporting. They cannot assert proficiency in this policy. Each current slot uses an exact assignment within a role with the other reservations fixed, favoring critical seats first and avoiding gratuitous churn. The whole result is checked again. A changed development classification triggers a conservative retry. The process never moves a protected position, future crew, task time or cost.

A target is the highest or lowest approved level among qualified roster peers with at least two distinct assessed levels. A target can be unreachable because that same person is needed elsewhere. Reports provide the number of opportunities, before/after target hits, changes, unmet reasons and separately skipped seats. This is a scheduling diagnostic. It measures neither individual performance nor observed proficiency.

## Readiness and acceptance

A fresh source capture is prepared before the experiment. The pre-shift timer starts at the earlier of the simulated site cutoff signal and the first input read. Every measured path pays for its own pull, normalized census, solver, verified incumbent, crew pass, witness checks, publication and complete Chromium readback. The ordinary search cutoff reserves 120 seconds for verification and 45 for publication. Both desktop and phone must display every correct row without clipping. The last row and crew must be reachable. Only then can the frozen files be promoted. Forecast readiness includes separate serialization, readback and re-verification. Lower-bound diagnostics, churn summaries and the later independent audit are outside the readiness clock.

The initial build and the separate recovery pull start cold. A deliberate ordinary cache failure is charged to its original cycle, including failed access, full fallback and another fresh reconstruction. Hardware, deployed transport, data acquisition upstream of the synthetic pull, real service queues and physical-device latency remain unmeasured. The benchmark cannot establish production readiness.

The acceptance decision uses only matched 50,000-job fixtures. The algorithm and budgets must be identical across development and held-out suites. A challenger needs a fully priced improvement in both partitions and zero regressions in the matched full and partial comparisons. No coverage loss, hard-rule failure, timeout or missed ordinary display is eligible for promotion. Ties keep the earlier method. Repeated snapshots overlap. Their economic differences are plan comparisons and cannot be added as realized penalty savings.

Churn compares the previous forecast for the same next window with the new frozen list. A changed entry keeps the same SOI but has different timing or crew. Additions and removals are distinct. All protected entries must remain identical. The previous shift's performance separately compares the **original frozen** SOIs to confirmed work at the adjacent cutoff. A different plan creates no completion credit.
