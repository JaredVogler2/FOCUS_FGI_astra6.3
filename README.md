# FOCUS FGI

FOCUS FGI builds a verified next-shift work list and a separate fleet forecast using synthetic aircraft, jobs, crews and events. The scheduler minimizes modeled lateness beyond scheduled 744 among the feasible plans it evaluates. This public exercise contains no operational data, production configuration or live connectors. It confers no dispatch authority.

## Fleet scheduler

**Bounded search is the best verified plan found on this synthetic workload.** It starts from the frozen scheduler, tries different orders for shared crews and tools, and keeps a change only after hard-rule verification and a fleet-wide price comparison. Across 15 fully priced snapshots the mean cost was 7,112,707 synthetic units, 29.70% below the control. It beat the control and the delay-based method in all ten fully priced held-out cases. The six partial cases improved on the same priced aircraft. Their fleet totals remain unknown. The independently checked upper bound on the optimality gap is 7.90% across fully priced cases. Unprotected projections changed frequently. All 168 protected assignments stayed fixed.

Use [Fleet decisions](http://127.0.0.1:3000/#economics) in the local workspace to inspect the selected economic method. The [decision table](FLEET_DECISION.md) compares the frozen control, delay-based dispatch and bounded search on identical source snapshots. The [experiment guide](FLEET_SEARCH.md) gives the assumptions, limitations, oracle and benchmark commands. The [independent certificates](FLEET_QUALITY.md) bound the remaining improvement at each cutoff. The [rule inventory](CONSTRAINTS.md) identifies which inherited constraints can be represented.

```sh
python fleet_oracle.py
python fleet_decision.py evidence/fleet-{development,heldout,stress}.json
python fleet_evaluation.py --markdown
python workspace.py
```

The first three commands can run offline with Python 3.12 and IANA time zones. The decision command uses Bash brace expansion. Use `python fleet_release.py --verify` for an independent full recheck of the held-out plans, including the three methods' saved assignments, timing receipts, lead views, forecasts, bounds and verified crew opportunities. It reconstructs the inputs and verifies every booked job. It does not remeasure a past wall clock.

Open the [overnight shift](http://127.0.0.1:3000/?cut=quiet#economics) to compare physical cutoff with shift credit. Select [heavy changes](http://127.0.0.1:3000/?cut=busy#economics) for a 30-aircraft, 50,000-job snapshot. **Open lead board** shows the full frozen shift. **Work list** distinguishes committed SOIs from future placements and unplaced work. **Crew details** explains the assessment preference on a booked SOI. **Limited slack** and **Protected** bring time-sensitive commitments into view. **8h delay exposure** reprices one aircraft at a time and labels missing estimates as unknown. **Evidence** compares the new list to the previous projection and closes the earlier frozen plan against observed completions.

To generate a new synthetic shift, install the optional Playwright and Chromium dependencies described in [the workspace guide](WORKSPACE.md), then run the following command in a fresh directory.

```sh
python fleet_plan.py --scene removal --out results/selected-one
```

The output includes `shift/lead.html`, `shift/dispatch.json` and a separate `shift/forecast.json`. The default held-out case checks the new result against the archived hashes. The Python entry point `fleet_plan.recommend` accepts normalized cases, approved task assessments and an explicit crew policy. The policy and published decisions have no production authority.

![Selected fleet costs and aircraft tradeoffs after holds were released](evidence/fleet-decisions.png)

The example above shows the held-out release shift. Seventeen aircraft cost less and twelve cost more, with a net decrease of 2,870,699 synthetic units. Compare [the phone layout](evidence/mobile-fleet.png) with [a cutoff where four aircraft cannot be priced](evidence/mobile-unpriced.png).

## Open the workspace

Use Python 3.12 with system IANA time zones. The application and core tests use the standard library.

```sh
python -m unittest -v
python replay.py
python workspace.py
```

Open [Shift overview](http://127.0.0.1:3000/). The 12-aircraft role exercise starts with 52 assigned jobs, 63 additional placements in the forecast and 29 blocked SOIs. The synthetic site uses UTC. Select a shift to move through the replay. See [the walkthrough and API contract](WORKSPACE.md), [measured results](RESULTS.md), [rule inventory and gaps](CONSTRAINTS.md) and [reproduction log](PROGRESS.md).

![Shift overview with intrashift progress, last closed score, exposure and priority work](evidence/overview.png)

|When|What to check|
|---|---|
|Before shift|[Lead dispatch](http://127.0.0.1:3000/#dispatch) has the frozen SOIs, mechanics, times, required qualifications and protected commitments. [Mechanic history](http://127.0.0.1:3000/#mechanics) traces touches to individual posted clock transactions by BEMSID and exact SOI.|
|During shift|[Shift tracker](http://127.0.0.1:3000/#tracker) replays source confirmations, self-reports and newly blocked work without changing commitments. [If missed](http://127.0.0.1:3000/?work=impact#priorities) shows which unconfirmed jobs could push releases later.|
|At the next cutoff|[Performance](http://127.0.0.1:3000/?shift=second#performance) closes the prior plan against the new source evidence. Review every SOI in the delta. The next shift has its own plan.|
|Across shifts|[Daily performance](http://127.0.0.1:3000/?shift=following&period=day&date=2031-03-18#performance) pools earned and planned minutes for a single score, with shift, date range, team, superintendent position and MBU filters. Incomplete periods show coverage.|
|Customer inspections|[Inspection replay](http://127.0.0.1:3000/#inspections) shows issued tags replacing estimated work, quality appointments, assigned crew, open ETRAC impacts and the explicit signoff before revalidation. [Customer inspection outlook](http://127.0.0.1:3000/customer?view=inspections&shift=night) omits staffing and costs.|
|When support is needed|[Supply chain](http://127.0.0.1:3000/#supply) shows synthetic ETRAC impacts by part, line number and SOI with estimated arrival (ECD). [Quality](http://127.0.0.1:3000/#quality), [support](http://127.0.0.1:3000/#support) and [engineering](http://127.0.0.1:3000/#engineering) can review issues across shifts. [Customer lookahead](http://127.0.0.1:3000/customer) omits internal economics and personnel.|

<p>
  <img src="evidence/mobile-priorities.png" alt="Unconfirmed priority SOIs and modeled release impact" width="30%">
  <img src="evidence/mobile-tracker.png" alt="Intrashift tracker with evidence time and overdue work" width="30%">
  <img src="evidence/mobile-performance.png" alt="Mobile scorecard pooled by reporting day" width="30%">
</p>

**Third shift opens at 22:00 site time on the prior day.** [Sunday 22:00 counts for Monday](http://127.0.0.1:3000/?period=day&date=2031-03-17&duty=3#performance). [Wednesday 22:00 counts for Thursday](http://127.0.0.1:3000/?period=day&date=2031-03-13&duty=3#performance). In the synthetic first and second shift calendar, 06:00 and 14:00 are the other openings. Reporting credit never advances the physical 744 gate.

A Shop Order Identifier (SOI) is the job itself. Match team, shift roster, full-window task certifications and all other hard rules first. The historical 12-aircraft role exercise retains the earlier 90-minute touch demonstration. A touch measures exposure only. **The economic scheduler uses approved task assessments.** It considers development only with an independently verified alternative start that preserves the schedule and modeled finishes. The 150-minute threshold used in the fleet study is synthetic and configurable. Unknown slack cannot be used for training.

The app offers a source catalog, OpenAPI, an evidence-based graph assistant, read-only MCP over stdio and a synchronous Agent Communication Protocol subset. Actor selection is a demonstration. There is no sign-in, access enforcement, outbound delivery or production write path. Use only synthetic entries.

## Plan for findings before they exist

Open [Customer inspections](http://127.0.0.1:3000/#inspections). The separate two-aircraft replay starts with nine applicable baselines and 30 expected findings each. With 12 tags written and five resolved on the first baseline, seven actual findings remain open and 18 estimates remain in the forecast. Confirmed completion of the inspection or write-up releases the unused 18. Every actual tag counts even above 30.

Only real SOIs and scheduled inspection duties reach the lead board. Resolve the findings, revalidate successfully, then complete the baseline SOI. No forecast estimate or appointment earns a completed SOI. Read [the four-shift walkthrough and source contract](INSPECTIONS.md), or run `python inspection_demo.py`.

## Does it finish within 15 minutes?

**Yes in the local synthetic method comparison.** Over 15 ordinary cycles the selected scheduler reached a verified, usable lead board in a median of 48.31 seconds. Its slowest took 55.61 seconds, and the longest time to a verified forecast was 56.98 seconds. The largest ordinary fallback took 52.63 seconds through the board. Initial board builds took up to 41.41 seconds and separate recovery up to 49.06 seconds. These results include complete readback in desktop and phone layouts. See the [matched refresh comparison](FLEET_DECISION.md#refresh-and-verified-delivery) for the separate full, incremental and reuse runs.

**All 60 ordinary paths passed**, including 11 forced fallbacks across the method comparison and refresh study. The slowest usable board arrived in 57.87 seconds and the slowest verified forecast in 59.36 seconds. Across both studies cold boards took up to 48.07 seconds and separate recovery boards up to 52.20 seconds. The three input paths produced identical assignments. Full rebuild gave the lowest local median on the five paired ordinary cutoffs. This result is specific to local synthetic data.

**Historical controls.** In the original control with 30 aircraft and 50,000 initial jobs, 75 ordinary cycles delivered every verified assignment on desktop and phone. Median elapsed time was 15.80 seconds. The slowest took 33.10 seconds. The separate forecast maximum was 38.035 seconds. All ten in-cycle rebuilds counted against the original cutoff. Two additional checks timed the whole 21-path batch through a fresh application in 7 min 57 s and 8 min 49 s. Live integrations, network distribution and physical device performance remain unmeasured.

Open [Scale replay](http://127.0.0.1:3000/#reference) to inspect an individual trial or [measured results](RESULTS.md) for all five. Run `python audit_series.py --published` to verify the saved reports and application receipts. See [the phone timing panel](evidence/mobile-ready.png).

## Reproduce the historical scale controls

Each run creates a separate local source, manifests and output directories for all seven cuts and three refresh paths. Use fresh directories so failed trials remain available. A partial output is insufficient. Check the exit code and audit the artifacts.

```sh
# Small trial
python benchmark.py --jobs 3000 --three-shift --experience --out results/smoke

# Matched 50,000-job controls, without and with the assignment preference
python benchmark.py --three-shift --out results/rotation-control
python benchmark.py --three-shift --experience --out results/rotation-crew
python audit_report.py results/rotation-crew/report.json --files
python audit_crews.py results/rotation-control results/rotation-crew
python audit_closures.py results/rotation-crew
python workspace.py --reference results/rotation-crew
```

For complete readiness testing, install the optional browser tools described in [the guide](WORKSPACE.md). The first command times every desktop and phone cell. Use the additional two runs to rotate refresh order in every scenario.

```sh
python check_readiness.py --out results/render-verified
python audit_report.py results/render-verified/report.json --files
python audit_pulls.py results/render-verified | cmp - evidence/source-pulls.json
python check_readiness.py --out results/render-1 --order-offset 1
python check_readiness.py --out results/render-2 --order-offset 2
python audit_series.py results/render-verified/report.json results/render-1/report.json results/render-2/report.json --files
FGI_REFERENCE=results/render-verified python check_ui.py
python workspace.py --reference results/render-verified
```

For an extra test of delivery through the actual workspace, use a fresh directory. This deliberately runs the entire 21-path experiment before opening both clients, including the initial build, fallback and separate recovery paths.

```sh
python check_delivery.py --out results/complete-delivery
python audit_delivery.py results/complete-delivery/report.json results/complete-delivery/delivery.json --files
```

Inspect [Scale replay](http://127.0.0.1:3000/#reference) with the results attached. Search the forecast, open the entire lead board, and reconcile consecutive cutoffs. The full documents are in `initial/full/lead.html` and `initial/full/forecast.json` under the output directory. Without an attachment the scale view displays archived measurements. The original 12-hour control remains reproducible with `python benchmark.py --out results/verified`.

### Customer inspection workload

The [inspection scale sample](http://127.0.0.1:3000/?sample=inspections#reference) keeps all 50,000 initial SOIs and adds 8,100 estimated findings to the forecast. The job list and performance denominator exclude estimates and quality duties. The full board includes every scheduled duty. To reproduce the separate 21-path measurement and open its underlying boards, use a fresh directory.

```sh
python check_delivery.py --inspections --out results/ci-delivery
python audit_delivery.py results/ci-delivery/report.json results/ci-delivery/delivery.json --files
python workspace.py --inspection-reference results/ci-delivery
```

Use `--reference results/render-verified` on the same server to attach both experiments. For the inspection benchmark without the additional full workspace traversal, use `python check_inspection_scale.py --out results/ci-standalone --files`.

## Scope and evidence

At each site-local cutoff admit all aircraft with open work whose scheduled 744 date is today or earlier. Actual unload has no effect. Replay events in physical time through the inclusive cutoff, then sequence order. Reject ambiguous ties. An empty scheduled date withdraws the goal. Report unknown dates separately from not-yet-due aircraft. Completed work stays closed absent an explicit reopening. Earlier constraint removals stick. Keep external reservations and completed predecessor anchors even when their aircraft cannot enter FGI. Missing or still-open external predecessors block the dependent operation.

`replay.py` steps across local midnight in New York and the following shift. An early unload cannot advance entry. A completed operation is absent, a removed stop is gone and a carried stop remains until the last cut. Two rostered workers permit one active worker under the inherited 85% rule. An outside booking consumes that capacity in shift two. In the two-aircraft comparison, finishing two high-rate operations first leaves 90 units on the one-operation aircraft. Reversing the order leaves 900 units on the high-rate aircraft. The held third aircraft makes the combined total unknown.

## Synthetic economics and scheduling

The Eastern economic workload prices each release or delayed handoff under configured original-744 clocks and nonlinear minute rates. A changed admission date does not implicitly reset liability. The selected policy compares verified costs only on the same known finishes and price identities. See [the experiment guide](FLEET_SEARCH.md) for how to model an unconfirmed clock or an explicitly rebased agreement.

The following details describe the earlier UTC controls and small replay.

- Eligibility begins at the start of the scheduled date. For these fixtures lateness starts at **the next local midnight**. Both choices are explicit. No extra grace days are added.
- `model.Rule(curve=((0, 1), (1440, 3)), milestone="handoff", lag=30)` charges one integer unit per late elapsed minute for the first day and three thereafter. Handoff is the last required release plus 30 minutes. Use `milestone="release"` with lag zero for final release itself. `workload.assemble` and `replay.example` supply the synthetic rules. No monetary meaning or approved production assumptions are implied.
- An unplaced required operation means unknown finish. Missing rates mean unknown cost. A missing goal is a scope exception outside the eligible subtotal. JSON null signifies unknown. Never report a known subtotal as the fleet total.
- `planner.solve` tries fewer-open-jobs first and a marginal-rate per remaining person-minute priority, also enumerating aircraft orders on tiny inputs. Each decode respects exact protected bookings and prioritizes their ancestors. Compare verified candidates by strict reduction in unknown sets, then exact fleet cost on identical coverage, then fewer blocked jobs. Incomparable coverage cannot displace the incumbent. Small-order enumeration is still a greedy crew and slot search. There is no global optimality or infeasibility certificate.
- `verify.py` independently checks the normalized census, bookings, graph, crew, duty, calendars, locks and economics. The lead board is serialized, parsed back cell by cell and atomically renamed. The forecast is written and read back separately. Forecast booking tuples are operation key, UTC epoch minute and ordered crew. Finish times use the same minute basis. Blocked reasons distinguish missing evidence, holds, dependency failure and a placement search miss. Both outputs use the same conservative feasible assignments. Neither authorizes dispatch.

## Control timing contract

The source simulator writes immutable aircraft shards and per-cut manifests before measurement. The three-shift workload advances by eight hours. The original control uses 12 hours. The simulated cutoff coincides with the first local pull. `cycle` also accepts an earlier monotonic cutoff and charges that time. The clock includes manifest and shard reads, hashing, replay, resource construction, planning, validation, serialization, complete HTML file creation, readback, verification and rename. Forecast readiness is cumulative from the same start through verified JSON publication. The board waits for the full search. Neither a query nor a partial board stops the clock.

Full reads all shards. Delta fetches only changed shards and replays all cached history. Reuse also checks content and derived-state hashes, same UTC site day, forward cutoff and absence of newly visible events before reusing an aircraft's eligibility and completion anchors. Jobs, calendars, crew and cross-aircraft schedules are rebuilt in every mode. The cache is local to one run with fixed code and policies. A damaged entry triggers a fresh complete pull within the original timer. A corrupt source fails closed. Compared paths must agree on source, candidate economics, board and forecast hashes.

Initial build and a separate cold recovery are outside the ordinary 900-second gate. The injected fallback remains inside it. The standard-library benchmark measures verified file publication. The optional Chromium benchmark requires complete desktop and phone readback over local HTTP, with a second check that the last SOI and crew are reachable. The phone timestamp includes desktop verification. Live source latency, physical phones, external delivery and production approval remain untested.
