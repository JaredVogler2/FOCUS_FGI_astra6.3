# Fleet scheduling and verification

This page documents the **arrivals-only control**. See [Planning through completion](FORWARD.md) for the current ECD-based forecast and the independent comparison on that information.

The economic experiment is synthetic. Its unit of cost has no currency conversion. It makes no inference about a production tariff, crew assessment, branch protection, outage frequency or network latency.

## Reproduce the experiment

Use Python 3.12, system IANA time zones, NumPy, SciPy, Playwright and a local Chromium. The restricted integer models run with HiGHS in SciPy. The optional engine experiment also uses OR-Tools 9.15.6755. No commercial solver, external agent or factory service is needed. To run the experiment, start in a clean checkout and use new output directories. The benchmark rejects a path that already exists.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-fleet.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
# If Chromium is already available, set CHROMIUM to its local executable.
# Otherwise install the browser through Playwright and locate it as follows.
python -m playwright install chromium
export CHROMIUM="$(python -c 'from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    print(pw.chromium.executable_path)')"
```

The **measurement** used the local `/usr/bin/chromium`. Using a different build will change the recorded environment. The comparison requires one common environment for all arms. The local API and archived schedules are usable without installing the optional CP solver.

```sh
python -m unittest -q
python fleet_oracle.py | cmp - evidence/oracle.json
python fleet_examples.py | cmp - FLEET_EXAMPLES.md
PYTHONPATH=. python experiments/review.py | cmp - ENGINE_DECISION.md
python fleet_probe.py | cmp - evidence/fleet-small-dev.json
PYTHONPATH=. python experiments/coupled.py | cmp - evidence/fleet-coupled-dev.json
PYTHONPATH=. python experiments/turns.py | cmp - evidence/fleet-turns-dev.json
python fleet_probe.py --held-out | cmp - evidence/fleet-small-heldout.json
PYTHONPATH=. python experiments/coupled.py --held-out | cmp - evidence/fleet-coupled-held.json
python fleet_probe.py --challenge | cmp - evidence/fleet-small-challenge.json
PYTHONPATH=. python experiments/coupled.py --challenge | cmp - evidence/fleet-coupled-challenge.json
python fleet_probe.py --validation | cmp - evidence/fleet-small-validation.json
PYTHONPATH=. python experiments/coupled.py --validation | cmp - evidence/fleet-coupled-validation.json
PYTHONPATH=. python experiments/turns.py --validation | cmp - evidence/fleet-turns-validation.json
```

For a single synthetic board and forecast, use the measured policy with `python fleet_plan.py --arrivals-only --scene removal --out results/one-shift`. For a smaller development exercise run `python fleet_benchmark.py --suite development --jobs 9000 --out results/short` followed by `python audit_fleet.py results/short/report.json --files --witnesses`.

For the full serial study, allow several hours and a few GB of disk. The recorded Linux x86-64 environment had a four-CPU quota and 16 GiB memory. It used CPython 3.12.14, local Chromium 156 and Playwright 1.62.0. Wall time depends on host load. The last command repeats the independent physical checks without re-running a timed solver.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -u fleet_study.py --measure results/window-study
python -u fleet_study.py --verify results/window-study
```

