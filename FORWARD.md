# Plan through completion using supplier dates

Open [Parts in the fleet plan](http://127.0.0.1:3000/?cut=busy&view=parts#outlook) after starting `python workspace.py`. In this synthetic replay the part is a valve on line `0029`. Its shop order identifier (SOI) identifies the job. The part card keeps the original supplier ECD, the date FGI used to schedule, the first slot booked, and the number of related jobs together. The lead board repeats the cap beside the affected SOI. Choose **View linked SOIs** for the full list of affected jobs. It includes independent open holds and part impacts. Follow a link to the job’s prerequisites or return to the same list. The same trace is available at `GET /api/v1/outlook/parts?scene=busy&impact=SIM-LONG`. After arrival, the links remain visible and the number waiting on this part falls to zero.

**An ECD moves the forecast. Only an actual arrival or withdrawal clears the corresponding physical shortage.** A future booking reserves forecast capacity for the mechanic, tools and station. It carries no authority to start work. The next-shift board and its performance denominator contain only independently checked commitments.

|Snapshot in Eastern time|Facts known by the cutoff|What the planner does|
|---|---|---|
|Jan 2 at 06:00, [busy](http://127.0.0.1:3000/?cut=busy&view=parts#outlook)|Valve ECD Feb 12, no actual arrival|Displays Feb 12 and the **3-week cap**. Uses Jan 23 at 06:00 as the earliest part availability. The actual job may start later.|
|Jan 2 at 14:00, [late correction](http://127.0.0.1:3000/?cut=late&view=parts#outlook)|Supplier revises to Jan 10|Uses Jan 10 with the date-only assumption. The preceding shift still shows Feb 12 and Jan 23.|
|Jan 2 at 22:00, [arrival](http://127.0.0.1:3000/?cut=removal&view=parts#outlook)|Actual arrival at 21:30, recorded 21:45|Clears this impact. Any remaining constraint still applies. Third shift gets Jan 3 performance credit. Eligibility uses Jan 2.|
|Jan 3 at 06:00, [refresh recovery](http://127.0.0.1:3000/?cut=fallback&view=parts#outlook)|The supplier projection has been superseded|Checks the refresh against a full rebuild and charges the fallback to this ordinary cycle.|

All dates in the example are in 2031. **Supply risk** gives the lead time by which a capped booking needs the part ahead of the supplier. If the original date holds, even an instantaneous job cannot let that aircraft finish before arrival plus any mandatory milestone lag. The card prices that floor with the aircraft's configured synthetic curve relative to its projected finish. A zero floor leaves room for other delay. An unknown finish or tariff leaves the increase unknown. Never add these warnings across parts, or treat them as measured fleet savings. The diagnostic has no effect on sequencing.

## Full SOI completion

An FGI finish prerequisite must finish before the successor starts, including any required wait. The schedule uses the entire modeled duration or an as-known full completion. A mechanic’s partial-operation note stays in the reason log. It cannot release work. Check actual completion again before starting execution.

The normalized entry points `fleet_plan.plan` and `fleet_plan.recommend` reject negative finish-to-start lags up front. `whole_soi.check_schedule` checks the resulting times in the forecast, physical subset and graph used for drill-downs. The generic relation tests retain signed offsets to exercise inherited constraints. Use the FGI entry points for a private adapter. Preserve separately authorized concurrent work, such as an inspection witness. Do not translate an early-release note into a concurrency edge.

For an additional check on all six methods and every archived cutoff run `python -S check_finish_links.py evidence evidence/forward`. After reproducing either matched experiment locally, pass its individual suite directories and the refresh directory instead. This verifies the forecast and then isolates the assignments and inspection appointments actually present on dispatch. A prerequisite omitted from the frozen list cannot be supplied by a conditional forecast. Counts represent individual plan observations and can include repeated work across experiments.

## As-of contract

The synthetic adapter reads revision history from the local source. It has no live ETRAC connection or writeback. A minimal example at the first cutoff is

```json
{
  "etrac_id": "SIM-LONG",
  "part_number": "SIM-VALVE",
  "line_number": "0029",
  "soi": "A29-0141",
  "effective_at": "2031-01-02T05:30-05:00",
  "recorded_at": "2031-01-02T05:45-05:00",
  "ecd": "2031-02-12",
  "actual_arrival": null
}
```

- Match the impact to the part, the **exact line string** and the SOI. Resolve only revisions effective and recorded by the physical site cutoff. Ignore later knowledge even if backdated. In this fixture `index["A29-0141"] = Operation("0029", "A29-0141")`. Keep identifiers synthetic in this repository.
- `actual_arrival` can be omitted until the part is in hand. A supplied actual date takes precedence over its ECD. Reject an actual in the future or later than the recording. No second signal is required. The legacy demo's `received` event represented an actual arrival at its effective time. Only the historical adapter maps that event. An explicit withdrawal clears its specific impact. A reopening needs fresh evidence.
- For each open impact use the earlier of its ECD and **the physical planning cutoff plus 21 local calendar days**, preserving the wall clock across seasonal changes. Exactly the limit is uncapped. The bound is applied anew at the next planning snapshot. It never overwrites the source or a frozen shift. Timestamps require an offset. Date-only ECDs use site midnight by default. `ArrivalPolicy.date_minute` changes that synthetic assumption. Ambiguous or nonexistent local instants are rejected.
- A past, unconfirmed ECD is marked overdue. The synthetic default allows the next eligible forecast slot at or after cutoff. `ArrivalPolicy.overdue_minutes` can supply a nonnegative delay or `None` to withhold. A missing ECD and missing actual remain unresolved. There is no three-week default for undated work.
- Wait for **all** active impacts on a job, independent material requirements, its applicable predecessors, inspection gates and other hard limits. The maximum of the release times controls the earliest eligible slot. A credible arrival in the forecast does not waive a certification, move a protected job or bypass a hold. An estimate for one aircraft hold applies only to that named hold and has no three-week limit.
- The two artificial hold estimates here are A29 review at Jan 3 06:00 and A01 stop at Jan 3 14:00. They are separate as-of inputs. The algorithm does not read later removals to infer estimates. Undated holds prevent a complete forecast. An unknown contract can coexist with a known finish. On the late cut A26 has no confirmed price so no total fleet penalty is claimed.

## Verification and publication

`forward_projection.project` makes a physical case and a derived case. Estimated arrivals constrain earliest starts only in the derived case. Projected hold releases additionally restrict station access. The search uses the same hard constraints, economic ordering and qualified crew preference as the [fleet algorithms](FLEET_SEARCH.md). The cap limits the availability assumption only. **Finish dates can extend past it by as long as needed.**

`forward_solver.solve` adds future shifts from the supplied calendar until it has a complete placement or reaches unresolved evidence, hard limits, calendar exhaustion or its search deadline. New shifts must follow the existing calendar. The synthetic source provides successive 60-shift rosters with its stated personnel, certifications, external commitments and tools. A caller supplying normalized cases must supply its own verified calendars. No production calendar or approval renewal is inferred. A shortage of slots on an initial calendar is not proof that a feasible job is impossible.

`forward_verify.audit_projection` independently recomputes release times and checks the transformation. The hard-rule verifier checks the whole projected plan and separately checks the physical subset. Unconfirmed jobs, their dependent operations and any required coupled duties stay conditional, including across aircraft. A future shortage on an inspection baseline also constrains opening, reserve and revalidation. Parts on an individual finding apply to that finding. Conditional observations during the shift cannot rewrite the opening board. Only the next designated cutoff closes performance against those accepted assignments.

For a caller with normalized synthetic data, use `fleet_plan.plan(case, evidence, crew_policy, material=events, index=index, holds=estimates, calendars=pages, deadline=deadline)`. Provide an absolute monotonic search deadline with verification and publication time reserved from the earlier of first pull and cutoff. Inspect `publishable`, `conclusion` and `attempts`. `checked.forecast` contains all placed work, `checked.conditional` identifies activities that still rely on an estimate, and `checked.firm` supplies the next-shift slice. Missing inputs or a search limit remain visible. `COMPLETE` describes placement, never a proof of global optimality or of a complete price census.

## Reproduce the measurements

Use the [fleet environment](FLEET_SEARCH.md#reproduce-the-experiment) with a local Chromium. Run these commands from a clean checkout. Choose unused output directories. The first two commands construct the selected plan and the historical control on different information. Do not claim savings by comparing them.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python fleet_plan.py --scene busy --out results/ecd-single
python fleet_plan.py --arrivals-only --scene removal --out results/arrivals-single
python forward_preview.py --jobs 9000 --method restart --out results/ecd-preview
python -m unittest -q test_forward_supply test_forward_calendar test_forward_projection test_forward_solver test_forward_audit test_forward_risk
python forward_quality.py --pilot
```

Inspect `shift/lead.html`, `shift/dispatch.json`, `shift/forecast.json`, `shift/availability.json`, `shift/crew.json` and the timing fields in `cycle.json`. The display check compares all rendered cells on desktop and phone. The separate forecast check reopens and validates the forecast after publication. The initial and exceptional timings are reported separately. A normal fallback counts against its full 900-second limit.

The [decision table](FORWARD_DECISION.md) covers the six methods on matched inputs. Each of seven synthetic families includes the heavy and late cutoffs. The heldout family also covers the other five consecutive shifts and the selected method in three refresh modes. Challenges C and D use the same source families as the [arrivals-only study](FLEET_DECISION.md). The forward comparison was fixed before inspecting those families. It is a separate experiment with different information. The [independent bounds](FORWARD_QUALITY.md) limit the possible remaining improvement on the priced cases.

```sh
python forward_study.py --measure results/forward-study
python forward_study.py --verify results/forward-study
python forward_decision.py | cmp - evidence/forward/decision.json
python forward_decision.py --markdown | cmp - FORWARD_DECISION.md
python forward_archive.py --verify
python forward_quality.py | cmp - FORWARD_QUALITY.md
```

The serial study writes a new result set and independently reconstructs all paths from source. The last four commands verify the published evidence. Fresh elapsed times will differ. `forward_archive.py --verify` checks the retained heldout boards, forecasts, crew records, availability and conditional indices. The exact trial order, implementation revisions and failed tests are in [PROGRESS.md](PROGRESS.md).
