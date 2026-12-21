# Customer inspections

The planner budgets the likely rework before individual findings exist. Each baseline has its own allowance. A real customer inspection (CI) tag replaces one estimate when the tag is written. Both actual and estimated work compete for qualified people in the same forecast.

**Only an explicit inspection-complete or write-up-complete event releases the unused allowance.** Neither elapsed time nor a count of 30 releases the inspection. The baseline stays open through the repair work and a separate successful revalidation.

## Try the four shifts

Run `python workspace.py`, then try the [inspection replay](http://127.0.0.1:3000/#inspections). The synthetic inspection exercise has its own plan ID, roster bookings and score. It shares the solver, verification, physical shift calendar and evidence rules with the other views. The main 12-aircraft exercise and the large reference runs remain separate work lists. Never add their totals together.

|Open this snapshot|What to look for|
|---|---|
|[First shift at cutoff](http://127.0.0.1:3000/?elapsed=0#inspections)|Nine baseline SOIs have 30 expected findings each. The lead sees an assigned opening inspection and a protected job on the competing aircraft. None of the 270 estimates can be dispatched.|
|[First shift at noon](http://127.0.0.1:3000/?elapsed=360#inspections)|On CHECK-01, 12 issued less five resolved leaves seven actual tags. Eighteen estimates remain. There are 258 estimates across all nine baselines. The lead list stays frozen.|
|[Second shift at cutoff](http://127.0.0.1:3000/?shift=second&elapsed=0#inspections)|Six of the seven actual tags have qualified crew assignments. The seventh awaits a part. The lead list includes a protected job and an opening inspection on CHECK-02. The unreceived part withholds aircraft finish and total fleet cost.|
|[Second shift at 15:30](http://127.0.0.1:3000/?shift=second&elapsed=90#inspections)|Explicit write-up completion releases 18 unused estimates on CHECK-01. Seven actual tags still require resolution. The ECD has passed. Receipt is posted at 15:50 and never changes the published crew list.|
|[CHECK-02 at 17:00](http://127.0.0.1:3000/?shift=second&elapsed=180&ci=CHECK-02&ci_view=tags#inspections)|All 34 actual tags count. The four excess findings create extra real demand. No negative reserve is possible.|
|[Third shift at 22:00](http://127.0.0.1:3000/?shift=night&elapsed=0#inspections)|CHECK-01 can be revalidated. The credited day is March 19 although the physical cutoff is March 18. The previous plan has seven credited completions. A separate unplanned completion receives no plan credit.|
|[Following shift](http://127.0.0.1:3000/?shift=following&elapsed=45#inspections)|Successful revalidation allowed the real CHECK-01 close assignment at the next cutoff. A recorded completion now retires that SOI. Other baseline gates still apply to the aircraft.|
|[Customer lookahead](http://127.0.0.1:3000/customer?view=inspections&shift=night)|This page fetches one restricted response with status, open counts, confirmed milestones and conditional dates at the cutoff. It omits staff, internal SOIs, part history and economics.|

On a phone, open **More → Inspections**. Choose a baseline, move the observation clock and switch between **Lead list**, **Actual tags**, **Forecast** and **Previous shift**. Search a visible tag or part, or ask the guide about the selected SOI. Choose **Next snapshot** to see a new published plan. A control on a synthetic page is never a release to perform work.

## How much capacity is reserved?

For a single baseline, use distinct findings known at the selected time.

- **Unissued estimate** equals the larger of zero and expected count less total issued. After explicit write-up completion, the remaining estimate is zero.
- **Actual outstanding** counts open tags only. Resolving or cancelling a tag never generates a replacement estimate. A reopened tag reuses its original identity.
- **Remaining effort** adds the direct effort of open tags to the unissued estimate times estimated effort per tag. Time on a task is multiplied by the number of simultaneous people required.
- **Exposure** compares two independently checked cutoff schedules. The comparison removes only unissued findings. Actual jobs, opening and quality duties, final gates, roster, calendars, material receipts and protected commitments remain. A missing release or input withholds the affected difference.

For the first partial write-up the seven outstanding tags need **11 person-hours** because two need two people for 90 minutes and five need one person for 60 minutes. The remaining 18 estimates add 18 hours. Counting the original 30 in addition to the issued tags would double count work. Subtracting only the seven open tags would incorrectly restore the five resolved findings.

These fixtures use a **synthetic 30 per baseline**, one certified mechanic for 60 minutes per estimate, and 45 minutes of qualified quality time per opening or recheck. The small replay uses 30 minutes for final baseline closure. The scale workload retains the existing 90-minute baseline job as final work. A configured estimate is a planning assumption, with no guaranteed bound or probability attached. Timing and penalty units are illustrative. At the first small cutoff, including the estimate extends the modeled release by 72 hours and raises modeled fleet cost by 17,280 units. This compares hypothetical schedules and does not measure savings.

## State, authority and ordering

1. Identify the exact aircraft, line number and baseline Shop Order Identifier (SOI). An SOI is the job. Preserve leading zeros. Use a globally unique planning key when the same public SOI appears on several lines. Every finding belongs to one baseline.
2. Replay effective and recorded times at the physical cutoff. Use the newest known revision per event. A later correction can withdraw an earlier signoff even if its new effective time is in the future. Reject conflicting identities and ambiguous sequences.
3. Before start, reserve opening capacity. After a recorded start, admit real `issued` jobs, their corrected demand and any `resolved`, `cancelled` or `reopened` state. A repeated delivery with the same event identity has no additional effect. A second independent issue of an existing tag is rejected.
4. Accept `inspection_complete` or `writeup_complete` for the initial signoff. It releases unissued capacity only. A `writeup_reopened` event withdraws signoff. The recheck is a real appointment only after signoff and after every active finding is addressed.
5. Require `validation_passed` before the real baseline close can enter dispatch. A failed recheck needs another explicit signoff and revalidation. It does not automatically seed another full allowance. A new or reopened finding invalidates a pass. Require `baseline_completed` to retire the baseline.
6. Require the final baseline finish for downstream release. A known close is a finish anchor. Unsupported start, overlap and negative-lag interpretations against that release are rejected. Missing predecessors, active stops and unavailable qualifications continue to block placement. A protected commitment that would bypass an inspection gate rejects the plan.

The clock updates evidence only. Neither a planned time nor a local handoff proves a source event. Unissued work and unconfirmed rechecks or closures stay outside the frozen shift. Forecast times beyond it are conditional. Opening and revalidation duties reserve real qualified crew, appear on the complete lead board and receive no SOI completion credit. Only real dispatch assignments form the denominator at the next cutoff. Changing the selected observation cannot move a frozen assignment or retroactively change its original effort.

## Synthetic adapter boundary

`inspection_events.Inspection` binds a `Link`, normalized job key, expected count and explicit opening, estimate and validation `Job` templates. Use `inspection_catalog.bind_baselines(operations, allowances, demand)` to select a configured set of source SOIs exactly. Pass pairs of unique planning key and `Link`, a map from public SOI to expected count, and a function that returns the three job templates for a link. A suffix, a different case or a lost leading zero never adds an inspection. An unmapped event stops the build. Supply the resulting bindings to `inspections.prepare`. The public fixtures use only generic CHECK-01 through CHECK-09. No identifier prefix, private mapping, task durations or production adapter should be inferred from these examples.

`Fact` carries event identity, exact link, kind, effective minute, recorded minute, sequence, and optional tag and work. Physical times use integer minutes since the epoch. `issued` and `revised` require full rework demand. Other tag transitions reference the existing tag. A `retracted` revision withdraws the earlier event. A conflict with a job already present in the ordinary census rejects the input. Identical real jobs are counted once.

```python
from inspection_demo import families, history, raw_case
from inspections import prepare
from planner import solve
from verify import verify

source, _ = raw_case(1)
case = prepare(source, families(), history())
plan = solve(case)
verify(case, plan)
first = case.inspections.balances["CHECK-01"]
print(len(first.outstanding), first.remaining, plan.total)  # 7 18 None
```

Use a fresh unexpanded source for every cutoff. `inspection_demo.snapshot` also binds observations, named crew, qualifications, material evidence and the labor revision into the frozen exercise. `verify.verify_inspections` independently checks the allowance, demand, inherited limits, release edges, deferred work and any real tag anchors. It runs alongside the normal crew, precedence, calendar and pricing verifier. The ledger and independent graph checks are synthetic examples. Real data freshness, relationships and staffing rules require verification at integration.

## Reproduce

```sh
python inspection_demo.py
python -m unittest test_inspection_catalog test_inspection_events test_inspection_edges test_inspection_planner test_inspection_view -v
python check_contracts.py
ENGINES=chromium,webkit,firefox python check_inspections.py
```

See [workspace API and optional dependencies](WORKSPACE.md) and [the scale commands](README.md#reproduce-the-scale-runs). Keep all inputs synthetic. The guide, application and scale reports are local demonstrations without live connections, authorization or production dispatch writes.