The [registration](PROGRESS.md#six-method-registration-after-d6ef657aa82ff837347e67c38671f4d44a00f1d8) and the [measurement revision](https://github.com/JaredVogler2/FOCUS_FGI_astra6.3/tree/379db7b9a2a15094b7723d1b1e09b052be0324e1) freeze six methods at seven consecutive Eastern cutoffs in each of seven streams. Run the commands on a clean checkout of the final branch to use the new tables and UI. The measured component hash must match the registration. No study opens a reserved workload before the development conditions are fixed.

|Role|Stream and seed|Purpose|
|---|---|---|
|Development|`development` 107|Economics, window selection, alternative starts and fault injection|
|Replications|`heldout` 2713 and `stress` 8617|First evaluated in the [three-method study](evidence/first-study/README.md)|
|Replications|`challenge_a` 31847 and `challenge_b` 90713|First evaluated in the [four-method study](evidence/second-study/README.md)|
|Unseen|`challenge_c` 143837|New prices, work mix and separately staffed same-start and overlap observations|
|Unseen|`challenge_d` 235831|New draws with joint observations, mixed roles and a restricted station calendar|

After the 294 method paths, the provisionally selected method repeats all seven cutoffs of the first replication in full, incremental and incremental with verified reuse modes. Across all 315 paths, 225 are ordinary, including 44 forced refresh recoveries. Initial snapshots and exceptional recoveries are separate. After timing, the program reconstructs every input, board, assignment, forecast, intermediate search movement and reported training alternative. Only then does it write a final decision. Recreate the decision and tables from the new reports with Bash.

```sh
python fleet_decision.py results/window-study/{development,heldout,stress,challenge_a,challenge_b,challenge_c,challenge_d}/report.json --markdown
python fleet_evaluation.py --runs results/window-study/{development,heldout,stress,challenge_a,challenge_b,challenge_c,challenge_d,refresh} --markdown
```

For the original evidence, run these checks from the repository root. The artifact audit works on a temporary reconstruction of the synthetic source. It verifies the measured files without solving again. No browser or network service is needed to read the archive.

```sh
python fleet_decision.py evidence/fleet-{development,heldout,stress,challenge_a,challenge_b,challenge_c,challenge_d}.json | cmp - evidence/fleet-decision.json
python fleet_evaluation.py | cmp - evidence/fleet-evaluation.json
python fleet_brief.py
python fleet_evaluation.py --markdown | cmp - FLEET_DECISION.md
python fleet_release.py --verify
```

The seven archives in `evidence/fleet-artifacts` retain the actual frozen documents, crew preferences, lead views, forecasts and cycle receipts for all six methods on replication A. All 210 files can be verified from the repository. Source snapshots are rebuilt using the sealed seed and verified against the manifest. Regenerating a timing receipt will naturally change its wall-clock measurements. To package your own audited held-out directory, create an empty evidence folder, copy that run's `report.json` there as `fleet-heldout.json` and use `python fleet_release.py --evidence <folder> --pack <run>`. Packaging checks each member against the matching receipt and refuses to replace an existing archive folder. The built-in workspace serves only the preselected research method.

Brace expansion in the decision and evaluation commands is Bash syntax. `--jobs 9000` and `--jobs 18000` select smaller integration exercises. The selection script requires 50,000 jobs. Each method gets the same seven snapshots, protected assignments and clock. Rotate the first method by one position each shift to reduce order effects. Inputs are exogenous replay facts. Later completions are fixed across methods and are not predictions of what people would have done under each alternate assignment.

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
4. **Capacity search.** Retain the whole bounded-search sequence, including the exchange. Compress the priced aircraft into blocks of required seats on the most heavily loaded trade. Estimate step prices with 120 deterministic integer updates using smoothed occupancy. A displacement-limited dynamic program gives the first order. Then A* merges subsets with identical cumulative load, retaining the least expensive prefix. A prefix-price bound on the remaining blocks, restricted to reachable start counts, can eliminate only those that cannot improve the compressed objective. The search allows 30,000 subset expansions. It tries actual calendar positions and an alternative with releases estimated two slots later. Only the former can give a lower bound. Both proposals get a full forward decode under each of two crew orderings. A relaxation status never certifies the original problem.
5. **Closeout search.** Start from the capacity winner. Schedule operations around the forecast releases in each window with integer placement counts, actual aircraft charges and exact crew matching. Run three passes, regrouping neighboring releases. Reprice the complete physical solution between passes. Reconstruct every changed start or person and keep the previous incumbent if a batch fails. On small calendars the model can use every slot. See [the restrictions and verification](CLOSEOUT.md).
6. **Second start.** Keep the closeout winner and its evidence. If an unbuffered capacity order with the ordinary roster produced another comparable verified plan, try the same passes on that schedule. Keep even the discarded proposal reconstructible. A higher starting cost can still lead to a better final fleet schedule. Measure the time for both paths. [Engine and restart experiments](ENGINE_DECISION.md) explain the design and failures.

Two components are shared by multiple methods.

- **Exact restricted exchange.** Match compatible aircraft to whole reservation patterns using an integer minimum-cost assignment. Check the primal cost and dual certificate. Exclude protected aircraft, external or cross-aircraft anchors, differing calendars, nonidentical resource and dependency signatures and unknown outcomes. A relabeling preserves same-aircraft versus different-aircraft transfers. Reverify the proposed fleet. The assignment proof applies only inside that restricted class.
- **Small oracle.** Enumerate starts and named crews subject to hard locks and occupied seats. Check every surviving leaf with `verify.py`. Every non-forced job must be present. Exhaustion on fully priced cases can prove an optimum. A forced unknown, node limit, time limit or restricted domain gets a distinct status. A timeout preserves the checked incumbent and gives no optimality certificate. The extra small-case comparison disables final enumeration so the search cannot borrow the answer from the oracle.

The measured policy omits wider beam proposals, repeated nearby swaps, fully backward packing and overlap variants that did not improve the fixed reference screens. See [first screen](evidence/fleet-first-screen.jsonl), [resource ranking](evidence/fleet-reverse-screen.jsonl) and [beam study](evidence/fleet-beam-screen.jsonl). These are development probes without publication timing. Match them at their recorded revisions in [PROGRESS](PROGRESS.md). Two post-hoc development checks also failed to improve the measured policy. [One-slot group advances](evidence/fleet-last-slot.jsonl) needed a compatible earlier position for every job controlling the last release and every tight predecessor. The conservative matcher found none. [Another 15 order changes](evidence/fleet-order-probe.jsonl) used actual incumbent finishes to propose changes and reran the full scarce-resource decoder. All 15 were verified but more expensive on the corresponding priced set. Neither probe is part of the timed search.

A preliminary [capacity-based ordering study](evidence/fleet-packing-order.jsonl) used the actual cumulative work-seat calendar. Its dynamic program searches all permutations that move each aircraft at most five places from the incumbent order. The experiment uses the immediate estimated release or a two-slot lag, then tries alternative targets for scarce-resource ranking. At each of the initial, busy and removal development cuts, eight complete forward schedules passed verification but cost more than the incumbent on the common priced set. The increases ranged from 12,870 to 34,733 units. No new order from this study entered the policy. Run `PYTHONPATH=. python experiments/packing_order.py initial busy removal` at the original revision in PROGRESS. Diagnostic times exclude publication. A later [global order screen](evidence/fleet-priced-order.jsonl) allowed longer displacements. Its improvement led to [a test of timing offsets](evidence/fleet-buffered.jsonl). The two-slot estimate helped, while the four-slot estimate and artificial changes to scarce capacity did not. Those savings were measured from complete forward assignments. Both screens predate the four-method study.

## Small-case results

The [oracle comparison](FLEET_EXAMPLES.md) contains every draw family, paired changes, known optima, match counts and gap statistics. Reconstruct the fixed 3,600 to 2,925 case by exhausting the 720 possible orders. The reversal swaps only the two sensitive penalty tiers. A separate blocked example reports 2,385 on the common priced aircraft with no total.

The three new validation families contain 68 fully priced draws and 16 with unknown totals. The tiered family isolates order and tariff changes. The coupled family includes a protected final turn, a cross-aircraft predecessor, a station tool, an outside booking and a certified inspection. The shared-turn family requires six aircraft and two inspections and exceeds both built-in enumeration shortcuts. On its 30 fully priced validation draws, the baseline, delay, bounded and capacity methods reached 2, 6, 9 and 11 proved optima respectively. Both closeout methods reached all 30 and matched the same-priced minima on the ten incomplete draws. A [limited one-pass screen](evidence/fleet-turns-local.json) missed all twelve development minima. Neither the exact small-workload comparisons nor a restricted integer optimum establish an optimal large-fleet plan.

## Large-instance lower bound

For a fixed priced set, compute a relaxed earliest finish from mandatory edges, hard starts, slot boundaries and milestone lag. Count the slots consumed by each trade and tool per aircraft. At any physical minute the set already finished must fit within the cumulative capacity of **each** such resource. Capacity includes the shift activation ceiling and removes external bookings. A slot contributes at its earliest possible end for the given resource. Omitted contention can only increase the available relaxation.

Partition elapsed time at releases of this optimistic capacity, tariff boundaries and relaxed earliest finishes. For each resource solve a knapsack maximizing the current charge rate that could already have stopped. For large rates use the rational fractional upper bound on retired rate. Take the smallest upper bound across resources and subtract it from the total active rate. Integrate that unavoidable rate plus cost accrued at cutoff. Letting each interval choose a different finished set relaxes the actual problem, so the result is a lower bound. This is independently checked against small enumerated optima. For a positive bound `L` and feasible cost `C`, `(C − L) / L` is an upper limit on relative suboptimality. A partial bound describes only its enumerated priced names.

## Independent offline gap check

[The certificate table](FLEET_QUALITY.md) tightens the bound after the timed experiment. The selection and the original bound remain unchanged. This separate analysis uses no held-out information to schedule a job. Each certificate binds the priced names, input revision, working calendar, demand, optimistic prices and forecast revision. Rebuild the inputs and check all positions with the standard library.

```sh
python -m unittest -q test_fleet_certificate test_fleet_order_check test_fleet_suffix test_fleet_limits
python fleet_quality.py | cmp - FLEET_QUALITY.md
```

**Reading the limits.** For a fully priced cutoff the frozen baseline costs `B`, the selected plan costs `C` and the strongest checked lower bound is `L`. The unknown optimum lies in `[L, C]`. A better plan can save at most `C − L`, even if every bottleneck can be improved at once. The verified reduction `B − C` divided by the largest possible reduction `B − L` gives a conservative share of possible improvement already captured. A zero denominator leaves this percentage blank. The dashboard rounds the relative gap up and the captured share down to hundredths of a percentage point. For example, a reduction from 150 to 110 with `L = 100` captures at least 80% of what could be saved, with at most 10 further units available. None of that remainder is guaranteed.

The study API checks the identity of every forecast, price mask, input and complete certificate set against the published offline table before serving these figures. The expensive integer proof runs separately using the command above. The maximum remaining units, worst relative gap and minimum share refer to separate extrema across the selected fully priced cutoffs, which may occur on different shifts. The capture denominator always uses the frozen baseline, even when an operator selects a different comparison method. A partly priced cutoff shows limits on those aircraft alone. It cannot contribute a fleet improvement percentage or enter the aggregate gap.

To propose new certificates, install the optional SciPy package in a separate environment (tested with 1.17.0). Reproduction of the saved witnesses needs only the command above. Different optimal price vectors can prove the same bound.

```sh
mkdir -p results/price-proposals
for suite in development heldout stress challenge_a challenge_b challenge_c challenge_d
do
  python fleet_quality.py --build "$suite" > "results/price-proposals/fleet-prices-$suite.json"
done
```

**Why the bound is valid.** Order the covered aircraft by physical release, prior to any handoff lag. If aircraft a requires d[a] seats from the shared work trade, the cumulative count through its position e cannot exceed the seats that could possibly have finished by its release. Include all mandatory roles, even on conditional work. A multi-person job consumes one seat per person. Give each slot the optimistic active roster ceiling, charge outside duties and count all remaining seats at the earliest possible end for that trade. A full-slot outside booking leaves no transfer allowance to a different aircraft. A person so booked on an aircraft outside the entire eligible set cannot return to eligible work in that shift. Ignoring other qualifications, usage and contention can make capacity larger.

Now imagine tiling the integers 1 through W, the total seat count, with one consecutive block of length d[a] for each aircraft in that order. Work can overlap in the actual schedule. Only the sum of the required seats matters for this argument. For each end position e compute g[a,e] from the first time the cumulative capacity reaches e, the relaxed earliest release, the actual configured handoff lag, clock and tariff. Both time bounds are necessary, so take the later of the two. The marginal rates are nonnegative, making this an optimistic cost. Include the independent earliest cost of any aircraft that needs zero seats from this trade as a constant.

For any prefix values H with H[0] = 0, and any positive integer scale Q, calculate

```text
b[a] = minimum over e from d[a] through W of
       Q × g[a,e] − H[e] + H[e − d[a]]

lower = constant + ceil((H[W] + sum of b[a]) / Q)
```

Each legal block satisfies that inequality by definition. On adjoining blocks the intermediate H terms cancel exactly. The objective is integral. Rounding up the sum gives a lower bound, even for decreasing rate tiers and nonconvex penalties. The optional linear program maximizes this expression for a prefix interpolated between capacity breakpoints. It supplies integer steps after scaling. The independent checker trusts neither floating-point feasibility nor an LP status. It reconstructs H and recomputes every minimum over **all integer positions**, including those inside a time bucket. Any supplied step vector gives a valid bound after this recomputation. The reported gap takes the tighter lower bound for that priced set. It cannot price missing aircraft or prove a global optimum unless the full feasible total meets the bound.

### How the last slots constrain completion

The proof checker in `fleet_order_check.py` starts at the **end** of an order. For each possible last aircraft at the remaining position it charges that entire block and bounds the prefix using the integer prices. Cheaper suffixes with the same remaining set dominate more expensive ones. A feasible relaxed order at the declared value and an exhaustive exclusion of every cheaper permutation prove the relaxed optimum. The checker fails if its state allowance is exhausted. It independently checks the zero-offset order and a second relaxation.

The second relaxation in `fleet_suffix.py` accounts for partially empty positions as a plane finishes. It operates on the same set of priced names and is a separate, offline calculation.

1. Partition each aircraft's operations into disjoint paths using only finish-to-start edges with nonnegative lag and strict after-completion edges. Each step then needs a distinct later slot. Drop other edges for this calculation. In the last `w` slots an operation `h` steps before its path endpoint requires that endpoint to use the last `w − h` slots. Subtract one more if the endpoint takes longer than the candidate release minute in the final slot. For each endpoint role, duration and distance, bound how many can fit at the maximum activation limit. Sum the largest corresponding work-seat counts. Overlapping capacity claims across groups only relax this upper limit, called `K(w)`. Check all windows of one to ten slots, including short calendars.
2. Consider a release at slot `t` and an actual job-duration offset. Let `C(t)` be cumulative work capacity. An earlier aircraft may share the final slots, so do **not** simply assume the previous release occurred before them. For an aircraft with demand `d` ending at cumulative position `e`, a candidate release must satisfy `d ≤ C(t − w) + K(w)` even if the aircraft monopolized all earlier capacity. The entire prefix must also fit by the candidate release. If instead `e > C(t − w) + K(w)`, at least one seat from an earlier aircraft must be in those final slots. The immediately preceding release in time must therefore be at least the first possible work completion in that window.
3. For each aircraft let `H(e)` be its lowest release charge when the stronger condition with `e` holds throughout. This accounting allowance increases or stays constant with position. When no such release exists use its last possible charge. For each possible earlier release that violates the stronger condition, add only the **positive excess** of the predecessor's forced charge above its own allowance at `e − d`. Use the minimum excess over all possible predecessors. Take the cheaper of those options and the allowance. With no predecessor, use the allowance. For an interval of endpoints, testing the smaller position for requirements and the larger for the previous allowance is optimistic.
4. For any physical order, write actual charges as `p[i]` and the corresponding allowances as `H[i]`. The new charge for position i is at most `min(p[i], H[i]) + max(0, p[i−1] − H[i−1])`, with a zero second term at the start. Summing never counts excess twice. This proves a lower bound on the **whole order**, even with interleaving, simultaneous releases, unequal handoff lags or decreasing marginal rates. It is not a per-aircraft forecast. Aircraft with no demand on this trade contribute their separate earliest charge.

Reconstructing the witnesses verifies the two compressed objectives with a backward search, without trusting the online search, a stored status, the optional LP solver or a floating-point gap. The tests include a two-aircraft case that would overstate cost under a separation assumption, a chain of four required quality releases, exact enumeration and interleaved legal schedules with mixed durations and multiple simultaneous seats.

## Assignment evidence and verified opportunities

Apply `fleet_crew.prefer` after the economic plan. The measured policy uses a synthetic 150-minute threshold and only the configured work and specialist roles. A populated BEMSID, exact team and on-shift roster, valid task credentials for the entire job, calendars, travel, duty budget and activation apply first. A required mentor or experienced lead occupies a distinct authorized seat, held fixed during preference matching. Authorization is a normalized source fact. An assessment cannot create a qualification. Mixed pools, inferred mentoring or a lead requirement expressed only in source prose are unsupported.

A training opportunity needs an actual later slot, qualified crew and tooling while holding all other bookings fixed, including downstream work on other aircraft. The latest feasible delay cannot pass the existing aircraft release. Every reported development opportunity is materialized and the entire rescheduled witness independently verified before publication. The witness is a counterfactual and never changes the accepted time. Missing downstream placement, missing price or unknown finish withholds training. The example favors higher approved skill below 150 minutes, lower approved skill at or above 150 minutes. Exactly 150 qualifies. No production threshold is implied.

Each assessment has an employee, task or approved family, role, level, effective and recorded times, expiration and approval status. Future records, revocations and incomplete evidence do not provide a rank. Historical touches remain available for exposure reporting. They cannot assert proficiency in this policy. Each current slot uses an exact assignment within a role with the other reservations fixed, favoring critical seats first and avoiding gratuitous churn. The whole result is checked again. A changed development classification triggers a conservative retry. The process never moves a protected position, future crew, task time or cost.

A target is the highest or lowest approved level among qualified roster peers with at least two distinct assessed levels. A target can be unreachable because that same person is needed elsewhere. Reports provide the number of opportunities, before/after target hits, changes, unmet reasons and separately skipped seats. This is a scheduling diagnostic. It measures neither individual performance nor observed proficiency.

## Readiness and acceptance

A fresh source capture is prepared before the experiment. The pre-shift timer starts at the earlier of the simulated site cutoff signal and the first input read. Every measured path pays for its own pull, normalized census, solver, verified incumbent, crew pass, witness checks, publication and complete Chromium readback. The ordinary search cutoff reserves 120 seconds for verification and 45 for publication. Both desktop and phone must display every correct row without clipping. The last row and crew must be reachable. Only then can the frozen files be promoted. Forecast readiness includes separate serialization, readback and re-verification. Lower-bound diagnostics, churn summaries and the later independent audit are outside the readiness clock.

The initial build and the separate recovery pull start cold. A deliberate ordinary cache failure is charged to its original cycle, including failed access, full fallback and another fresh reconstruction. Hardware, deployed transport, data acquisition upstream of the synthetic pull, real service queues and physical-device latency remain unmeasured. The benchmark cannot establish production readiness.

The measurement assumes a ready browser engine and an empty local delivery service. Each board gets a new browser context on each device. The single-shift command includes decision verification before its first source read. The timing table shows durations and cumulative times for the same slowest ordinary shift, including the final forecast check from the original start. A locked source manifest, complete frozen list, successful readback of **every** cell on both layouts, and immutable plan identity are required. Re-running the independent artifact audit later cannot recreate a historical wall clock.

The acceptance decision uses only matched 50,000-job fixtures. The algorithm and budgets must be identical across development and held-out suites. A challenger needs a fully priced improvement on development and at least one fully priced improvement across the two new challenges and zero regressions in the matched full and partial comparisons. No coverage loss, hard-rule failure, timeout or missed ordinary display is eligible for promotion. Ties keep the earlier method. Repeated snapshots overlap. Their economic differences are plan comparisons and cannot be added as realized penalty savings.

Churn compares the previous forecast for the same next window with the new frozen list. A changed entry keeps the same SOI but has different timing or crew. Additions and removals are distinct. All protected entries must remain identical. The previous shift's performance separately compares the **original frozen** SOIs to confirmed work at the adjacent cutoff. A different plan creates no completion credit.
