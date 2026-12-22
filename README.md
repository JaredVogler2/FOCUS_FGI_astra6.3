# FOCUS FGI

FOCUS FGI builds a verified next-shift work list and a separate fleet forecast using synthetic aircraft, jobs, crews and events. The scheduler minimizes modeled lateness beyond scheduled 744 among the feasible plans it evaluates. This public exercise contains no operational data, production configuration or live connectors. It confers no dispatch authority.

Open [Run times](http://127.0.0.1:3000/analytics) to compare each shift from collection through crew checks, rendering and publication. Download the timing CSV or select the Board ready tile in Fleet plan. The 15-minute gate applies to a normal pre-shift run, including fallback. The multi-method research study is offline.

## Run the shift from one screen

Open the [Command center](https://focus-fgi.vercel.app/?cut=busy&view=command#outlook). Choose an MBU, superintendent position or team, then select the observation time. The opening assignments remain fixed. The latest closed score, current signals and forecast are distinct.

- [Interventions](https://focus-fgi.vercel.app/?cut=busy&view=command&panel=interventions#outlook) shows who needs help, the SOI, assigned crew, contact and time to follow up. Open the SOI’s reason log or follow the same assignment to close.
- [Job impact](https://focus-fgi.vercel.app/?cut=busy&view=command&panel=impact&trial=supplier-SIM-LONG#outlook) shows how using the original supplier ECD changes the verified fleet forecast. Each case is separate. An untested effect is unknown.
- [Forecast risk](https://focus-fgi.vercel.app/?cut=busy&view=command&panel=risk&tail=A29#outlook) explains the finish range and which assumptions drive it. The scenario weights are illustrative.

See the [shift guide](WORKSPACE.md#command-center) for a worked example. For integration, compare the [public and private contracts](https://focus-fgi.vercel.app/api-docs/#service-lab) and run the [isolated service tests](service_lab/README.md). The public exercise uses synthetic identities and a tab journal. The private rehearsal tests publication, shared feedback, read-only agents and recovery on one host.

## Learn one shift

[Watch the narrated walkthrough](https://focus-fgi.vercel.app/walkthrough.html) · [Print the shift card](web/shift-card.pdf) · [Save the video QR code](web/video-qr.png)

<a href="https://focus-fgi.vercel.app/walkthrough.html"><img src="web/video-qr.png" width="164" height="164" alt="Scan to watch the public synthetic walkthrough"></a>

Tap **Play walkthrough** to follow a protected job from assignment through shift close. The 11-minute, 17-second recording has 18 chapters with English narration, on-screen captions and a transcript. Jump to [Check progress](https://focus-fgi.vercel.app/walkthrough.html#tracker), [Read the final score](https://focus-fgi.vercel.app/walkthrough.html#results) or [Trace a late part](https://focus-fgi.vercel.app/walkthrough.html#parts).

Already familiar with the shift? Start at [5:20 in the Command center](https://focus-fgi.vercel.app/walkthrough.html#command). Follow a [missing kit](https://focus-fgi.vercel.app/walkthrough.html#actions) to Fulfillment, [compare a delayed handoff](https://focus-fgi.vercel.app/walkthrough.html#impact), [read the forecast range](https://focus-fgi.vercel.app/walkthrough.html#confidence) or [find the REST, MCP and ACP guides](https://focus-fgi.vercel.app/walkthrough.html#integrations). The last example shows the documentation for the separate private rehearsal. There is no live private service on the public site.

Open the [synthetic Fleet plan](https://focus-fgi.vercel.app/?cut=busy#outlook). Choose **Lead**, **Mechanic**, **Manager** or **All roles**. Use the role button at the top to switch or clear your choice. This changes shortcuts and guidance in this tab. It grants no permissions.

Choose **Practice a shift** to follow one job from dispatch to the next snapshot. Each step opens its evidence in a separate tab. Try **Mechanic** with the example BEMSID `SIM-P401`, then switch to **Lead** and check the same assignment. The [first-shift guide](WORKSPACE.md#your-first-shift) covers all nine views and the future sign-in boundary.

## What to check on a phone

[Follow a missed SOI through the shift](SHIFT_REVIEW.md) or open [Team reasons](https://focus-fgi.vercel.app/?cut=busy&view=blockers#outlook). Mechanics, leads and managers can log observations against the frozen assignment. A missing network link goes to Manufacturing Engineering and Industrial Engineering. A missing part or time spent searching goes to Fulfillment. These reports leave the score unchanged. A partial release stays in the log. Every finish-to-start link still requires the full predecessor SOI.

Try the [training opportunities](https://focus-fgi.vercel.app/?cut=busy&view=training#outlook) and [Quality and customer inspections](https://focus-fgi.vercel.app/?cut=busy&view=inspections#outlook) for the same opening shift. The hosted exercise keeps entries in one tab. Use [the shared local test](SHIFT_REVIEW.md#run-the-shared-test) to verify that teammates can see one another’s reports.

<p>
  <a href="https://focus-fgi.vercel.app/?cut=busy#outlook"><img src="evidence/mobile-outlook.png" width="30%" alt="Choose a role or practice the shift above the 390 frozen SOIs and three-week ECD cap"></a>
  <a href="https://focus-fgi.vercel.app/?cut=busy&amp;view=tracker&amp;scope=mbu%3AAssembly&amp;at=465&amp;queue=review#outlook"><img src="evidence/mobile-intervention.png" width="30%" alt="Intervention for a protected SOI with assigned mechanic and aircraft delay exposure"></a>
  <a href="https://focus-fgi.vercel.app/?cut=busy&amp;view=training#outlook"><img src="evidence/mobile-training.png" width="30%" alt="Seven seats with no qualified backup and possible certification opportunities"></a>
</p>

Select a screen to open the example. The first shows the role picker and frozen start, the second a lead’s review queue 15 minutes before close and the third potential training for the next three shifts. Use the role button to match the Lead or Training example. [See the mobile study](evidence/mobile-study.png) for the fleet-wide comparison.

## Integration and transfer

**Connecting an approved internal language model?** Give the private coding agent the [Ask FOCUS LLM handoff](LLM_HANDOFF.md) with this revision. It explains the purpose of FGI, walks through two real code paths using synthetic jobs, and proposes a read-only pilot for job blockers and part dates. The [Kiro kit in this checkout](web/guide/kiro-kit.zip) includes the handoff and a [20-question offline evaluation](migration/kit/ask_focus_eval.json). The current app requires no model or API key.

Start with the [Kiro handoff](https://focus-fgi.vercel.app/guide/handoff.html), [data dictionary](https://focus-fgi.vercel.app/guide/catalog.html), [Ask FOCUS plan](https://focus-fgi.vercel.app/guide/ask-focus.html), [Posit Connect guide](https://focus-fgi.vercel.app/guide/connect.html) and [API reference](https://focus-fgi.vercel.app/api-docs/index.html). The [downloadable kit](https://focus-fgi.vercel.app/guide/kiro-kit.zip) contains offline HTML, a [mapping worksheet](https://focus-fgi.vercel.app/guide/mapping.csv) with suggested destination table names, read-only metadata templates, disconnected checks and private work prompts. The documentation also ships in `web/guide` and `web/api-docs` for the exact checked-out revision.

**Separate Posit Connect addresses.** Give Kiro the [API hosting handoff](POSIT_API_HANDOFF.md) from the full source or extracted kit. [Compare two paths, two hosts and one combined application](https://focus-fgi.vercel.app/guide/connect.html#split). The current Python review serves both the UI and demo API together. The private launch guide covers the changes for an independently published API.

The [static site](https://focus-fgi.vercel.app/guide/guide-site.zip) and [API-only reference](https://focus-fgi.vercel.app/guide/api-docs.zip) can be published separately. No enterprise database, credential, real mapping or production deployment is included. Keep all actual discovery inside the approved environment. Use [HOSTING.md](HOSTING.md) to rehearse with the intended Connect prefix. Run `python -S package_connect.py --stage results/posit` from a complete release to build separate verified application, guide and API reference directories offline.

```sh
python -S build_guide.py --check
python -S -m unittest test_migration test_guide test_connect_review
python -S migration/kit/prove_history.py
python -S -m migration.replay_slice
python -S connect_review.py --prefix /content/demo-fgi --port 3081
```

For a one-way transfer, use the [private import checklist](https://focus-fgi.vercel.app/guide/handoff.html#import). Transfer the full source archive at the reviewed commit. Preserve the trusted checker hash and source fingerprint separately. Before making any local edits compare the checker and run `python -I -S -B check_handoff.py --expect EXPECTED_DIGEST`. The [SQLite rehearsal](migration/replay_slice.py) exercises three consecutive shifts, an overnight gate, a late clearance, repeated SOIs, the three-week cap and an actual arrival learned after cutoff. [Expected results and limits](https://focus-fgi.vercel.app/guide/integration.html#slice).

On the private scheduling worker, use [the solver and browser checks](https://focus-fgi.vercel.app/guide/handoff.html#worker) after the offline source rehearsal. With the approved packages in `requirements-fleet.txt`, one numerical thread and a local Chromium executable, run `python -B -m migration.worker_check --board`. This checks the six-aircraft proof, two physical assignments on desktop and phone, and a separate verified forecast using only local synthetic data.

## Fleet plan

See the [hosted review guide](HOSTING.md) for sample routes, tab-only feedback and deployment checks. The hosted landing page opens Fleet plan. Local operation also supports the append-only review journal.

Start `python workspace.py` with Python 3.12 and open [Fleet plan → Parts](http://127.0.0.1:3000/?cut=busy&view=parts#outlook). Choose a shift or trace a job by its shop order identifier (SOI).

**FGI uses part ECDs to plan future work.** When a supplier date is more than three site weeks away, the scheduler uses the 21-day limit. The part card shows both dates, the first booked slot and any gap to the supplier date. In the example, a Feb 12 ECD becomes Jan 23 at 06:00 for a Jan 2 cutoff. Visit the [next shift](http://127.0.0.1:3000/?cut=late&view=parts#outlook) to see the corrected ECD and the [following shift](http://127.0.0.1:3000/?cut=removal&view=parts#outlook) to see the actual arrival.

The lead board stays fixed. A conditional forecast can reserve a crew and tools for the affected job and its successors. Only the verified physical plan supplies commitments, tracker targets and closed performance. [How the two plans work](FORWARD.md) · [Economic and timing decision](FORWARD_DECISION.md) · [Limits on possible improvement](FORWARD_QUALITY.md) · [Views, API and agent clients](WORKSPACE.md)

```sh
python forward_decision.py --markdown
python fleet_brief.py --outlook
python fleet_plan.py --scene busy --out results/selected-ecd
```

The first two commands read the saved synthetic experiment. The third runs one shift from fresh inputs and compares its crew, board, forecast, availability and cost with the saved result. For a new solve follow the [local solver setup](FLEET_SEARCH.md#reproduce-the-experiment). See `shift/lead.html`, `shift/dispatch.json`, `shift/forecast.json` and `shift/availability.json`. For a normalized case with as-of history, use `fleet_plan.plan`. All economics and hold-release estimates are synthetic. No live ETRAC access is configured.

Open the [scheduling study](https://focus-fgi.vercel.app/?study=all#outlook) under Insights or select **Evidence → Compare across shifts**. Inspect fully priced wins, unpriced aircraft, assignment stability, crew opportunity counts and the checked limit on further improvement. Switch between the ECD forecast and arrivals-only control to review each experiment separately. Filtering the study leaves the accepted schedule unchanged.

<!-- ecd-brief -->
**Closeout search · best verified plan found.** With the same ECDs and hold estimates for all six methods, the mean fleet penalty across 12 fully priced synthetic cutoffs fell from 11,246,187.42 to 7,968,243.75 units (29.15%). The selected plan won 12 times, tied 0 times and had no higher totals. The [verified upper bound on the gap](FORWARD_QUALITY.md) was at most 0.83% on these cases. The other 7 cutoffs have known finishes and unknown fleet costs. Their matched subtotals are reported separately.

**Why this method?** Closeout search beat Capacity search in the development case and both unseen cases with known fleet costs. Second start averaged 1,992.50 fewer units across all 12 fully priced cutoffs. Second start tied Closeout search on all 3 fully priced development and unseen cases. A switch requires a win in each group.

**What the lead can use.** The forecast placed all eligible open SOIs at each of 19 cutoffs. On the [heavy shift](https://focus-fgi.vercel.app/?cut=busy#outlook), 50,000 jobs had slots, including 1,673 that depended on future availability. The frozen board had 390 physical SOI assignments and 0 inspection appointments. Compared with the same-input baseline, 18 aircraft cost less and 11 cost more. The net change was -3,381,087 units.

**Will the board be ready in 15 minutes?** All 117 ordinary synthetic runs passed, including 8 forced rebuilds. The slowest board across all methods and refresh paths took 327.12 s. For the selected method, median and slowest board times were 120.34 s and 211.14 s. The slowest verified forecast took 219.09 s from the same start. [Run times](https://focus-fgi.vercel.app/analytics) shows collection, solving, verification and display. [The decision table](FORWARD_DECISION.md) separates initial construction and exceptional recovery. Real data sources, authentication and network delivery still need a site trial.
<!-- end-ecd-brief -->

## Arrivals-only fleet control

The separate control admits only work whose material and hold constraints have already cleared. Some aircraft therefore lack a finish. The following results describe this stricter information set. Avoid comparing its partial subtotals with the complete forward plans.

Six methods run on the same cutoffs. The frozen scheduler is the control. The alternatives price delay along critical paths, search alternative sequences, coordinate scarce capacity across aircraft, reassign work and qualified crews near release times, and repeat the last search from a different starting order. Each challenger keeps a verified incumbent. A move must satisfy all hard rules, preserve coverage and lower the combined modeled charges. Approved crew preferences break economic ties before the shift freezes.

Start with the [small exact cases](FLEET_EXAMPLES.md), including the 3,600 to 2,925 reversal, and the [decision table](FLEET_DECISION.md) for every fleet comparison. See [how the local search works](CLOSEOUT.md), [why the engine was chosen](ENGINE_DECISION.md), the [reproduction guide](FLEET_SEARCH.md) and the [constraint inventory and unsupported rules](CONSTRAINTS.md).

<!-- fleet-brief -->
**Second start produced the best verified plan found.** On 35 fully priced synthetic cutoffs, the mean fleet penalty was 7,902,971.71 units, 28.25% below the frozen baseline. The selected plan improved on the baseline in 10 of 10 fully priced unseen cutoffs. The largest [verified upper bound on the optimality gap](FLEET_QUALITY.md) was 0.85% across fully priced cutoffs. Even at the cutoff with the most room left, a better plan could save at most 59,650 more units. Across 35 fully priced cutoffs with a positive gap from the frozen baseline to the lower bound, the plan captured at least 98.16% of all possible improvement at every cutoff. Global optimality remains unproved.

|Method|Mean fleet penalty|Full wins / ties / losses vs baseline|Worst full increase|Median / max board (s)|Max forecast (s)|
|---|---:|---:|---:|---:|---:|
|Frozen baseline|11,013,834.51|Reference|0|48.76 / 94.16|96.19|
|Delay dispatch|8,616,792.94|35 / 0 / 0|0|55.95 / 96.30|98.66|
|Bounded search|8,074,201.80|35 / 0 / 0|0|68.73 / 112.66|115.96|
|Capacity search|7,913,281.51|35 / 0 / 0|0|88.20 / 198.33|201.79|
|Closeout search|7,904,209.77|35 / 0 / 0|0|114.77 / 179.25|181.99|
|**Second start**|7,902,971.71|35 / 0 / 0|0|126.16 / 223.88|225.28|

The other 14 cutoffs have **unknown fleet totals**. The same aircraft were priced on both sides. Their subtotals showed 14 decreases, 0 ties and 0 increases. Across all shifts, 1,421 eligible aircraft observations yielded 1,386 finishes and 1,379 prices. The forecasts overlap. Do not add their differences as realized savings.

**15-minute check** — 225 of 225 ordinary runs passed, including 44 in-cycle rebuilds. Across all methods and refresh modes the slowest board took 223.88 s and the slowest forecast took 225.28 s. For second start the longest ordinary fallback to a complete board was 223.88 s. Initial and exceptional recovery boards peaked separately at 188.57 and 185.33 s. Full rebuild had the lowest median in the matched [refresh runs](FLEET_DECISION.md#refresh-and-verified-delivery). The clock starts at the earlier of the cutoff or first pull and includes complete desktop and phone readback. It cannot establish production readiness.

**Shift stability** — All 392 protected commitments stayed fixed. Compared with the previous projection for each shift, 336 SOIs were unchanged, 283 moved or changed crew, 15,922 were added and 15,277 dropped out. The crew tie-break met the target on 14,458 of 16,634 (86.9%) critical and 435 of 673 (64.6%) development opportunities. No start, finish or fleet price changed for experience.
<!-- end-fleet-brief -->

### Inspect the decision

```sh
python fleet_oracle.py
python fleet_examples.py
python fleet_decision.py evidence/fleet-{development,heldout,stress,challenge_a,challenge_b,challenge_c,challenge_d}.json
python fleet_evaluation.py --markdown
python fleet_brief.py
python workspace.py
```

The commands above use Python 3.12, IANA time zones and Bash brace expansion. `python fleet_release.py --verify` reconstructs the source and independently rechecks all six methods on Replication A. It verifies every saved booking, crew preference, board, frozen plan, separate forecast, bound and timing receipt. `python fleet_quality.py` checks the additional lower-bound certificates for all seven workloads. Neither command can recreate a past wall clock.

- Open the [scheduling study](http://127.0.0.1:3000/?study=all#economics) or [unseen comparisons](http://127.0.0.1:3000/?study=unseen&against=search#economics). Change the reference to see which step earned its place. Expand a cutoff for the largest aircraft charge increase and decrease, other priced aircraft's net contribution and missing forecasts. Open the link under **How much better could a schedule get?** to see the largest remaining improvement allowed by the independent checks. The selection stays fixed.
- Open [Fleet decisions](http://127.0.0.1:3000/#economics) for the measured Replication A replay. Compare the [overnight cutoff](http://127.0.0.1:3000/?cut=quiet#economics) with its next-day shift credit, then open [heavy changes](http://127.0.0.1:3000/?cut=busy#economics) for 30 aircraft and 50,000 open synthetic SOIs plus conditional inspection demand.
- [Certification and training](http://127.0.0.1:3000/?cut=busy&view=training#outlook) ranks work packages by backup coverage and modeled fleet delay exposure. Trace a synthetic BEMSID to possible credentials and the actual SOIs each could cover. Review [the assumptions and independent checks](WORKSPACE.md#certification-and-training).
- [Team reasons and blocker review](http://127.0.0.1:3000/?cut=busy&view=blockers#outlook) reconciles each missed assignment, routes feedback to both engineers or Fulfillment and shows original and adjusted scores. The local server shares synthetic reports across clients. A hosted preview keeps reports in one tab. See [the decision rules](WORKSPACE.md#report-a-blocker-or-review-a-missed-assignment).
- **Open lead board** shows the full frozen shift. **Work list** separates committed work from forecasts and blockers. Follow an SOI to its predecessor, successor, required part or inspection. **Crew** reports the assessed preference and the reason for exceptions. **Tracker** shows intrashift intervention needs on the same commitments. Close the shift against the adjacent source snapshot. [Results](http://127.0.0.1:3000/?cut=recovery&view=results#economics) pools closed shifts by credited day, range, team, superintendent position or MBU. A partial period has no final grade. The historical role exercise below has separate dates and assignments.

![Paired methods and first usable lead board timing](evidence/fleet-study.png)

For a fresh solve, use the [environment setup](FLEET_SEARCH.md#reproduce-the-experiment) with `requirements-fleet.txt`, local Chromium and one thread per numerical library. Use new output directories. The study runs all 315 paths serially and independently checks every schedule and proposed training opportunity. Allow several hours.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python fleet_plan.py --arrivals-only --scene removal --out results/selected-one
python -u fleet_study.py --measure results/window-study
python -u fleet_study.py --verify results/window-study
```

The output includes `shift/lead.html`, `shift/dispatch.json` and a separate `shift/forecast.json`. The default case checks the new artifacts against the archived hashes. `fleet_plan.recommend` accepts normalized cases, approved task assessments and an explicit crew policy. It produces an advisory forecast.

![Selected fleet costs and aircraft tradeoffs after holds were released](evidence/fleet-decisions.png)

On this release shift, 18 aircraft cost less and 11 cost more than under the baseline. The fleet charge fell by 3,380,688 synthetic units. Compare [the phone layout](evidence/mobile-fleet.png) with [a cutoff where four aircraft cannot be priced](evidence/mobile-unpriced.png).

## Open the workspace

Use Python 3.12 with system IANA time zones. To browse the saved plans locally, run `python workspace.py`. For the full solver test suite install the pinned [fleet dependencies](requirements-fleet.txt). Only the optional engine comparison also needs OR-Tools.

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

Open [Quality on the 50,000-job plan](https://focus-fgi.vercel.app/?cut=busy&view=inspections#outlook) to follow real findings and the reserved work at each cutoff. Compare [customer visit windows](https://focus-fgi.vercel.app/visits.html?cut=quiet&timeline=outlook) with the same shift’s verified board. Only a frozen appointment is firm. The customer projection omits crew, findings and costs.

Open [Customer inspections](http://127.0.0.1:3000/#inspections). The separate two-aircraft replay starts with nine applicable baselines and 30 expected findings each. With 12 tags written and five resolved on the first baseline, seven actual findings remain open and 18 estimates remain in the forecast. Confirmed completion of the inspection or write-up releases the unused 18. Every actual tag counts even above 30.

Only real SOIs and scheduled inspection duties reach the lead board. Resolve the findings, revalidate successfully, then complete the baseline SOI. No forecast estimate or appointment earns a completed SOI. Read [the four-shift walkthrough and source contract](INSPECTIONS.md), or run `python inspection_demo.py`.

## Does it finish within 15 minutes?

The [ECD study](FORWARD_DECISION.md) and [arrivals-only timing results](FLEET_DECISION.md#refresh-and-verified-delivery) cover the measured path through the first usable lead board. Each method pulls local synthetic inputs, constructs the eligible scope, solves, verifies, applies the crew preference, rechecks, publishes and reads the full board back in Chromium on both phone and desktop layouts. The forecast has a separate readiness time. The gate includes ordinary fallback and excludes initial and exceptional recovery runs. Replay timing excludes preparing the simulated upstream source and subsequent offline analysis. Live acquisition, identity checks, organizational service queues, physical handsets and a deployed network remain unmeasured.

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
