# Synthetic development log

Each entry pins the tested revision before the log update. Run from the checkout with Python 3.12 and system tzdata.

## Baseline — 1208002eb5c6058052b658c26324484e8b01433e

- PASS `python -m unittest -v` (3). Optional probe `python -m pytest -q` failed, pytest absent. No third-party test dependency required.
- Inspected the previous project's scheduling reference, engine ledger, validation modules and cycle tooling read-only at 99169b0f31034dbac62d20c24ec18779a8e9902c. No legacy runs. Preserve the 33-group checklist, independent reconstruction and whole-cycle timing. Its full census dispatch and economic date offsets are superseded here.
- Next implement the normalized synthetic subset, replay and adversarial checks. No claim of legacy parity.

## Inventory abb70ff67601ca435cbf8195971d5648410121c8 and replay 8b9dc32570e28fbe90923f8f9580dc197ed77aad

- PASS `python -m unittest -v` (14), `python replay.py`. Checked three cuts and validator mutations. Two fully costed aircraft: count-first 900 versus selected 90. With the held third aircraft the total remains unknown.
- Initial manual run exposed a fixture inconsistency: an observed completion used a window reserved to external work. Moved that reservation to shift two before committing and repeated both commands. Standalone checks cover the removed and carried stops, a missing goal and an external dependency.
- Gaps remain in CONSTRAINTS.md. Next exercise the whole pipeline on matched 50k snapshots and fault injection.

## Failed trial 24f7bbe6307767150dabc7ba6d3621af36e557a4

- FAIL `python benchmark.py --jobs 1500 --out results/smoke`: initial modes matched, quiet rejected an unmet protected commitment. A tentative future operation was selected as a lock without evidence its prior chain had completed. The safety rejection is correct and remains enforced.
- Next supply independent exact protected inputs with explicit follow-up completion observations. Compare the entire previous projection separately for churn. Re-run at 3k and 50k.

## Scale e51e38fd4030a65efb6f3a9d244c86b867b505fb

- PASS `python benchmark.py --jobs 3000 --out results/pins` (21 matched runs) and `python benchmark.py --out results/reference` (21 matched runs, evidence/first-run.json). All 50,000 initial operations placed, 30/30 covered, 6,030,885 synthetic units. Worst ordinary verified board 8.3136 s. Injected cache failures recovered in the measured cycle. Quiet, busy, late, fallback and recovery have unknown fleet totals due to explicit stops. Only one assignment per shift is protected. Almost all tentative next-shift jobs churn because the source does not confirm most prior work.
- PASS `python -m unittest -q` at 1b9be86c1fd51734abb413891cfc592cde7a24b4 (20). Optional Ruff lint at this revision reported unused Booking import. Removed in the next change.
- FAIL `python -m unittest -q` at 0c04470809572e5829d9cc3bf10cc9bd621adb0d (24 passed, one fixture error). The new concurrency case replaced the external worker's roster entry. Retain it and recheck. Next verify every HTML cell and test individual certification bundles on the reference load.

## Readback ffa9d5595edf28938edb430b78a1c19dffd19ffc

- PASS `python -m unittest -q` (26), `python replay.py`, optional `ruff check *.py` (0.11.12). Corrected roster fixture retains outside duty. HTML projections with a swapped operation or person fail independent parsing. The same cutoff and phase checks remain mandatory.
- Next remeasure with eight independently specified protected slots per shift, observed completion events for those slots and explicit inspector credentials. Preserve the first trial for comparison rather than pooling unlike runs.

## Verified reference 89ccc7102003308326a2f9eb12554901102f3229

- PASS `python -m unittest -q` (26), `ruff check *.py`, `python benchmark.py --out results/verified` (21/21). All 15 ordinary cycles passed including two forced rebuilds. Worst ordinary board 10.8570 s, forecast 11.8535 s. Eight exact commitments kept per cut. Initial 30/30 finishes, 50,000 placements, 6,040,740 units versus 7,721,130 count-first. See RESULTS.md and evidence/reference.json for the separate initial and recovery figures, unknown totals and tentative churn.
- PASS at aa672fa5ce2511906f8d43b20e105be6fd0dbad5 `python -m unittest -v` and `python -O -m unittest -q` (31 each), `python audit_report.py results/verified/report.json --files` (source, board and forecast bytes matched the recorded hashes). Independent enumeration confirms the 90-unit minimum for the two-aircraft fixture.
- Limits: static local file timing only, high tentative churn, conservative slot search, no demonstrated speed advantage from caching. Next regression checks exercise report tampering and resource conflicts. Confirm economic policy and close the explicitly listed constraint gaps before considering broader use.

## Regression gate ca3b98f62ef77a2c64f6a9e2f313ba3cfe06972e

- PASS `python -m unittest -q` and `python -O -m unittest -q` (35 each), `ruff check *.py`, `python audit_report.py evidence/reference.json`, `git diff --check origin/main`. Tests reject changed report contents, missing paths, over-cap activation, resource conflicts and reopened parts. No solver or benchmark logic changed after the verified reference run.
- Reproduce the reference with `python benchmark.py --out results/repeat` and `python audit_report.py results/repeat/report.json --files`. Compare decisions and hashes rather than requiring identical timings.
- Next research priorities are reducing tentative churn under incomplete observations, extending the explicit gaps in CONSTRAINTS.md and repeating the comparison under independently confirmed rules. No live timing or dispatch claim.

## Role workspace a4051d240f5abb1d7670847ea2cce2ee369f0824

- Before work, the branch at ca89680091c8ce7c45af99f73f1eda90503afd72 contained static HTML lead output only. Read the old role dashboard notes and grading demonstration at the baseline reference revision without running it. Use the documented 60/40 team demonstration score with separate closed-shift evidence.
- PASS `python -m unittest -q` (35 scheduler regressions), `node --check web/app.js`, `python workspace.py --port 3210 --db results/testui.sqlite3` and headless Chromium inspection at 1420×985 and 390×860. Initial server bind required local network permission. Observed missing favicon (404). Synthetic fixture gives 52 assigned jobs and 29 blocked. New workflow paths still need end-to-end tests.
- Next add handoff records, a customer-only presentation, read-only agent transports and workflow regressions. No production integrations or live data.

## Workflow and agent checkpoint e30a0e6fc78ef518e27c0246ff42bb0633de1e73

- PASS `python check_ui.py` (Playwright, Chromium, temporary SQLite database, 12 screens × 4 widths), `python check_mcp.py` with mcp 1.29.0 (3 read tools, 2 resources), `python check_acp.py` with acp-sdk 1.0.3 (discovery and synchronous question). Both returned a path from WO-4111 to PK-108. MCP emitted a Pydantic lifespan settings warning. The restricted stdio test stalled and was stopped, then the same client passed with local socket access. The first isolated ACP import without dependencies lacked obstore. Installing the SDK dependencies resolved it.
- Next isolate hypothetical receipt solves, test delayed aircraft and immutable locks, strengthen input validation and document the APIs. No live receipts or external actions.

## Receipt and scale checkpoints

- PASS at 4c01d43b2225e99296cea1f9ce55322ca9071b77 `python -m unittest -q` (42). Each isolated part receipt gives a sixth known release. The PK-317 case delays two other aircraft. No fleet saving is inferred. Initial Ruff check flagged compact syntax and a type comparison. Reformatted and fixed both.
- PASS at ffa132d716c836269157e782bd9647a6641e2f75 `python -m unittest -q` (43), `ruff check *.py`, `FGI_REFERENCE=results/verified python check_ui.py` (13 screens × 4 widths, isolated store), `python check_acp.py` and `python check_mcp.py` (revision 8d28d45630491d0f). Recreate results/verified with the benchmark command above. Scale replay revalidates stored artifacts, handles search for protected work and switches to a late-correction cut.
- Next validate structured precedence recommendations and observed duration variance, finish the integration guide and recheck the hosted synthetic preview.

## Interactive acceptance 898cb28be2f6dbc13112a7e36629e4e14ff4e228

- PASS `python -m unittest -q` and `python -O -m unittest -q` (44 each), `ruff check *.py`, `node --check web/app.js`, `git diff --check origin/main`, `python audit_report.py results/verified/report.json --files`. Precedence proposals reject cycles, duplicates and nonexistent removals. A 105-minute observation on a 90-minute job appears as +15 minutes in the engineering view.
- PASS `FGI_REFERENCE=results/verified python check_ui.py`, `python check_acp.py`, `python check_mcp.py` with the SDK versions in WORKSPACE.md. Confirmed 13 browser views at 1440, 1024, 390 and 360 px, report and response, exports, role filtering, isolated simulations, closed score and customer-only fetch. Same optional MCP settings warning as before. Checked the running preview via `python workspace.py --reference results/verified` with environment-specific host binding and verified the revision, 425 initial shift bookings and desktop and mobile presentation. No production deployment.
- Remaining boundaries: synthetic data and identities only, no live shortage or workforce feed, no external project credentials or connectors. The agent guide uses deterministic graph traversal. The ACP surface supports synchronous plain text only. Any future live implementation needs authorized input contracts, identity and access controls, independent approval of policy, and the previously documented scheduler gaps resolved.

## Shift lifecycle baseline ca3bb793ecd3ec0a4c37092f60f2567c0d9ccde4

- PASS `python -m unittest -q` (44). Review identified synthetic scores generated separately from dispatch, no adjacent-cut reconciliation, no intrashift tracking and simple shortage fixtures with no line / SOI binding.
- FAIL `python -m unittest -q` at 731f190c2ca69bca824465ae54e449969f17ffa3 (43 passed, one error in test_scenario_isolation). The synthetic ETRAC adapter exposed ECD but dropped the older ETA response key. Retain the API alias, keep ECD authoritative and repeat the regression suite.
- Next verify cutoff persistence, explicit completion evidence and material changes without changing the opening plan.

## Frozen shift and tracker checkpoints

- PASS at 6f5b31e3b0e5292a92cbfbc89b32acd724058d36 with `python -m unittest -q` (44). Restored ETA as a compatibility alias for ECD. Verified the opening assignments before capture. Separate source completion records now determine outcomes against the previous cutoff.
- PASS at b7fefe75a8d11976b881e03621cb66083b725520 with `python -m unittest -q` (44) and `FGI_REFERENCE=results/verified python check_ui.py` (14 views × 4 widths). The replay showed 31 confirmed by noon, 44 by 17:59 and 45 at the next cutoff. The earlier implementation mistakenly treated the shop order and SOI as distinct identifiers. Those results cannot validate the corrected source contract.
- Next use one Shop Order Identifier per task, retain the line number with leading zeros, rerun the workflow, and exercise duplicate, missing, late and conflicting evidence. Keep synthetic input and local reports separate.

## SOI identity 701cc1fa1509bb414139b7e94856f35ec83e422d

- PASS `python -m unittest -q` (44), `node --check web/app.js`, `ruff check *.py` and `FGI_REFERENCE=results/verified python check_ui.py` (14 views × 4 widths). Inspected desktop and mobile views using a temporary journal. Line 0205 and SOI WO-4186 identify the same job on the lead board and in the PK-613 intervention. No separate shop-order field is needed.
- Next exercise all three cutoff snapshots, including a midshift impact which keeps a task open even when absent from the next dispatch. Confirm report isolation and rejection of changed baselines.

## Adjacent-cut regressions 66051ab3609613c94590fc7f3aa9164ab1790bbf

- PASS `python -m unittest test_shift_cycle -v` (14) and both `python -m unittest -q` and `python -O -m unittest -q` (58 each). Reopening SQLite reproduces the original plan. Conflicting captures, corrupt payloads, duplicate observations, future evidence and invalid cutoffs fail. Missing or mismatched completion evidence withholds the score. Self-reports cannot change it.
- PASS `python audit_report.py results/verified/report.json --files` (21 matched paths). This audits the earlier benchmark, without remeasuring it or including the new dashboard in its timing.
- Next expose as-of ETRAC history, support day-only estimates, keep multiple blocking parts visible, and replay the same shift IDs through agent clients.

## As-of material and agent evidence 6e8b8828c7766e5168523db06b57bd6754f95280

- PASS `python -m unittest -q` (62) and `ruff check *.py`. Day-only ECDs respect the site date. A received impact does not clear another SOI for the same part, and multiple open impacts on one SOI are retained. The 10:00 estimate revision is invisible until 10:10.
- PASS `python check_acp.py` and `python check_mcp.py` with the optional SDKs. ACP returned the part, line, SOI and ECD. MCP retrieved the same identifier for the day baseline, noon tracker and night closeout. The optional MCP SDK still emitted the previously noted settings warning.
- Next exercise supply-chain history, a combined SOI and line search, provisional job details and the intrashift assistant from a browser.

## Material workflow ddb71d769db85ef89a15f27eab7929717b103be7

- PASS `FGI_REFERENCE=results/verified python check_ui.py` (14 views × 4 widths), `node --check web/app.js` and `git diff --check`. A combined SOI and line search opens a frozen assignment with a provisional material warning. The supply view shows both estimates for PK-317 and routes a PK-613 issue. The assistant uses the selected observation time on the tracker.
- Next apply the closeout to all consecutive benchmark cuts and verify the original crew and slot against rendered board cells. Keep the benchmark's sparse synthetic completions separate from the role exercise.

## Reference closeouts 32ff3dcfec495c565acad5a308a6df273c99c5c8

- PASS `python -m unittest -q` and `python -O -m unittest -q` (64 each), `ruff check *.py`, `FGI_REFERENCE=results/verified python check_ui.py`. A seven-row open delta filters to one SOI with its original crew, leading-zero line and plan identifier in the CSV. The scale view inspects 425 assignments and eight observed protected completions for the prior shift at the late cut.
- PASS `python audit_closures.py results/verified > results/checked.json && cmp results/checked.json evidence/closures.json` with all six pairs. The independent check reads original HTML cells and raw event shards. At the busy cut 24 of 425 matched the prior plan. Another 448 completions were outside it. Sparse reference observations measure refresh behavior only. Reconciliation is additional offline analysis.
- The private synthetic preview returned a matching frozen plan ID on the noon tracker and night close. Next enforce assignment experience as a secondary preference with immutable job timings, explicit roster teams and certifications, and add organization and date views for phones.

## Schedule-first crew preference 491d6dac306e51085fae8c40a3a12855e566c4b6

- PASS `python -m unittest -q` (70), `python -m unittest test_experience -v` (6), `ruff check *.py`. An original schedule with 89 minutes of margin selects the most exposed eligible mechanic. At the 90-minute boundary it favors fewer touches. Missing history or unknown float does not imply zero experience or training capacity. Wrong team, off-shift, absent or expired certification, external duty, hours, pins and changed job slots are independently rejected.
- Next populate the synthetic directory, preserve BEMSID and organizational position on each frozen crew, pool performance by position and date, and measure the additional work on the 50k reference. Existing databases remain immutable. Use a new database for the revised fixture.

## Labor and management projections 4bad51fe19e23c20471e53821b4149edc762e560

- PASS `python -m unittest -q` and `python -O -m unittest -q` (75 each), `ruff check *.py` and `python audit_closures.py results/verified`. Adding frozen assignment identifiers and reporting dimensions changed the plan hashes. All six outcomes and underlying board hashes match the previous audit. The original day fixture changes 8 of 52 crews before freezing. A separate solve without the preference has identical task times, blockage, releases and penalties.
- This first reporting pass credited the two-shift fixture by start date. The clarified third-shift rule supersedes that convention. Next ensure the 22:00 start is credited to the following local calendar date while retaining physical cutoff scope.
- PASS optional 3,000-job smoke test `python benchmark.py --out results/crew-smoke --experience --jobs 3000` with all 21 paths during preparation of the next benchmark checkpoint. Next time the 50k version, using the unchanged reference clock for comparison.

## Directory and benchmark startup

- PASS at 4bad51fe19e23c20471e53821b4149edc762e560 using `python -m unittest -q` and `python -O -m unittest -q` (75 each). Confirmed SOI-specific posted transaction counts and position, MBU and full-site totals. The earlier two-shift date assumptions are retained in that revision for comparison.
- PASS at bd9561f85c9440f8a60e5548448e6c4444ee614a using `python benchmark.py --out results/crew-smoke --experience --jobs 3000` (21 paths). Started `python benchmark.py --out results/crew-verified --experience` on the original matched synthetic benchmark clock. The new role calendar is independent.
- Next exercise physical 06:00, 14:00 and 22:00 role cutoffs and assign third shift to the next local reporting date. Preserve the prior checks for assignment identity, exposure and schedule integrity.

## Third-shift trial 0d402e9bf862d414a33b6f660794e3e7ae4dcef6

- PASS `python -m unittest test_credit -v` for Sunday to Monday, Wednesday to Thursday, month, leap year and year boundaries, morning/evening cutoffs, local daylight transitions and separation of 744 eligibility from credit dates.
- FAIL `python -m unittest -q` (76 of 77 passed). The original 12-hour fixture expected eight crew changes. The 8-hour grid produced six. The dependent window on WO-4126 moved 240 minutes closer when the second shift began at 14:00. Its free margin changed from 315 to 75 minutes, so moving a three-touch mechanic off that critical job to give a zero-touch mechanic practice would be wrong.
- Next retain the exact old 12-hour control and add the stricter 8-hour check for six changes and no displacement of that critical assignment. No scheduling or eligibility rule should change to obtain the old count.

## Eight-hour role exercise ce6bfac926790469199f301737790a8cb79cb85c

- PASS `python -m unittest -q` (78). The 12-hour reference still changes eight crews on its small control. The 8-hour role model changes six, with every task slot held fixed. WO-4126 keeps the three-touch assignment at 75 minutes of margin. Prior credit tests continue to pass.
- Next make the reporting date and physical window visible on the phone, expose the frozen mechanic directory and verify all management scopes and shift filters.

## Completed 50k staffing run bd9561f85c9440f8a60e5548448e6c4444ee614a

- PASS `python benchmark.py --out results/crew-verified --experience`, `python audit_report.py results/crew-verified/report.json --files`, `python audit_crews.py results/verified results/crew-verified > results/crewchecked.json`, `python audit_closures.py results/crew-verified > results/cutchecked.json`. Use the original matched control in `results/verified`. Compare outputs to `evidence/crew-{reference,comparison,closures}.json` respectively, allowing new timings on rerun. Rechecked with the mobile build.
- All 21 paths matched. Across the seven cuts the preference changed 57, 57, 45, 45, 45, 45, 45 crew assignments with zero task slot, protected assignment, aircraft finish or penalty changes. Worst ordinary board 14.2893 s and forecast 15.4212 s including the separately tested in-cycle fallback paths. This measures local synthetic inputs to full verified board reopening. The original two-shift benchmark clock stays fixed for the control comparison. The mobile exercise uses three shifts.
- Next verify the complete touch and performance journeys and document the separate scenarios, scoring rule and applicability limits.

## Phone workspace 58717e19f0aed43afe8ab43e03a3d9dad69ce6cb

- PASS `FGI_REFERENCE=results/verified python check_ui.py` (14 original views × 4 widths), `node --check web/app.js`, `node --check web/management.js`, `git diff --check`. The private role exercise uses a separate database so the previous fixture's immutable baselines remain intact. Confirmed a shared plan ID in the 06:00 tracker and the 14:00 closure on the new listener.
- Next exercise touch navigation and date filters across browser engines, with a client time zone different from the site's. Include the credited night in the CSV and validate both management scopes and clock details.

## Touch checks 307e3997209c51bcaf130d12e973d4cdb6cda466

- PASS `FGI_REFERENCE=results/verified python check_ui.py` (16 views × 7 widths from 320 to 1440 px). PASS `ENGINES=chromium python check_mobile.py` and `ENGINES=firefox python check_mobile.py` at 320 and 390 px. The browser was set to Los Angeles, the synthetic site to UTC. The Mar 18 CSV included shift 3 starting Mar 17 at 22:00 and shifts 1 and 2 on Mar 18. Three plan IDs and 9,405 verified person-minutes matched.
- FAIL `ENGINES=webkit python check_mobile.py` at startup. Playwright reported missing shared libraries on the host. An isolated headless runtime with the missing text libraries started the process but the first browser page also required GLES. No application assertions ran on those attempts.
- Next try an isolated headless WebKit runtime with its graphics library and exercise a separate three-shift scale benchmark with staff rotating at the shift boundary. Keep the original matched 12-hour control unchanged.

## Third mobile engine 1ff20db19427fb12cbd09a0ab09f6f1beceabef5

- PASS `ENGINES=webkit python check_mobile.py` with Playwright WebKit 26.5 and its WPE headless libraries available via the optional WEBKIT executable override. Both 390 and 320 pixels passed the same assertions as Chromium and Firefox. On a supported host install the official WebKit runtime with its documented dependencies. No checks on physical devices.
- Next measure both controls for the three-shift calendar. Compare all task times and outputs, verify first and third assignments cannot use each other's shift roster, and independently recompute each credit date.

## Three-shift scale harness ebdb8f02c9df3a39e9548225edbec07d38544b23

- PASS `python -m unittest -q` (79), `ruff check *.py`. The new negative cases reject a 22:00 assignment to the earlier shift's mechanic and a rendered board with a wrong credit date, shift number or end. The 3,000-job trial during this build passed all paths with `python benchmark.py --three-shift --experience --jobs 3000 --out results/night-smoke`.
- Started `python benchmark.py --three-shift --out results/rotation-control` followed by `python benchmark.py --three-shift --experience --out results/rotation-crew`. Each cycle uses three disjoint duty rosters, 480-minute physical cuts, protected work across scenes and no daily completion cap. The original 720-minute flag-free control remains available.
- Next validate all 42 paths, re-open the saved boards and compare exact crew, slot, coverage and penalty outcomes. Carry this rotation through the role exercise too.

## Distinct role rosters 89ae7bef9e1705311822e811719ae6c006291011

- PASS `python -m unittest -q`, `python -O -m unittest -q` (81 each), `python -m unittest test_management -q` and `ruff check *.py`. All three teams of 24 simulated staff have disjoint identifiers, and the next first shift reuses the first roster. An off-shift nine-touch candidate cannot displace an eligible six-touch candidate on WO-4120. A same-count correction to underlying labor evidence produces an archive conflict on replay. As-of drilldowns keep their original evidence.
- Next test the duty filter on mobile, link to a selected historical date directly and export original crew IDs and the credited date on reconciliations. Keep pre-rotation databases separate.

## Phone and export evidence ba1f2f7c9fc79fcd0b27e4b14931d519abc31964

- PASS `FGI_REFERENCE=results/verified python check_ui.py` (16 views × 7 widths), `ENGINES=chromium,webkit,firefox python check_mobile.py` (6 touch runs) using the installed browser executables and `node --check web/app.js && node --check web/management.js`. A bookmarked daily report reloads with 109 of 125 SOIs. Original closeout exports include BEMSID, frozen organization, credit date and shift. An off-shift worker with nine touches appears only when the phone directory includes the appropriate duty roster.
- Verified the feature branch head and new listener with 72 synthetic staff, 24 currently rostered. The two planning cutoffs agree on the prior frozen plan ID.
- Next bind the same date, organization and observation scopes to read-only integration clients and identify incomplete credit days.

## Integration trial 3e17a1cda2cd5d122ac88b04b18c2b6f93da9501

- PASS `python -m unittest -q` (84), `ruff check *.py` and `python check_acp.py` with the optional SDK. Day coverage and per-position summaries, third-shift attribution, scoped provisional priorities, credited shift lookups and exact SOI history were checked.
- FAIL `python check_mcp.py` on the new structured client assertion. Discovery worked and the original text responses passed. The SDK provided no structured object for a bare dictionary return type. The test failed before checking the mechanic history and score objects.
- Next declare the response object type explicitly on all six read-only tools and re-run both clients, preserving the text and structured checks.

## Structured client check 255664db74561f657ff57d377f888d2e76d07806

- PASS `python check_mcp.py` with mcp 1.29.0 and `python check_acp.py` with the optional Agent Communication Protocol SDK. Read-only discovery now identifies 6 MCP tools, 2 resources and 3 templates. Confirmed structured responses for assigned crew, the off-shift history, scoped intervention list and a full credited day of closed shifts. The text checks for the graph and both source lookups also passed.
- Next verify the scale evidence links and make incomplete credit periods obvious on the phone.

## Three-shift 50k results ebdb8f02c9df3a39e9548225edbec07d38544b23

- PASS `python benchmark.py --three-shift --out results/rotation-control && python audit_report.py results/rotation-control/report.json --files`, then `python benchmark.py --three-shift --experience --out results/rotation-crew && python audit_report.py results/rotation-crew/report.json --files`. PASS `python audit_crews.py results/rotation-control results/rotation-crew > results/rotation-comparison.json` and `python audit_closures.py results/rotation-crew > results/rotation-closures.json`. Compare with `evidence/rotation-*.json`. Timings vary across runs. Other local testing overlapped portions of these trials.
- All 42 paths passed. Each active shift uses a distinct roster with 146 mechanics and 12 inspectors. At the initial cut 50,000 jobs were placed, all 30 aircraft had modeled release dates, and the selected order cost 4,828,185 versus 6,130,275 units. The initial peak was 1,157 jobs per credit date. Incomplete cuts retain unknown fleet totals. Both fallback paths include the original failed attempt.
- On 71,265 synthetic labor-clock entries, crew selection changed 76 assignments for the initial and quiet cuts and 81 on each remaining cut. No task time, protected assignment, finish or penalty changed. All 365 entries on each of six prior boards reconciled to raw observations. Third shift at 22:00 Jan 1 was credited to Jan 2. Worst ordinary boards were 15.3267 s for the control and 22.6768 s with experience. The latter forecast took 26.6640 s. See RESULTS.md for the distinct initial, recovery and in-cycle timings.
- Next verify the received evidence on the scale view and preserve the original control browser gates.

## Evidence checks 4a70ddd3e1e17819c06b2c2f55fe797862e9b67e

- PASS `python -m unittest test_rotations -q`, `ruff check *.py` and `git diff --check`. Reject incorrect credit date, shift or physical opening even if all three matched paths have the same defect. Independently verify the protected paths and the six adjacent credit windows in the checked-in 50k receipts.
- Next filter the overview and dispatch together, show provisional attention beside closed performance and ensure the scale viewer can read both the legacy and rotation runs.

## Scoped dashboard a3e1399373a0c5ef9ebfe21cc2e2e00df3ff3236

- PASS `FGI_REFERENCE=results/rotation-crew python check_ui.py` (16 views × 7 widths) and `ENGINES=chromium,webkit,firefox python check_mobile.py` (6 phone journeys). A second-shift opening at 14:00 and third at 22:00 use their correct credited dates in the scale viewer. The closeout has all 365 assignments and the original 33,210 person-minutes. The old control still requires 425 and 38,610.
- Assembly on the role exercise shows 30 assignments, 10 blocked jobs and 3 part stops. Dispatch carries the same filter. One closed shift on Mar 18 is explicitly labeled as partial until the next two cutoffs. The complete day still exports 3/3.
- Next guard against trade names masking missing team data. Then extend timing through both full desktop and phone rendering.

## Roster integrity 19dd69b7a4771af66cd1122bf3dc74b997ec479e

- PASS `python -m unittest -q` (87) and `ruff check *.py`. In the named staffing model a matching trade no longer substitutes for missing team membership or BEMSID. The anonymous pool control remains explicit. Even an independently feasible change to a future crew now fails the assignment preference comparison.
- Next time the complete board in clean desktop and mobile browser contexts and reject an incomplete display. Recheck all previous 50k output hashes.

## Browser readiness 77efe79b10a23ae0b0924b7e93754daa2431bfe6

- PASS `python -m unittest test_benchmark -q` (9), including injected desktop truncation, reversed phone order and an earlier cutoff. PASS `python check_readiness.py --out results/render-trial --jobs 3000` and `python check_readiness.py --out results/render-verified` (21 paths each). PASS `python audit_report.py results/render-verified/report.json --files`. Save the 50,000-job receipt as `evidence/render-verified.json`.
- PASS `python audit_crews.py results/rotation-control results/render-verified > results/render-comparison.json && cmp results/render-comparison.json evidence/rotation-comparison.json` and `python audit_closures.py results/render-verified > results/render-closures.json && cmp results/render-closures.json evidence/rotation-closures.json`. All earlier staffed results, including board and forecast hashes, match on every path.
- The slowest ordinary file, desktop, phone and forecast cumulative times were 18.2258, 19.4300, 20.4922 and 21.9438 seconds. This includes local HTTP, checks of all 365 jobs in both browser layouts and phone scrolling to the final crew. The injected fallback took at most 15.5341 seconds through both displays. One observation per cell on a local synthetic source is insufficient for any production guarantee.
- Next reject damaged display receipts in the regression suite and link to the complete board from the filtered scale view.

## Rendered evidence c0d1bea9b217f59c00660530af2a371f34b35df3

- PASS `python -m unittest test_rotations test_benchmark -q` (12) and `ruff check *.py`. A truncated row count, wrong phone dimensions or incorrect timing on all three refresh paths fails the audit even if the paths match.
- Next exercise the complete-board link from a single-job search, reproduce the legacy control in the browser and inspect the explicit in-cycle fallback indicator.

## Complete lead board baf5c7cc468e62f6c5382c84141c722df046ecfe

- PASS `FGI_REFERENCE=results/render-verified python check_ui.py` and `FGI_REFERENCE=results/verified python check_ui.py`. Each checked 16 views at seven widths. A search narrowed to one matching SOI opened the complete, independently revalidated board with all 365 or 425 assignments. Verified the rendered timing columns on the new run, the file-only label on the original control and both fallback markers.
- PASS `python -m unittest test_workspace -q` (9), `node --check web/app.js` and `ruff check *.py`. No unattached board can be returned. Updated the 33-group crosswalk, the scale tables and the synthetic source contract.
- Next carry a mechanic's report forward even if the original job closes. Preserve the original context, reject stale replies and keep future review events off earlier shifts.

## Review continuity trial a36330498b639b14e937e1042fc401378a2418ae

- FAIL `python -m unittest test_workspace.WorkspaceTest.test_review_follows_closed_job_without_backdating -q`. The second shift saw zero reviews instead of one after the SOI left the open census. The journal filtered by just the current revision.
- Next retain the original plan, duration, parents and reporting organization with the review and restrict reads to the selected archive prefix. Keep the dispatch handoff log shift-specific. Reconcile through third shift and the next first shift.

## Cross-shift review 3ed7ced98b9f644883747427889df405f9698e23

- PASS `python -m unittest -q` (90) and `FGI_REFERENCE=results/render-verified python check_ui.py`. Completed SOI WO-4103 retains its predecessor evidence. Replies through night shift carry the next day's credit. Returning to an earlier shift hides later replies and rejects stale updates. The browser carried a supply-chain exception and an industrial engineering duration variance of +15 min forward.
- PASS serving `python workspace.py --reference results/render-verified`, matching the downloaded `/api/v1/reference/board?scene=quiet` byte for byte against `results/render-verified/quiet/full/lead.html`. Its 365 rows were credited to third shift Jan 2. The Sunday and Wednesday 22:00 calendar responses, 24 of 72 rostered mechanics, midday tracker and daily rollup also passed.
- Next expose a verified sensitivity analysis for missing a specific dispatch SOI. Pin every unaffected lead assignment. Withhold unknown totals.

## Missed-job sensitivity be37b2b8ba7cc38f0e4760fc819e95c1de67372f

- PASS `python -m unittest test_sensitivity -q` (5), `ruff check *.py`, `python check_mcp.py` and `python check_acp.py`. For the role exercise, all 138 lead SOIs across the four cuts received a protected flag or a separately verified missed-shift scenario. Preserved all unaffected shift bookings. A protected successor prevents simulating a miss of its parent.
- WO-4120 at opening affects three assignments. Its scenario pins 49 unaffected assignments and increases AC-202's penalty by 3,360 units for 480 extra minutes. The fleet change remains unknown. A different scenario in which both aircraft are fully priced checks that improvements elsewhere count too. An altered baseline and a mismatched recovery are both rejected.
- Next test the phone priority list, ensuring completed jobs stay out of the intervention view and the original plan remains inspectable.

## Mobile miss drilldown 946c0af06a492299834f6135c9e0570a922dd05d

- PASS `ENGINES=chromium,webkit,firefox python check_mobile.py` (6 journeys at 320 and 390 CSS pixels). The noon list omits confirmed WO-4120. Opening the top remaining assignment WO-4126 shows a 165-minute later forecast and +1,155 units on AC-202 with the whole-fleet change unknown. The tracker still shows WO-4186 and its ETRAC intervention. Original duty, exposure, coverage, export and credit tests still pass.
- Next rotate the order of the three matched refresh paths in two additional 50,000-job browser runs. Compare each measured position and require all non-timing evidence to remain identical.

## Series safeguards 77fd5f052bd5631ef6a15033a874e9ad8ebab45b

- PASS `python -m unittest test_series -q` (3), `ruff check *.py` and `git diff --check`. Unit fixtures permute the first report to check sample counts and reject duplicate run order and inconsistent evidence. These fixtures supply no new measurements.
- Started `python check_readiness.py --out results/render-1 --order-offset 1` followed by `python check_readiness.py --out results/render-2 --order-offset 2` at b9cb41f34103817bc5ec85d611e3538485a9fd3f. Recheck each path and the full series when complete.
- Next check Sunday and Wednesday 22:00 from bookmarked mobile scorecards and distinguish the opening minute from the provisional noon view.

## Linked-shift trial d66b3d5e5b966dbc7cc0fb37fab4847f2674d242

- PASS `python -m unittest test_management.ManagementTest.test_sunday_and_wednesday_rollups_use_following_credit_day -q`. The Monday and Thursday shifts earned 21 and 22 of 28 jobs in the historical replay. Both were excluded from the previous day across all groupings.
- FAIL `ENGINES=chromium,webkit,firefox python check_mobile.py` on WebKit at 320 px after both Chromium widths and WebKit at 390 px passed. The shift-type control needed 144 px in a 129 px field. The scorecard filter panel measured 296 px in a 294 px box. The test stopped before Firefox.
- e0fe6bb2b6161efef029aab9126bd3c8ac259ee2 also added the archived three-shift view and original control switch. PASS `node --check web/app.js` and `ruff check *.py`. Next give narrow filters a full row, keep the existing overflow assertion and rerun all three engines plus the default workspace.

## Weekday credit on mobile d1f1106b7688f137427e0b346396f2b62a37ec10

- PASS `ENGINES=chromium,webkit,firefox python check_mobile.py`. All six journeys passed the existing document and panel width checks. Verified the Sunday 22:00 and Wednesday 22:00 scorecards on phones configured for a different local time zone. Verified the 22:00 third-shift opening on reload, the protected-work escalation, the opening WO-4120 case and the unconfirmed WO-4126 case.
- Added a walkthrough, reproducible screenshot option, command sets for both calendars and staffing comparisons, and the closed and provisional performance boundaries.
- Next check the unattached three-shift summary, capture the role exercise and confirm the matched order replicates.

## Reproducible role views 40c46b9dd654239fbaf47e5ac5a02448ea013ecd

- PASS `FGI_SCREENSHOTS=results/screens python check_ui.py`. Checked the default three-shift summary, switched to the 12-hour control and back, and exercised all 16 layouts across seven widths. The four screenshots in the README are direct Chromium captures of this temporary synthetic exercise.
- PASS `python audit_report.py results/render-1/report.json --files` for the first order rotation at b9cb41f34103817bc5ec85d611e3538485a9fd3f. The highest observed board time was 32.9601 seconds on an ordinary fallback. Other local browser work overlapped this run. The second rotation is in progress.
- Next confirm equality across all three sets of 21 paths. Document the distribution including the slowest ordinary fallback, initial builds and exceptional recoveries.

## Three measured order rotations

- PASS at 77efe79b10a23ae0b0924b7e93754daa2431bfe6 for `python check_readiness.py --out results/render-verified` and at b9cb41f34103817bc5ec85d611e3538485a9fd3f for `python check_readiness.py --out results/render-1 --order-offset 1` and `python check_readiness.py --out results/render-2 --order-offset 2`. No path was discarded.
- PASS using the series auditor introduced at 77fd5f052bd5631ef6a15033a874e9ad8ebab45b with `python audit_series.py results/render-verified/report.json results/render-1/report.json results/render-2/report.json --files > results/render-series.json`. All 63 paths matched the corresponding source and result evidence. Each scenario and method ran in all three positions. See [measurements](RESULTS.md).
- All 45 ordinary paths rendered and checked all 365 assignments on desktop and phone. Median 15.2420 s, worst 32.9601 s, worst verified forecast 35.4572 s. The six in-cycle fallbacks count toward these figures. The nine initial builds and nine exceptional recoveries are reported separately. Local replay excludes any live system or physical device delay.
- Next test the typed API and timed delivery through the actual workspace navigation on a fresh database.

## Typed API f17c4dfa432c079b0d54986a8ac0f80a592ab1fa

- PASS `python -m unittest test_contracts -q` (3), `python check_contracts.py` (133 responses) and `FGI_REFERENCE=results/render-verified python check_contracts.py` (134). Both optional runs rejected the empty crew and customer cost disclosure fixtures. Validated 28 operations and 25 schema components using jsonschema 4.26.0. No live system is connected.
- Next validate the MCP source manifest against the same frozen plan and test desktop and phone delivery.

## Application traversal 333bf052270dc64e868307b8c61bb8231e871753

- PASS `python -c 'from check_delivery import inspect, Path; inspect(Path("results/render-verified"),lambda:0)'` on the saved three-shift files. This was an untimed navigation check. Each layout checked the full 52-SOI roster and CSV, tracker, priorities, supply, closed score and every cell of seven 365-assignment lead boards.
- Started `python check_delivery.py --out results/complete-delivery` at the same revision. Next audit the additional wall clock from source generation through the last application check, independently of the ordinary cycle results.

## Reproduce reported statistics e5882126ae1f4baff818396e56a690166b551d15

- PASS `python -m unittest test_series -q` (4), `python audit_series.py evidence/render-verified.json evidence/render-1.json evidence/render-2.json | cmp - evidence/render-series.json` and `git diff --check`. The regression uses all three real browser reports and the stored distribution.
- Added source verification instructions and stronger MCP assertions for the opening, labor, materials, plan and reporting day. Next exercise the SDKs, then check the separate batch receipt and reject corrupt delivery evidence.

## Protocol evidence 8b6cd4248c1036496eed45d9f85c85d1da040c68

- PASS `python check_mcp.py` and `python check_acp.py` using their separate SDK environments. All six MCP tools, two resources and three templates were available. The source manifest matched the frozen plan, credit, opening, materials and labor. ACP handled discovery and synchronous graph queries.
- Added an independent receipt checker and corruption fixtures for the cold traversal. Next run `python -m unittest test_delivery -q`, validate the measured receipt with its actual files, then publish both receipts and compare with the earlier trials.

## Application audit controls aede9c86be786c746d2498f4cbf31ad1fecf7bff

- PASS `python -m unittest test_delivery -q` (4) and `ruff check *.py`. Rejected a truncated phone board, wrong cell hash, two identically corrupted exports, partial path set, early completion, clock reversal, invalid or excessive end time and missing success flag. These clock fixtures are tests only.
- PASS `python audit_report.py results/complete-delivery/report.json --files` on all 21 paths being checked in the fresh application run. The worst ordinary board was 17.9627 seconds. Both cache failures incurred a full rebuild. No client completion claim until the last phone check.
- Next test the exact 900 s bound and the two possible clock starts, then compare the actual traversal receipt to every delivered board.

## Fresh delivery run 333bf052270dc64e868307b8c61bb8231e871753

- PASS `python check_delivery.py --out results/complete-delivery` on a new directory. Elapsed times were 360.3714 s through the 21 paths, 419.7669 s through the last desktop board, 476.2084 s through both clients and 476.5547 s including cleanup. The slowest ordinary board took 17.9627 s. Forecast maximum was 19.0716 s for ordinary cycles. Earlier matched trials remain separate. Some local test work overlapped this batch.
- PASS `python audit_delivery.py results/complete-delivery/report.json results/complete-delivery/delivery.json --files` at 509143880868a8ef265b4c4c545f7001a864c446. All 45,990 cells matched on 14 application boards. The 52-SOI role exports matched their independent reconstruction on both devices. In the browser run, assertions also checked the frozen plan, an ETRAC part, the missed-job priority, tracker, closed score and the CSV. No real network or external feeds were used.
- PASS `python -m unittest test_benchmark.Pipeline.test_display_deadline_includes_wait_and_fallback -q` at 509143880868a8ef265b4c4c545f7001a864c446. Controlled clocks charge a full fallback, use the earlier of pull and cutoff, pass the exact 900.000-second display and reject 900.001 s. The separate forecast was later in all three fixtures.
- Next add a clear 15-minute result and every pull time to Scale replay. Keep unmeasured browser performance unknown for the file-only control, then exercise tablet, phone and desktop views.

## Saved delivery regression 3c7a8a354f09c2559347c0b7186fc4486772a403

- PASS `python audit_delivery.py evidence/complete-run.json evidence/complete-delivery.json`, `python -m unittest test_delivery test_benchmark -q` (15) and `ruff check *.py`. This includes comparison of the fresh run to both rotated trials, checking all non-timing evidence.
- Added the audited trial summary to `GET /api/v1/reference` and an expandable 15-minute check with cumulative input, verified file, desktop, phone and forecast times. Only fully rendered trials may show a pass. The control keeps its file and forecast timings.
- Next check all entries against the report, compare the two samples, test the narrow phone presentation and independently retest delivery on the new build.

## Trial dashboard c4b65ea6468d4a87fe7c678ad58f4ce96f8f6756

- PASS `python -m unittest -q` and `python -O -m unittest -q` (109 each), `FGI_SCREENSHOTS=results/screens python check_ui.py` (16 views at seven widths) and `ENGINES=chromium,webkit,firefox python check_mobile.py` (six touch journeys). Both checks require no readiness credit on the file control. All three engines showed the counted fallback at 320 and 390 px.
- FAIL visual inspection of the tall phone capture `results/screens/mobile-ready.png`. The fixed toolbar covered a strip of the panel when Playwright scrolled to capture an element taller than the viewport. Excluded that image from the documentation. The interactive viewport checks passed. Next make the documentation canvas tall enough, assert the whole capture is clear of the toolbar, and keep the regular narrow-screen tests at their original dimensions.
- Added a check of every displayed timing against the corresponding raw stage for every cut and path, plus explicit mobile single-line values. Next rerun the UI, phone and fresh delivery tests.

## Browser label trial 366c4c7adb113d1822feb7f3b3063e113c9e320b

- PASS `FGI_SCREENSHOTS=results/ready-screens python check_ui.py`. Both timing captures were fully within the documentation canvas, clear of the header. All 16 views at seven original viewport widths passed.
- PASS `python workspace.py --reference results/render-verified` serving the first matched trial. The API reported all 15 ordinary boards, including two in-cycle fallbacks, with maximum 20.4922 s. Rechecked the exact board bytes, Sunday and Wednesday credit boundaries, eligible staff, frozen plan, tracker and rollup.
- FAIL `ENGINES=chromium,webkit,firefox python check_mobile.py` on Firefox at 390 px after four Chromium and WebKit passes. Inspecting the three refresh rows for the fallback cut at 390 and 320 px showed one text line on all 15 cells and no overflow. The screenshot showed all labels. Firefox returned the CSS expression `attr(data-stage)` instead of a resolved quoted string for the generated label.
- Next resolve that exact token, require the text to match the column heading, measure enough visible height above each value, retain the one-line and overflow requirements and run all six again.
- Started `python check_delivery.py --out results/dashboard-delivery` at this revision with comparisons to all displayed readiness measurements enabled.

## Narrow browser evidence 7008f3c2c62d9b75452e4a78094ef289bf96c8f0

- PASS `ENGINES=firefox,chromium,webkit python check_mobile.py`. All six phone journeys passed including 15 fallback-cut values per device. Labels agree with their table headings and occupy their own space above the unbroken values. The earlier Firefox result remains in the log.
- PASS `FGI_REFERENCE=results/verified python check_ui.py` at 16 views and seven widths. The 12-hour file control correctly withholds a display verdict. The clear timing captures in RESULTS.md came from the earlier `FGI_SCREENSHOTS=results/ready-screens python check_ui.py` on the same interface.
- Added an offline source census using the original event bytes, independent of the eligibility fold, cache and planner. Next rerun its corruption and visibility cases and compare all matched trial sources and the latest complete application traversal.

## Source verification d023c2d253a29c80139b792cfbeb8e3a12c4dd3d

- PASS `python -m unittest test_pulls -q`, `python audit_pulls.py results/render-verified | cmp - evidence/source-pulls.json` and the same comparison for `render-1`, `render-2`, `complete-delivery`, `rotation-crew`, `rotation-control` and `dashboard-delivery` under `results/`. PASS `python audit_pulls.py results/verified` for the earlier 12-hour control. Rejected an altered shard and inflated reuse. A future event becoming visible invalidates otherwise unchanged data.
- PASS `FGI_REFERENCE=results/render-verified python check_ui.py`, `python check_contracts.py` (133), `FGI_REFERENCE=results/render-verified python check_contracts.py` (134), `python replay.py`, `ruff check *.py` and `node --check` on the three browser modules. All 16 views passed at seven viewport widths. Confirmed the saved source, displayed stage values and both ordinary and separate cases.

## Complete updated dashboard 366c4c7adb113d1822feb7f3b3063e113c9e320b

- PASS `python check_delivery.py --out results/dashboard-delivery` with all 21 paths. Elapsed 404.1234 s through file checks, 468.8349 s through desktop boards, 529.0513 s through both clients and 529.3499 s including teardown. All 210 cumulative timing fields, 45,990 lead board cells, both role views and all 52 dispatch records in each export passed. Other local checks overlapped this run.
- PASS `python audit_delivery.py results/dashboard-delivery/report.json results/dashboard-delivery/delivery.json --files` and `python audit_report.py results/dashboard-delivery/report.json --files`. Maximum 33.0954 s to the complete board, 38.0350 s through forecast on the full rebuild following hold removal. All 75 ordinary cycles across five runs passed including ten in-cycle fallbacks. Separate initial and recovery maxima were 18.6406 s and 20.3516 s.
- Next rerun tests in ordinary and optimized Python, check the five-run archive, and verify the remote feature branch. The evidence is local and synthetic. Live transport, source authorization and real-device performance remain outside this exercise.

## Clean checkout 651421c7f4f8a7496a0c52dc28ddfe7c4e69c125

- PASS from an empty directory populated with `git archive 651421c7f4f8a7496a0c52dc28ddfe7c4e69c125 | tar -x -C "$target"`. In that directory run `python -m unittest -q` and `python -O -m unittest -q` (114 each), then `python replay.py`. No local database, generated results or browser packages are needed to reproduce these tests.
- PASS `python audit_series.py --published | cmp - evidence/all-displays.json` and `python audit_series.py evidence/render-verified.json evidence/render-1.json evidence/render-2.json | cmp - evidence/render-series.json`. The aggregate rejected a duplicate client batch. PASS `python audit_delivery.py evidence/complete-run.json evidence/complete-delivery.json` and `python audit_delivery.py evidence/dashboard-run.json evidence/dashboard-delivery.json`. These commands check recorded evidence. Use fresh output directories with the commands in README.md to measure a new environment.
- PASS `ruff check *.py`, `node --check web/app.js`, `node --check web/management.js`, `node --check web/icons.js`, `git diff --check origin/main..HEAD` and `git diff --exit-code origin/main..HEAD -- .github`. No changes to workflow definitions or the old project. All data and costs remain synthetic.
- Next for any live readiness decision, confirm the site cutoff, penalty rules and finish milestone, resolve the unsupported cases in CONSTRAINTS.md, and repeat the complete clock with approved sources, authentication, network and representative client devices. This branch makes no production or deployment claim.

## Customer inspection baseline 4579fc065b9a36acd8b41e125bbb5d7434caf20c

- PASS `python -m unittest -q` (114) and `python replay.py`. Existing rework input represented known jobs only. No reserve, per-baseline finding ledger or final customer recheck gate was present.
- Use exact synthetic aircraft, line and SOI bindings. An explicit write-up completion releases unused estimates. Provisional observations do not revise a frozen shift. Keep operational identifiers and mapping tables outside the public exercise.
- Added the effective-time and recording-time event fold and initial lifecycle tests. Next verify its boundaries and make conditional load compete for crew capacity in the existing solver.

## CI event history b8c1688f76760c00eb613e445200da47d1f5f727

- PASS `python -m unittest test_inspection_events -v` (5). Included late corrections, duplicate delivery, cancellation, failed revalidation, reopening, zero and excess findings, per-aircraft identity and explicit closeout. The sample with 12 issues and 5 completions retained 7 actual and 18 conditional findings.
- Implemented case preparation, resource competition, separate frozen inspection appointments, an independent graph check, and a four-shift replay plus closing observation. The actual source baseline remains required for release. Synthetic opening, revalidation and final-close effort are separate.
- Next test the plan, rendering and archive against different cutoff states and invalidated gates.

## Cross-cut board trial 44fc35d16ed4033b4e8d25a2d342b50605678253

- PASS `python inspection_demo.py`. The initial 270 estimates are excluded from the shift list. The first partial cut has seven actual open tags plus 18 estimates. One unreceived part withholds the release and total. The third shift can revalidate, the following shift can close the baseline, and only the final observation retires that SOI.
- FAIL `python -m unittest test_inspection_planner -v` (5 passed, 1 failed). A loop variable supplied the last shift's plan to the third-shift board. The intended label mutation had no target in that plan. The renderer also allowed the mismatched plan and source. An earlier lint check flagged an ambiguous loop variable, fixed before this revision, and `ruff check *.py` flagged three unused imports.
- Added binding of the inspection plan to its exact cutoff and evidence revision, including serialized forecast readback. Reject a mismatched plan both before rendering and during independent verification. The separate label mutation now requires the original revalidation label before corrupting it. Removed unused imports.
- Next run all lifecycle and board tests and connect the shift exercise to a read-only mobile view.

## Cross-cut verification 952f358e1db959db71c5c4409c0e064a8483b0a3

- PASS `python -m unittest test_inspection_events test_inspection_planner test_shift_cycle test_plan test_delivery -q` (58), `python -m unittest -q` (125) and `ruff check *.py`. The mismatched cutoff and the independent appointment label mutation are both rejected.
- Added a separate reference exercise with nine generic customer inspections per aircraft and 30 estimated findings per baseline. The base 50,000 jobs remain in the input. The measured interval includes reading and reconciling the inspection source, assigning from the same crews, independently checking the result, and probing the full lead board on two screen sizes.
- Next measure all three paths at seven cuts including the forced fallback. Retain incomplete forecasts and unknown penalties explicitly.

## CI fleet trial d5f6070d1335ac8711e6c86370258bec33fe756a

- FAIL `python check_inspection_scale.py --out results/ci-scale --files` on the first busy cut with `ValueError: Baseline closed without inspection acceptance evidence`. Initial and quiet paths ran. Their six receipts are preserved in `evidence/inspection-trial.json` and are not passing evidence.
- The busy simulator had completed independent ordinary roots through 710 on the pinned aircraft, overlapping two inspection bindings. Kept the rejection and moved only the synthetic bindings to distinct baseline roots 800 through 880. A full-census scan of all seven source cuts found 270 disjoint, uncompleted, unprotected roots each.
- Next rerun the entire experiment from a fresh capture and independently verify the published artifacts.

## CI projection boundary ecf573ef51bbaac39a545288fce3666908e29b82

- Started `python check_inspection_scale.py --out results/ci-distinct --files` on this revision. Record the complete result after its independent file checks.
- Added a read-only, separately identified inspection exercise with frozen shift crews, live as-of balances, opening and revalidation appointments, previous SOI outcomes and an independently checked sensitivity run without unissued findings. Added restricted customer output and guide traversal through HTTP, MCP and synchronous ACP.
- Local precommit checks passed for the new six projection tests, 13 workspace and contract tests and 146 serialized API responses. A lint check flagged one lambda assignment in the new test. Replaced it with a named function and lint passed. Next rerun the checks on this commit and connect the phone and desktop interfaces.

## Inspection access 7957bd8aee5e4316cdcba2ba0c7b0ccb6536a867

- PASS `python -m unittest test_inspection_view test_contracts test_workspace -q` (19) and `FGI_REFERENCE=results/render-verified python check_contracts.py` (146 responses, three invalid mutations rejected). PASS `PYTHONPATH=../protocol-sdk python check_acp.py` and `PYTHONPATH=../protocol-sdk timeout 60 python check_mcp.py`. The seventh MCP tool and the guide agreed on the 7 open and 18 estimated findings and the as-of revision.
- Added the responsive Inspections view with selectable baselines, observed gates, linked actual tags, ETRAC, staffing, a cutoff sensitivity table, prior shift reconciliation and a separate restricted customer route. Manual source and staffing changes remain unavailable.
- Next verify the interactive flow with complete desktop and mobile browser checks, including all booking cells, the explicit write-up boundary, CSV, chat, access to the customer projection and layout.

## First CI browser pass 6b74be7601b11641eefed03a90cc15b272430416

- PASS `FGI_SCREENSHOTS=results/ci-web-one python check_inspections.py` on Chromium at 1440, 390 and 320 px. All four snapshots and intrashift boundaries, named crews and identifiers, newly blocked work, overrun, evidence links, CSV and customer request isolation passed. Screens showed singular nouns with plural endings for one assignment and one duty. Fixed the text and clarified that new tags enter the next plan.
- The CI exercise is an independently identified plan. It leaves the existing control room baselines intact. Next test the browser matrix and complete the external and fleet evidence checks.

## Browser matrix 189c03aef7feb10c5328245ccb40244ec53096a1

- PASS `FGI_SCREENSHOTS=results/ci-web-matrix ENGINES=chromium,webkit,firefox python check_inspections.py` (nine journeys at 1440, 390 and 320 px). The local WebKit launcher and Playwright browser directory were selected with `WEBKIT` and `PLAYWRIGHT_BROWSERS_PATH`. These are browser simulations, with no claim about physical devices.
- Added targeted regression cases for a corrected effective date, equivalent explicit inspection completion, a post-start hold, repeated public SOIs across lines, receipt and predecessor gates, and line identity without an auxiliary index. Next run them unchanged and correct any violations.

## Added boundary cases e25906f8e37aa388c28c8185a00c4100b1c1dabb

- FAIL `python -m unittest test_inspection_edges -v` (1 pass, 4 failures and 1 error). The event fold could retain an earlier completion after a known correction moved it past cutoff. An explicit inspection-complete event was unrecognized. Conditional work could consume capacity after a baseline stop. A normalized job key could obscure the public SOI, and some tags required a separate index to display their line.
- Now select the last known correction before checking effective time. Honor either explicit inspection-complete or write-up-complete. Carry the current baseline gates into conditional work and independently reconstruct them. Preserve both the namespace and the source identity through freezing and recovery. Label line, SOI and phase on lead boards and distinguish unplaced SOIs from estimates.
- A first local run of `python -m unittest test_inspection_edges test_inspection_events test_inspection_planner test_inspection_view test_shift_cycle -q` hit 14 serialization errors after attempting to combine a tuple with a list. The corrected tuple form passed all 41 without changes to any assertions. Next check all archival hashes, recompute timings with the new labels and test integrated delivery.

## Matched CI fleet ecf573ef51bbaac39a545288fce3666908e29b82 and regression e2d22c1488e8067a02d06f584beed1b19a20b581

- PASS `python check_inspection_scale.py --out results/ci-distinct --files` at ecf573ef51bbaac39a545288fce3666908e29b82. All 21 paths were fully reloaded and reconciled. The 15 ordinary display times had median 28.2979 s and maximum 53.9279 s, including both forced fallbacks. Slowest ordinary forecast 57.8556 s. Slowest cold initialization 45.9179 s and exceptional recovery 40.0239 s. `evidence/inspection-first.json` preserves this historical version with its original board labels.
- PASS `python -m unittest -q` (137) at e2d22c1488e8067a02d06f584beed1b19a20b581. This includes the corrected-date and identity regressions, unchanged control-room plan IDs and existing reference receipts.
- Next test the revised delivery path. Bind the scale exercise to the same original shift plan for browser review and score reconciliation. Time each ordinary path and separately test the complete workspace traversal.

## Scale review baseline 4ec402ced5e9f0e778983e29432cf2605fa6c3e6

- Verified the feature branch at this revision on the FGI remote. Preserved the historical inspection exercise and the previous reference samples.
- Added scale selection, appointment review, and the inspection workload in the UI and API. The timed path and later closeout use the same source confirmations, public SOIs, crew assignments, original inspection evidence and plan ID. Commitment changes include a separate inspection duty delta.
- The local edit passed `python -m unittest test_delivery test_benchmark test_inspection_edges test_inspection_planner test_contracts test_close_audit -q` (32), `node --check web/app.js` and `ruff check *.py`. The new archived sample will be added only after measurement. Next run `python check_delivery.py --inspections --out results/ci-delivery`, including control and inspection CSV verification, each displayed timing, all 14 dashboard board loads and an independent offline reread.

## Catalog and prototype delivery 678e917405775d509b774cfe48cc772b424ed5dc

- Started `python check_delivery.py --inspections --out results/ci-delivery` on this revision. The first boards included all 365 real SOIs and 30 unscored appointments. The independent verification and full application traversal remain pending.
- Added the exact source SOI catalog and connected it to the four-shift exercise. Local `python inspection_demo.py` and `python -m unittest test_inspection_catalog test_inspection_events test_inspection_edges test_inspection_planner test_inspection_view -q` passed (26 tests). Tested 27 exact matches, lookalike rejection, a single signoff on one of three lines, and invariance to source order. Added the walkthrough and the updated rule inventory.
- Next preserve this branch as the starting point for the requested fleet optimization experiments and finish the ongoing CI evidence checks separately.

## Completed CI delivery 678e917405775d509b774cfe48cc772b424ed5dc and catalog 96ecfd6a26b09792db259154fc0093c2ff654c1f

- PASS `python check_delivery.py --inspections --out results/ci-delivery` including the final independent full-file audit. 21 paths, two clients, 14 complete application boards and both sorts of exports. 759.0972 s charged serial batch. Max ordinary 28.4321 s to both verified boards and 30.2021 s to forecast. Full, delta and verified reuse agreed, including both ordinary fallbacks. No live timing claim. High changes to unlocked forecasts remain visible.
- PASS `python -m unittest test_inspection_scale -q` (4) and `python check_contracts.py` (149 serialized responses) on the local evidence addition. Reject changes to released reserve, tag counts, board identity, credit date, time and unknown penalty. Recheck locally with `python audit_delivery.py results/ci-delivery/report.json results/ci-delivery/delivery.json --files`.
- Next integrate these receipts into the fleet search branch. The control keeps its historical preference and pricing rules for reproducibility.

## Economic search baseline 96ecfd6a26b09792db259154fc0093c2ff654c1f

- Created `feature/fgi-fleet-search` in a separate worktree from the latest implementation. PASS `python -m unittest -q` (140). Pinned the original scheduler at this revision and check its pricing integrator, resource ledger, ordering, packing and selection logic by content before baseline experiments. Use identical economic inputs and hard rules for every method.
- No source fixture for the two requested totals was present. Added a synthetic reconstruction with one certified resource, six 75-minute turns and a shared fixture. Added an independent enumerator of starts and named crews, a reversal pair and coupled cases with a QA witness, a hard window, cross-aircraft precedence, a protected job and a missing part. The verifier checks every surviving complete assignment.
- Next reproduce `python fleet_oracle.py | cmp - evidence/oracle.json` and `python -m unittest test_fleet_oracle -v`. Then make the original goal clock explicit, keep revisions separate from eligibility, and implement fleet challengers. The CI delivery run started at 678e917405775d509b774cfe48cc772b424ed5dc continues in the prior worktree.

## Oracle and price clock e17baa25584f8a98a6e3adf238b1279e3536ff75

- PASS `python fleet_oracle.py | cmp - evidence/oracle.json` and `python -m unittest test_fleet_oracle -v`. Six-aircraft control 3,600, exhaustive 2,925 across 720 feasible leaves. Reversing the time-sensitive costs reverses the decision. In the held case 2,385 covers only priced aircraft and the fleet total stays unknown.
- The clock edit passed `python -m unittest test_fleet_clock test_fleet_oracle test_benchmark test_fgi_scope test_plan -q` (47). Local physical cutoffs, first scheduled goal, current admission date, explicit rebase, fixed and unconfirmed clocks, and ambiguous local minutes have separate semantics. Archived control workloads explicitly select their historical current-date basis. The new experiments use first scheduled date by default.
- Next rerun the entire suite, retain the independent inspection delivery outcome, and compare economic dispatch, bounded search and restricted exact neighborhoods against the frozen scheduler.

## Matched starting point d2d8d84441e59e4a94c754056d6aae1ab7eddcca

- PASS `python -m unittest -q` (150) before adding the four inspection evidence tests. Incorporated published CI receipts from 1b0543fbc88cc55969864b34dffb154a4109538f. Resolved the concurrent progress log append by preserving both checkpoints.
- Next repeat the offline inspection audit with the new clock defaults, and try integrated-delay ordering against the oracle.

## Economic dispatch 619262ed3a4f041ecb098425ff2d6ea209101cb3

- PASS `python audit_delivery.py ../fgi/results/ci-delivery/report.json ../fgi/results/ci-delivery/delivery.json --files`. Reread every archived CI board and forecast under the explicit control clock. The new feature branch is on the FGI remote.
- The dispatch edit passed `python -m unittest -q test_fleet_dispatch test_fleet_oracle test_fleet_clock` (15) and `ruff check fleet*.py test_fleet*.py`. No incumbent guard in these raw ranking tests. The five tiny cases match the oracle. Timeouts, cycles, failed same-class windows, lock failures and conditional CI work are covered.
- Exploratory initial-cut probe using the control CI source measured 5,661,645 frozen, 5,481,645 delay-ordered serial and 5,407,920 with critical paths. The overlapping ranking DP and flow variant failed to improve on critical here. This is a development observation without a timed publication and cannot qualify a method. Next preserve a reproducible probe, evaluate a bounded incumbent search, and separate order estimates from actual economic comparisons.

## Development recovery and bottleneck search b2774b1c46fcf36635b48190b39e43db9008d64c

- Reproduced the exploratory control probe on this revision with the new `python fleet_probe.py --control ../fgi/results/ci-delivery | cmp - evidence/fleet-control-dev.json` helper. The local source is regenerated with `python check_delivery.py --inspections --out results/ci-delivery`. All 58,640 reservations were placed. Serial delay ordering had 73,725 more units than critical-path ordering on the same sequence. The raw delay rule also missed the exact optimum by 330, 300 and 450 units on tiered development fixtures 5, 6 and 9.
- PASS `python fleet_probe.py | cmp - evidence/fleet-small-dev.json`. A restricted integer assignment with a checked dual closed those three gaps without changing reservations. Bounded search with full enumeration disabled matched the 14 proved totals, and only compared the common priced subtotal on the unknown case. This small family favors interchangeable patterns. No forecast outside a proved case is labeled optimal.
- PASS `python -m unittest test_fleet_search -q` (9) and `ruff check *.py`. Tests retain the incumbent on interruption or rejected proposals and check a forged zero price, partial display census, loss of a finish, independent brute-force assignment costs, incompatible work and price reversals. Next test the committed search and build a separate evidence-based assignment tie-break with physical slack witnesses.

## Crew evidence and physical slack 8e0cc0d9ba2b15bb77328a7833dcd7255d25949b

- PASS `python -m unittest -q` (168) and `python fleet_probe.py | cmp - evidence/fleet-small-dev.json` on the committed search. The bounded probe against the historical CI source produced 5,407,920 with 58,640 placements. Additional attempts tied or cost more. A deliberately uniform single-family crew probe had 91/361 critical targets, 0 beneficial changes and no physical development openings. This diagnostic motivates varied task evidence and an explicit case with usable, unreserved future capacity.
- An initial tool-contention test failed the activation constraint by using four distinct workers where only three are allowed. Preserved as a negative test. The valid example reuses an already activated person. PASS `python -m unittest -q test_fleet_crew test_fleet_search` (16) after correction. A 150-minute physical delay is a development opportunity at thresholds 149 and 150, critical at 151. Tests independently verify delayed bookings, including a different rotation. Synthetic thresholds have no production significance.
- Added cutoff-matched task approvals, expiry and revocation, fixed mentor positions and protected assignments. Labor touches remain available as history. The new preference makes no inference of proficiency from them. Next validate the Eastern workload, independent expected scope and mixed credentials before timing all three methods.

## Synthetic replay and unsuccessful swaps 295150fe5da37b403ca8ed4d2a7d437fe1157398

- PASS `python -m unittest -q test_fleet_intake test_benchmark` (12) on the new intake. The raw Eastern workload carries completed outside predecessors and occupied crew, date revisions, removal and active stops. At the 22:00 Jan 1 cutoff, 28 aircraft are eligible. At 06:00 Jan 2, 30 are eligible. In the heavy scene, 12 issued CI tags bring real work to exactly 30,000 baseline and 20,000 rework tasks.
- Ran `python fleet_screen.py --size 50000 --scenes initial busy removal --rounds 8`. See `evidence/fleet-first-screen.jsonl` for successful and unsuccessful proposals including time, coverage and unplaced counts. The control cost 8,470,709 on the initial cut and the best candidate cost 5,859,398. Release was 10,423,556 and 7,533,343. Busy has unknown finishes. No whole-fleet savings for it. Each extra permutation lost on all three cuts. The interchangeable group solve tied the incumbent. Identical specialist task families produced no training substitutions at saturation, although they had physical slack.
- Next compare constrained reverse ordering at the certified resources and check diverse approved task families. These screens exclude publication. The paired display benchmark and held-out cases are pending.

## Reverse priorities and independent bounds 03ac5b6806e2d14f5b0b480450a44afb8824a3b7

- PASS `python -m unittest test_fleet_bound test_fleet_dispatch test_fleet_search -q` (18) with the local ranking and bound changes. A cumulative resource relaxation computes the strongest of the per-resource rates that must still be charged in each interval. Brute force checked the integral and large-tariff knapsack bounds. The six-aircraft lower bound is 2,925. The coupled-case bound of 2,220 falls short of the proved 2,385.
- `python fleet_screen.py --size 50000 --scenes initial busy removal --rounds 0` recorded in `evidence/fleet-reverse-screen.jsonl`. Relative to the first screen, prioritizing backward reservations for scarce resources reduced the verified initial penalty to 5,628,968 and the release penalty to 7,257,418. Busy has 28 priced aircraft and a 5,855,178 subtotal. Reverse-packing every role and the extra overlap variant each lost on these three cuts.
- Next try a broader order search using cumulative bottleneck work. The first-cut bound was 5,249,794. The 7.22% difference relative to this bound is an upper limit on suboptimality. No large optimum is asserted. Timing remains diagnostic until end-to-end measurement.

## Broader ranking experiments 1a3ea12f8b6415c3c18768440bb4fda4cc2d5f99

- PASS `python -m unittest test_fleet_beam test_fleet_search -q` (11) and the raw bounds and order tests. The extended beam proposals used a 96-prefix frontier. `python fleet_screen.py --size 50000 --scenes initial busy removal --rounds 0` produced `evidence/fleet-beam-screen.jsonl`. The load-based beam cost more on all three cuts, while the duration-based beam duplicated the refined order. These negative trials remain available as optional diagnostics.
- The standalone display test passed all cell reads. Its first interaction harness then failed at file navigation because the managed browser blocks local file URLs. Retried with the existing temporary loopback board handler and the same assertions. PASS `ENGINES=chromium,webkit,firefox python check_fleet_board.py` across 1440, 390 and 320 pixels with 397 assignments, full CSV values, filters, keyboard-accessible details and guide.
- Next remove consistently losing trials from the default search portfolio, retain the optional variants, add the integrated publication timer and measure on fixed development shifts before held-out runs.

## Publication path d69a2e451e1192fba3222af23c744a2f8a3a94bd

- PASS `python -m unittest -q test_fleet_cycle test_fleet_search test_fleet_clock` (17), `python fleet_probe.py | cmp - evidence/fleet-small-dev.json` and `ruff check *.py` with the integrated timer. A partial phone display fails before dispatch or forecast is published. Invalid margins and budgets fail closed. Reran `ENGINES=chromium,webkit,firefox python check_fleet_board.py` across nine layouts, including the site-time toggle. All 396 visible rows and CSV records matched the revised synthetic policy.
- Removed the losing broad beam, full reverse packing and eight interchange rounds from the default large search. Retained them as configurable experiments. The current policy tries the frozen control, delay-based dispatch, an overlapping order DP, two scarce-resource packing strategies and compatible-pattern assignment. The task crosswalk now covers distinct specialist activities. Held-out sources vary graph structure, availability, credentials, tooling, evidence and tier costs. Neither held-out screen has run.
- Next freeze this revision and run `python fleet_benchmark.py --suite development --out results/fleet-dev`. Time each whole cycle separately from initial build and exceptional recovery. Count the failed read, full fallback, and another independent source reconstruction in every injected ordinary fallback. Reserve 120 s for verification and 45 s for publication.

## Pre-registered selection gate 9f8d2103cd3d1f901af74832a84dce349fa501b6

- Started `python fleet_benchmark.py --suite development --out results/fleet-dev`. The first nine completed paths reproduce the physical scope, tariff integration, common IDs and lead-board clocks. Cold controls cost 8,470,709, 6,235,792 and 5,628,968. Busy has a true unknown total with 28 of 30 priced. No partial benchmark is an acceptance result.
- Added independent checks for the calendar, original price anchors, coverage, prices, comparisons, timing, plan transitions and full artifact reconstruction. Added the decision script before held-out measurement. Only a strictly lower fully priced result on both development and held-out samples, no comparable full or partial regression, intact coverage, no hard-rule rejection, zero timeouts and complete displays within 900 seconds can replace the incumbent. A tie keeps the previous method.
- Next complete development, run `python audit_fleet.py results/fleet-dev/report.json --files --witnesses`, and deliberately corrupt copies of its receipts. Hold out both additional workload variations until the development checks pass.

## Development evidence 09cbed015f5ea883a406302c5ea20c170a115767

- PASS `python fleet_benchmark.py --suite development --out results/fleet-dev` at `9f8d2103cd3d1f901af74832a84dce349fa501b6`. The measured code digest is `68115f50659d81e85920a524fe4fafe85e266ed72cf6cd78a3aaba0680de26ae`. PASS `python audit_fleet.py results/fleet-dev/report.json --files --witnesses` at the checkpoint revision, including fresh full sources, independent pricing, 21 complete artifacts and 299 delayed-crew witnesses. PASS `python -m unittest test_fleet_audit test_fleet_slack_exact -q` (8), including rejection of damaged receipts and exhaustive small slack checks.
- Saved `evidence/fleet-development.json`. Mean modeled costs on five fully priced cuts were 9,770,536.4 baseline, 7,154,159.2 delay, 6,720,357.6 bounded search. Search improved five full totals and two same-coverage subtotals. Worst regression 0. Largest search gap upper limit 7.633%. Ordinary search maximum 50.20945 s including fallback. Separate forecast maximum 51.06962 s. Cold board 36.64191 s and recovery 47.72769 s. No timeouts or unmatched coverage. The replay has high forecast churn, with 48 kept, 43 changed, 2,164 removed and 2,184 added. Every protected assignment survived.
- A separate archive reader trial rejected a valid frozen source by comparing its material fingerprint with an unfingerprinted input revision. The reader now reconstructs the canonical fingerprint, checks the labor revision and compares exact serialized bytes. A development readback for late, removal, quiet and recovery passed. The reader is outside the measured path and is still under test.
- Next run `python fleet_probe.py --held-out`, then `python fleet_benchmark.py --suite heldout --offset 1 --out results/fleet-held` without policy changes. No promotion based on development alone.

## Held-out small instances ec75a43d0288c75320171f546fb097f890dcee95

- PASS `python fleet_probe.py --held-out >evidence/fleet-small-heldout.json`. The file starts with the five fixed checks, followed by twenty previously unused tier draws (210–229). On just those twenty, the frozen policy matched 0 optima with a maximum absolute gap of 2,550. Raw delay dispatch matched 8 with a worst gap of 1,470. Restricted assignment alone and bounded search with final enumeration disabled each matched 20 of 20. The comparable shared-slot structure makes assignment particularly effective here. No conclusion follows for dissimilar reservation patterns.
- The fixed unknown-finish case remains unpriced with a 2,385 subtotal and two feasible leaves. No whole-fleet gap is claimed. The six-aircraft fixture again yielded 3,600 against a proved 2,925.
- Started `python fleet_benchmark.py --suite heldout --offset 1 --out results/fleet-held`. Next audit every held-out plan and compare the second unseen source with a different first method.

## Additional development screens 50045db423e313a348d66c169d7245d1004b939a

- The independent source-and-artifact audit is still running for the first held-out workload. During that offline check two optional diagnostic screens revisited development cases only. Neither entered the registered policy or changed measured code.
- An exploratory tail summary initially failed on the one-slot aircraft because it accessed a nonexistent second end time. It was corrected to handle a single distinct endpoint. PASS `python -m unittest test_fleet_tail -q`. A conservative one-slot chain exchange saved 75 units on an eligible toy case, and protected or unlike-resource donors were rejected. `PYTHONPATH=. python experiments/last_slot.py initial busy removal` found no applicable group on the three large cuts. See `evidence/fleet-last-slot.jsonl`. This greedy search cannot prove absence of other moves.
- `PYTHONPATH=. python experiments/order_probe.py` checked 15 fully decoded additional orders using backward priorities and actual incumbent finishes. All were feasible. All cost more on the corresponding priced set, by 25,860 to 167,896 units. Busy has a subtotal only. See `evidence/fleet-order-probe.jsonl`. Do not include either step by default.
- PASS `python -m unittest -q test_contracts test_workspace test_fleet_tail test_fleet_search test_fleet_oracle test_fleet_bound test_fleet_cycle test_fleet_crew test_fleet_slack_exact test_fleet_audit` (52). During interface development a local adapter read the seven development snapshots and passed contract and Chromium interaction checks. The selected held-out archive and final UI checks are pending. Next save the held-out receipt after reconstruction and run the independent stress matrix.

## Held-out A reconstruction 223a624f5788149364576c769c320e7b5d2a8403

- PASS `python fleet_benchmark.py --suite heldout --offset 1 --out results/fleet-held` at `ec75a43d0288c75320171f546fb097f890dcee95` with the same measured code as development. PASS `python audit_fleet.py results/fleet-held/report.json --files --witnesses`, including seven fresh full sources, 21 verified dispatches, forecasts and closure series plus 298 physical slack witnesses. The audit reader was unchanged from `09cbed015f5ea883a406302c5ea20c170a115767`. Saved `evidence/fleet-heldout.json`.
- On five fully priced shifts, baseline mean 10,996,859.8, delay 8,560,207.4 and bounded search 8,233,549.6. Search reduced all five full totals and both common priced subtotals versus baseline. No coverage loss or timeout. Max gap upper limit 16.708%. Search ordinary board median 48.30807 s, max including fallback 49.76632 s, max forecast 50.74812 s. Initial board 41.41418 s. Exceptional recovery 49.0567 s. Matched release example had 17 decreases of 4,303,546 units offset by 12 increases of 1,432,847 and one unchanged aircraft.
- Search kept all protected jobs. Across six forecast transitions 48 were unchanged, 10 changed, 1,767 removed and 2,327 added. Peak credited daily work reached 1,214 with no artificial cap. Critical target hits grew from 505 to 2,072 of 2,367, development hits from 23 to 63 of 97. No changes to the measured methods after looking at these results.
- Next `python fleet_benchmark.py --suite stress --offset 2 --out results/fleet-stress`, fresh complete verification, decision reconstruction and then a matched refresh comparison.

## Held-out B and registered decision 2c4824f9d27e83ab8bfbe007bdced3a53c9abbea

- PASS `python fleet_benchmark.py --suite stress --offset 2 --out results/fleet-stress` and `python audit_fleet.py results/fleet-stress/report.json --files --witnesses`. Reconstructed all 21 paths, seven fresh sources, both displays, the assignments, verified forecasts and 293 physical opportunities. No timeouts, coverage changes, hard-rule failures or regressions. Five full means on this workload were 9,584,569.0 baseline, 6,880,964.6 delay and 6,384,215.2 search. The maximum search board was 55.60746 s, forecast 56.97904 s and forced ordinary fallback board 52.63213 s. Initial and recovery boards took 40.53171 and 47.13030 s. Original maximum gap upper limit 13.359%.
- PASS `python fleet_decision.py evidence/fleet-{development,heldout,stress}.json >evidence/fleet-decision.json`. Same measured components throughout. The registered gate selected bounded search as the **best verified plan found**. 15/15 fully priced wins vs both competitors, including 10/10 unseen. The six partial comparisons improved on exactly matched aircraft. Each method priced 591 of 609 eligible aircraft observations. No whole-fleet savings claim on incomplete cases. Mean priced cost fell from 10,117,321.73 to 7,112,707.47 (29.70%). Churn in revisable forecasts remained high. The next experiment checks refresh methods before recommending the complete path.
- Additional untimed validation on this solver revision used `PYTHONPATH=. python experiments/coupled.py` on seeds 91–98 and then `PYTHONPATH=. python experiments/coupled.py --held-out` on 1101–1124. The additional check is recorded in the same commit as these receipts. PASS `python -m unittest test_fleet_coupled -q` (2). All 18 unseen full optima and six common partial minima matched with or without search enumeration. The frozen policy also matched the full optima, missing one partial minimum by 245. These small draws often allow exhaustive control permutations.
- The independent offline bound experiment is separate from this selection. A preliminary development-only linear relaxation reduced the initial-cut gap upper limit from 7.22% to 3.42%. It is not an acceptance result. Next independently certify bounds with integer arithmetic and measure `python fleet_benchmark.py --suite heldout --matrix refresh --out results/fleet-refresh`.

## Research policy, archive and role workspace on 55971e4a70536c49e69d39d05ba038a5b374db27

- PASS `python fleet_release.py --pack results/fleet-held` then `python fleet_release.py --verify`. All 105 measured held-out files were read back byte for byte, followed by seven independently regenerated sources, 21 reconstructed schedules and all 298 development witnesses. The compact archives are public synthetic evidence. The local workspace now has an Eastern economic replay, seven full frozen boards, crew decision explanations, forecast and blocked searches, matched cost comparisons, ETRAC history and related guide answers. The separate UTC role exercise stays labeled. `fleet_plan.recommend` selects the measured research policy for normalized inputs. The release reader and UI are included with this checkpoint and are outside the benchmark code.
- PASS `python -m unittest test_fleet_release -q` (six initial tests) and `python check_contracts.py` (168 serialized responses, six rejected mutations). An early attempt to access the generated tariff checksum as an object failed because the source identifier is a digest. The reader now verifies the regenerated assumption bytes against every row. A new isolation test attempted to assign within an immutable tariff tuple. Replaced a whole list entry to exercise mutable state. PASS `python -m unittest -q test_fleet_release.ReleaseTests.test_executable_selection test_fleet_release.ReleaseTests.test_replay_responses_are_detached`. Corrupt archives and cross-cutoff substitutions were rejected.
- PASS `WIDTHS=1440,390 python check_economics.py` in Chromium. Verified cross-device board interactions, scope exclusions, price changes, crew detail, filtered forecast, ETRAC impact and withheld totals. PASS `python check_acp.py` with its optional SDK. Two sandboxed MCP stdio client launches stalled before initialization, and a direct initialization timed out. Added a client test deadline. PASS `timeout 75 python check_mcp.py` with normal local process permissions, 9 read-only tools, 2 resources and 4 templates. SDK emitted a forward-reference warning about its own lifespan setting. PASS `ruff check *.py experiments` and JavaScript syntax checks.
- `python fleet_benchmark.py --suite heldout --matrix refresh --out results/fleet-refresh` is running from the revision above. Next audit all physical results, run the independent offline bound, publish the decision table and verify fresh checkout behavior.

## Offline economic certificate on 26b1db3b029caac6e111aae0802abc943a87a44a

- PASS `python -m unittest -q test_fleet_certificate` (6) with SciPy 1.17.0 available. Checks include nine oracle cases, random signed and very large integer prices, an external full-slot booking across a shift boundary, an aircraft with no required seat in the chosen trade, unknown tariff and corrupt certificate. Exhaustive permutation tests also cover irregular job counts inside a capacity interval. The new checker, separate proposal routine and reporting commands are in this checkpoint. They do not change the timed code or registered promotion gate.
- Two development feasibility probes used the first and removal cutoffs. An initial dense formulation with monotone prices gave upper limits 3.42% and 2.93%. The sparse unrestricted proposal, with outside booking transfers accounted for, gave integer bounds 5,486,895 and 7,105,174. The exact checker tries every compressed end even if the numerical LP ignored it. No unproved numerical solver objective enters a claim. The offline model prices a relaxation and never books a job.
- Next `python fleet_quality.py --build development`, then the two unseen sources and `python fleet_quality.py` for independent verification and the complete gap table. Full source pulls and the slower price proposal will run outside the refresh measurement.

## Additional capacity ordering trials on a0c202a934f8d3fb28893319478a3a49c447ac7f

- PASS `python -m unittest -q test_fleet_packing_order` (2). This separate diagnostic restricts each aircraft to five places from its initial position and solves a one-trade capacity relaxation exactly inside that window. It tries both the optimistic calendar and a shifted one. It does not alter the registered candidate or use held-out cases for tuning.
- REJECT all 24 feasible forward schedules in `PYTHONPATH=. python experiments/packing_order.py initial busy removal >evidence/fleet-packing-order.jsonl`. Every schedule passed independent verification, preserved the priced set and cost 12,870 to 34,733 more than the economic incumbent. The busy cutoff has only a comparable subtotal. The model used for ranking cannot replace the fully scheduled cost.
- Next check the matched refresh reconstruction and the integer price certificates.

## Matched intake and final decision on 23a5f1a112a912184690bff8b0ed87e84b26d3a6

- PASS `python fleet_benchmark.py --suite heldout --matrix refresh --out results/fleet-refresh` at `55971e4a70536c49e69d39d05ba038a5b374db27`. Identical measured implementation `68115f50659d81e85920a524fe4fafe85e266ed72cf6cd78a3aaba0680de26ae` throughout the four matrices. PASS `python audit_fleet.py results/fleet-refresh/report.json --files --witnesses` including 21 reconstructed plan and board pairs and 291 opportunity witnesses. Saved the unmodified report in `evidence/fleet-refresh.json`.
- PASS `python fleet_evaluation.py >evidence/fleet-evaluation.json`, `python fleet_evaluation.py --runs results/fleet-{dev,held,stress,refresh} --markdown >FLEET_DECISION.md` and `python -m unittest -q test_fleet_decision` (5). The generated decision and tests are in this checkpoint. Full, delta and reuse matched every frozen and forecast assignment, coverage set, price and closure. Full gave the fastest median on this local workload at 50.28 s, compared with 52.82 and 53.90 s. Only five ordinary cycles per mode.
- All 60 ordinary paths across both comparisons passed, including 11 in-cycle rebuilds. Maximum board 57.87174 s and forecast 59.36181 s from the original start. The remaining 24 paths measured startup or exceptional recovery. No inference about production readiness. All protected work stayed fixed. Unprotected projections changed substantially. Adjacent observed completions were scored against the earlier frozen list.
- Next verify the separate integer certificates, recheck delivery surfaces and test the selected path from a clean checkout.

## Independent gap checks on 869dc1c2e0dd10f52e1edfe71241992725a6fbaa

- PASS `for suite in development heldout stress; do OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python fleet_quality.py --build "$suite" > "evidence/fleet-prices-$suite.json"; done` with the checker and proposal code from `a0c202a934f8d3fb28893319478a3a49c447ac7f`. PASS `python fleet_quality.py >FLEET_QUALITY.md` using only the standard library. Reconstructed all 21 sources, rederived the capacity and tariffs, evaluated every possible integer block endpoint and matched the stored certificates. The published gap limits round upward.
- On 15 fully priced snapshots the largest upper limit on relative suboptimality was 7.90%. A separate 8.26% worst limit on partial costs applies only to a matched priced set. The optimum of the original large scheduling problem remains unknown. The offline calculation does not influence cost, timing or promotion.
- PASS `python fleet_oracle.py`, `python fleet_probe.py` and `PYTHONPATH=. python experiments/coupled.py` including both scripts' `--held-out` suites against the committed fixtures. PASS `python fleet_decision.py evidence/fleet-{development,heldout,stress}.json`, `python fleet_evaluation.py` and `python fleet_evaluation.py --runs results/fleet-{dev,held,stress,refresh} --markdown` with byte-for-byte matches. The decision, timing and proof commands are in `FLEET_SEARCH.md`.
- Next complete the phone and desktop checks, exercise a new selected shift from scratch and verify clean installation.

## Economic role surfaces on 46064160f7c230d584747bbb62c1624273a80637

- PASS `OPENBLAS_NUM_THREADS=1 python -m unittest -q` (220). PASS `FGI_REFERENCE=../fgi/results/render-verified python check_contracts.py` on 174 serialized responses including eight rejected changes. This relative directory is the earlier synthetic FGI reference trial. Any reproduced role reference directory may be substituted as documented in `WORKSPACE.md`. PASS `timeout 75 python check_mcp.py` and `python check_acp.py` with the optional SDKs and normal local subprocess permissions. The fleet work filter also works through the API and MCP. PASS `ruff check *.py experiments`, `node --check` for every script in web and `python audit_series.py --published | cmp - evidence/all-displays.json`.
- FAIL the first three-engine `check_economics.py` run at WebKit 320. The open status form was 296 px inside a 294 px area. Changed its minimum column width and stacked the two labels on phones. The original overflow assertion remains intact. PASS `ENGINES=webkit WIDTHS=320,390 python check_economics.py` then `ENGINES=chromium,webkit,firefox WIDTHS=1440,390,320 python check_economics.py`. Checked details, delay exposure, protected, limited and unknown slack filters, part impact searches, both cost displays, verified boards, deep links and the guide. Saved three synthetic Chromium examples.
- PASS `FGI_REFERENCE=../fgi/results/render-verified python check_ui.py` (18 views across seven widths). PASS `for script in check_mobile.py check_inspections.py check_fleet_board.py; do ENGINES=chromium,webkit,firefox python "$script"; done`. All six mobile, nine inspection and nine standalone board layouts passed. App changes in this checkpoint have no effect on the measured board files.
- PASS `PYTHONHASHSEED=1 python fleet_plan.py --scene removal --out results/selected-one`. Full new 30-aircraft input, 409 real crew assignments and eight exact protections. Verified board at 48.37229 s, forecast at 49.10060 s. All held-out A hashes, 8,852,434 total and scope reproduced, including final staffing. The extra run is outside the decision table.
- Next verify a clean clone. Check separately whether a global search over compressed demand can improve the earlier local ordering results without reusing a held-out trial for promotion.

## Global ordering diagnostic on 4a54e92ab1c9639cca416777ac4fea8dc2eae9a7

- The selected study at the revision above is frozen for comparison, including its policy, reports and archived boards. PASS clean local clone with `OPENBLAS_NUM_THREADS=1 python -m unittest -q` (220), `python fleet_oracle.py | cmp - evidence/oracle.json`, `python fleet_decision.py evidence/fleet-{development,heldout,stress}.json | cmp - evidence/fleet-decision.json`, `python fleet_evaluation.py --markdown | cmp - FLEET_DECISION.md` and `python fleet_quality.py | cmp - FLEET_QUALITY.md`. Physical archive verification is still running there.
- Tried a separate A* search of the full permutation space on a relaxed common trade. A prefix is represented by its subset. The suffix lower bound combines the stored integer price vector with attainable start counts and minima for the residual blocks. No numerical LP value is trusted. FAIL 16 subtests in the first randomized check because an interrupted search with adversarial signed prices could report a negative bound below the known nonnegative cost floor. Enforced nonnegative inputs and retained incurred cost as a lower bound. PASS `python -m unittest -q test_fleet_priced_order test_fleet_packing_order` (4), including exhaustive checks on 28 small randomized problems, large signed prices, node limits and an eleven-place reversal. No change to a test for the fix.
- PASS `PYTHONPATH=. python experiments/priced_order.py --solve initial quiet busy late removal fallback recovery >evidence/fleet-priced-order.jsonl` with the new diagnostic in this checkpoint. All 14 forward decodes were verified and repriced. Two full development totals fell by 15,834 and 14,181. One incomplete subtotal fell by 5,694. The other four shifts kept the old plan. The first three-cut screen gave the same results at initial, busy and removal. This diagnostic consumes previously generated prices and is outside the timed comparison. It can prove only an ordering relaxation.
- The earlier three workloads have all been inspected. None will serve as unseen evidence for a new algorithm. Next compute prices inside the ordinary budget, freeze the additional method and blind fixtures, then require the same hard, coverage, timing and delivery gates before changing the selection.

## Selecting the next experiment on ebc401dd29f72dbf3b5d2ae02c2c13e12cf09463

- PASS clean clone `python fleet_release.py --verify` at `4a54e92ab1c9639cca416777ac4fea8dc2eae9a7`. Rebuilt seven inputs and verified the 105 archived files plus physical alternatives. Preserved the original measured receipts and pinned archive instructions in `evidence/first-study`. Its implementation remains in Git and is the reference for the three-method gate.
- The first floating step-size screen used no updates, direct occupancy or softened occupancy with 100–150 iterations. No updates and an aggressive step both exhausted a 12,000-node probe on initial, late and removal. Integer occupancy updates with step parameters 4, 7, 12 and 18 all reached the original price-guided relaxation optimum in 79–218 expansions on development initial, removal, busy and late. This checkpoint supplies the standalone standard-library implementation. An initial lint check found a missing `near` import after moving shared helpers. Fixed it. PASS `ruff check *.py experiments` and `python -m unittest -q test_fleet_priced_order test_fleet_packing_order` (5).
- PASS `PYTHONPATH=. python experiments/buffered.py initial busy removal >evidence/fleet-buffered.jsonl`. All 36 decodes passed independent hard checks. Adjusting scarce trade capacity in priority calculations to 70%, 80% or 120% lost every comparison. A two-slot delay in the ranking estimate lowered both full totals by 7,860 and 6,594 and the same busy subtotal by 2,769. Four slots never beat two. Keep the zero and two estimates with both roster orderings. The buffered estimate is never a lower bound. Only real fleet cost can be accepted.
- Next freeze a four-method study. Rerun all three original streams as development and replication fixtures. Reserve two new streams, `challenge_a` seed 31847 and `challenge_b` seed 90713, for untouched results. Registration requires a strict improvement in fully priced development and at least one fully priced new case, no full or partial regression, complete coverage agreement, zero timeouts and the same full desktop and phone delivery gate. Remeasure the chosen method across all three refresh paths.

## Four-method registration after 94b18432239769c40cdfd8c6a559c5c75b02c1e8

- Freeze measured implementation `1b8d158a830c626ff28f260e22fac670123d8585d6af7b3984313efedd917caf` in this checkpoint before opening any new suite. Added `capacity` after the frozen control, delay and prior bounded policy. It must reproduce all earlier trial prefixes. It prices the dominant trade from each current input using integer updates, seeks the best ordering of a one-trade relaxation with a 30,000-state expansion allowance and runs both roster variants on the resulting orders. The second, two-slot estimate can suggest changes but never certify cost. The ordinary clock still reserves 120 s for verification and 45 s for publication. No measured historical timing is reused. The first study can still be run at the pinned revision in `evidence/first-study/README.md`.
- PASS `python -m unittest -q test_fleet_capacity test_fleet_priced_order test_fleet_search` (16), `python -m unittest -q test_fleet_coupled` (2) and `ruff check *.py experiments`. PASS `python fleet_oracle.py | cmp - evidence/oracle.json`. Updated small comparisons using `python fleet_probe.py` and `PYTHONPATH=. python experiments/coupled.py` each with and without `--held-out`. Preserved original files in `evidence/first-study`. The added method matched all original exact small fully priced solutions and the same six constrained partial minima without final enumeration. Further small holdouts are `--challenge` on those two scripts.
- Next `python fleet_benchmark.py --suite development --jobs 9000 --out results/order-smoke`, a clean 50,000-job development test, replications, both challenge sets and an independently matched refresh experiment for the selected method. The new gate expects four methods. Current three-method receipts are intentionally incompatible with it until remeasured. Keep the public working branch on the previous verified version during trials.

## Four-method integration on 7d78fd883b8fd463f28f70c22b2ca75258d9b898

- PASS `python fleet_probe.py --challenge >evidence/fleet-small-challenge.json` and `PYTHONPATH=. python experiments/coupled.py --challenge >evidence/fleet-coupled-challenge.json`. On the twenty new tier draws the baseline matched none (worst gap 2,400), delay matched twelve (worst gap 765) and assignment plus both guarded searches matched all with final enumeration disabled. On the new coupled set all four methods reached all 18 full optima and 6 paired partial minima. No change in coverage or solver limit.
- PASS `python fleet_benchmark.py --suite development --jobs 9000 --out results/order-smoke`, `python audit_fleet.py results/order-smoke/report.json --files --witnesses`. Verified all 28 trajectories including 398 staffing witnesses. Archived `evidence/fleet-capacity-smoke.json`. Full means 2,261,006.8 control, 1,995,891 delay, 1,963,221.2 bounded and 1,821,034.6 capacity. The maximum ordinary board for capacity was 16.39024 s including fallback and the forecast 16.52206 s. This small integration test cannot promote a method.
- PASS `python -m unittest -q test_fleet_coupled test_fleet_order_check test_fleet_certificate test_fleet_capacity` (14) and `ruff check *.py experiments`. The independent reverse proof in this checkpoint rejects false targets and incomplete traversals. On initial, busy, late and removal development relaxations it confirmed the earlier cost ordering using 4,934, 4,237, 1,663 and 5,377 distinct backward states respectively. These diagnostic times and the optional offline price calculation are outside the decision. This checkpoint also includes pending UI and receipt tests that require the new measured reports to run.
- Next `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -u fleet_study.py --measure results/capacity-study` in a clean clone of this checkpoint. It serially runs development, the two prior workloads, both unseen sources and the matched refresh experiment. It checks all files before emitting a decision. The comparison implementation is still `1b8d158a830c626ff28f260e22fac670123d8585d6af7b3984313efedd917caf`.

## Same-plan intrashift review during the study at 4ac1d5628679dfd662b80e1e7450bd4083ab918e

- The timed run is in an isolated clone of the revision above. The measured implementation remains `1b8d158a830c626ff28f260e22fac670123d8585d6af7b3984313efedd917caf`. The first four cutoff groups passed local publication for all methods. On busy every method had the same 28 priced aircraft and 1,674 blocked SOIs. The control subtotal was 8,381,460, earlier search 5,855,178 and capacity 5,852,409. Late had 24 priced. Neither cutoff has a known fleet total. No promotion on partial evidence.
- Added Eastern intrashift, adjacent closure and one-step SOI graph views on the real archived commitments. Standard completions are only observed at the following pull. A missing posting prompts a check. The last snapshot cannot be scored. A completed external predecessor may have only a time anchor. PASS `python -m unittest -q test_contracts test_fleet_follow` (8), `ruff check *.py experiments`, `for path in web/*.js; do node --check "$path"; done`. A local read-only diagnostic also exercised the two new release tests on the 9,000-job integration output. No performance claim about real teams follows from replayed completions.
- Next finish all five matched sources and refresh, verify their actual materials, rerun `python -m unittest -q test_fleet_release` against the new archived selection and check `python check_economics.py` including the tracker and dependency drawer across mobile and desktop layouts. No browser verdict yet on these added panels.

## Matched 50,000-job development from 4ac1d5628679dfd662b80e1e7450bd4083ab918e

- PASS all 28 development paths from `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -u fleet_study.py --measure results/capacity-study`. This is the initial stage of the registered serial run. Reproduce that stage alone with `python fleet_benchmark.py --suite development --offset 0 --out results/dev-only`. PASS `python audit_fleet.py results/capacity-study/development/report.json`. Checking all five files per path and the staffing witnesses follows timing for all six suites. Evidence is copied byte for byte into `evidence/fleet-development.json`. The original study remains at `evidence/first-study`.
- Five complete mean costs in units were 9,770,536.4 control, 7,154,159.2 delay, 6,720,357.6 bounded and 6,710,227.8 capacity. Capacity improved on bounded at all seven cuts. At busy and late the matched subtotals fell by 2,769 and 9,270 respectively. Neither full cost is known. All eight protected assignments were unchanged at every cut. No limits. The slowest ordinary capacity board and forecast were 70.43506 and 71.48129 s including a forced in-cycle rebuild.
- PASS at `8176b95cb5eab03515ca5859a3964b7daa5096a1` read-only checks of the declared calendar, application test scaffolding and `python -m unittest -q test_contracts test_fleet_follow` (8). Next complete both replications and the unseen sources. Test whether an independent bound can also account for final inspection and precedence bottlenecks without changing timed economics or the promotion gate.

## Final-slot proof on development after 2943caa54aa0f65a8589f7aa1dd93ef2fd988056

- Added an offline calculation for minimum cost across fleet release orders that limits how many linked jobs and terminal inspections could fit at the end. A naive rule that always separates successive releases would overstate the cost of interleaving. The calculation allows an earlier aircraft in the same slots and charges only unavoidable excess above that aircraft's allowance. See `FLEET_SEARCH.md`. PASS `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q test_fleet_certificate test_fleet_order_check test_fleet_suffix` (13 before the extra corruption check), plus the final saved-witness rejection test and `ruff check *.py experiments`. The tests include 160 interleaved schedules over mixed roles, two release tie orders, joint seats, variable durations and exact small cases.
- A scratch diagnostic printed a valid result then failed on a trailing shell marker. Replaced that script with the reproducible development check in this checkpoint. PASS `PYTHONPATH=. python experiments/suffix.py initial` using the original timed input at `4ac1d5628679dfd662b80e1e7450bd4083ab918e`. The 5,621,108-unit plan had a basic common-trade lower bound of 5,525,196 and a stronger one of 5,552,256. The forward search used 118 expansions. The independent backward proof visited 7,174 states. The maximum relative gap rounds up to 1.25%. This confirms a tighter bound on the same physical solution. No change in timing or promotion.
- Next compute both reverse proofs at all 35 cutoffs when matched timing has ended, and independently screen whether a different physical ordering helps. Unseen cases remain reserved for the frozen method.

## First restricted integer model after d69d2dda702ccb97d5fa321010f3eb11e9c8f9de

- A development-only trial at this checkpoint tests exact time slices using SciPy 1.17.0 and its local HiGHS backend. Only one-slot moves around existing releases are allowed here. The model enforces real tool counts and eligibility by feasible crew subsets, then constructs distinct qualified names. It leaves external, protected, conditional, unknown and complex-edge assignments fixed and reserves the full worst-case transfer budget. A replacement must pass the whole physical verifier, same-coverage check and exact repricing. The solver can establish at most a restricted optimum.
- FAIL the first duty test required six 60-minute assignments across six aircraft under a 400-minute limit. Five mandatory transfers alone consume 75 minutes. The control correctly left the last job unplaced. Changed the final synthetic demand to 25 minutes so all six assignments actually exist and added an explicit assertion that none is missing. PASS `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q test_fleet_neighborhood` (5). Includes both reversal directions from the costly incumbent, six-aircraft optimum, protected assignments, joint crews, missing finishes, roster matching and expiry of the search budget.
- PASS `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/neighborhood.py initial >evidence/fleet-window-first.jsonl` on development from `4ac1d5628679dfd662b80e1e7450bd4083ab918e`. Improvement 5,820 from 5,621,108 to 5,615,288 after verification. Eight of 28 slices improved. POOR secondary behavior with 10,457 time or crew edits through completion. The separate 44.63 s research run has no input-to-display timing and is ineligible for promotion. The measured four methods remain unchanged.
- Next minimize moves at equal cost, check reproducibility, broader neighborhoods and actual benefit per second. Retain this version for replaying the first effort.

## Restrict changes on the model from ed7af8ceb1edfe0b31d86c778eac31e4d2e11e2e

- PASS `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q test_fleet_neighborhood` (5). A one-unit difference in verified penalty takes precedence over moving every flexible job in a slice. Original crews of unchanged positions are matched first. PASS `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/neighborhood.py initial` on the same development schedule with this checkpoint. The same 5,820-unit improvement now requires 321 time or crew edits instead of 10,457. The extra step took 22.97212 s.
- FAIL `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/neighborhood.py --width 30 --group 2 --seconds 20 initial` with a limit on slots 62–88 after three completed windows. Returned the original verified input at 5,621,108 with no credit for partial progress. Stored both trials in `evidence/fleet-window-{stable,pairs}.jsonl`. No extension to any ordinary readiness limit.
- Next test integer grouping of interchangeable chains and require a strictly better feasible release vector in the subproblem. Recheck the new restricted model against enumeration and the same physical cutoffs before considering further matched work.

## Grouped integer closeouts after fe9dff274fdaa45dab8428613d1136a07c057b54

- Identical disconnected paths with identical resource demands, original slots, allowed slots and internal edges can use integral counts. Sorting copies by assigned slot at each stage satisfies their cumulative precedence inequalities. Hall constraints still require enough distinct fully certified people for each combination of seats. A final matching gives identities, and the physical fleet is always checked. Additional cuts exclude non-improving cost vectors. Solver limits and the ordinary 900 s gate are unchanged.
- PASS `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/neighborhood.py initial` with the grouped solver. The 132,318 variables across 28 windows fell to 58,959. The same 5,820 units and 321 edits took 7.54175 s. PASS with `--after 5 initial` but this centered variant improved only 3,855 units. PASS the previously failing pair experiment with `--width 30 --group 2 --seconds 20 initial` and unchanged limits, gaining 11,100 units in 22.55461 s. PASS replacing initial with `busy removal`. Busy reduced the matched subtotal by 9,690 in 45.43129 s. Removal improved the full cost by 13,545 in 35.10179 s. These diagnostic times exclude original solving and publication. They ran at low priority during the separate comparison on a shared machine. See `evidence/fleet-window-{compact,compact-pairs,compact-other,centered}.jsonl`. No change to a measured plan.
- FAIL two new unit checks before adding guards for single-role mentors and invalid nonfinite limits. Added both guards and a check on the integer objective bound. PASS `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q test_fleet_neighborhood` (7) and `ruff check *.py experiments`. The new guards followed the pilot. All mentor assemblies in the pilot were already fixed because they use two roles. Regenerate these screens with this checkpoint and the development source from `4ac1d5628679dfd662b80e1e7450bd4083ab918e`.
- Next preserve the full four-method results, then register a fifth method with two additional untouched streams before judging its quality or delivery. Run new comparisons with all controls in the same timing lane and keep other substantial computation separate. Check narrower slices because the slowest paired solve took 15.58 s of the 20 s per slice.

## Four-method replication A on 4ac1d5628679dfd662b80e1e7450bd4083ab918e

- PASS `python audit_fleet.py results/capacity-study/heldout/report.json` on all 28 paths of the serial `python -u fleet_study.py --measure results/capacity-study` experiment. Complete price means were 10,996,859.8 baseline, 8,560,207.4 delay, 8,233,549.6 bounded search and 7,768,823 capacity. Capacity improved all five full totals and both matched partial subtotals versus bounded search. Every path passed the display check. The latest ordinary board arrived at 102.06844 s and the corresponding verified forecast at 103.55465 s. All methods kept the protected assignments. This is a replication with the earlier study's data.
- PASS `mkdir /tmp/fgi-pack && cp results/capacity-study/heldout/report.json /tmp/fgi-pack/fleet-heldout.json && python fleet_release.py --evidence /tmp/fgi-pack --pack results/capacity-study/heldout` with an empty destination. The seven archives in `evidence/fleet-artifacts` retain 140 hash-checked dispatch, display, crew, forecast and cycle files.
- Next complete replication B, the two held-out streams and the matched refresh experiment. Full physical reconstruction remains mandatory. The independent diagnostic neighborhood work is outside this run.

## Accessible fleet study view after aa48ba2c4bc9d93a36578fc63412aac6d2ad4970

- Added the read-only method study in the workspace, API, OpenAPI and MCP. Workload and comparison filters cannot change the selected method, plan or assignments. Economic differences reconcile to individual price increases and decreases. The API rejects unlike price or finish identities and the schema excludes simultaneous full and partial changes. Timing separates normal fallback, initial and recovery. Documentation and commands are in `WORKSPACE.md`. The measured four-method implementation still hashes to `1b8d158a830c626ff28f260e22fac670123d8585d6af7b3984313efedd917caf`.
- FAIL the API inventory expected 36 operations before counting the added study endpoint. Required exactly 37 and the previous operations plus the new economic route. PASS `python -m unittest -q test_contracts test_fleet_study_view.StudyPairs` (6), `node --check web/fleet-study.js` and `ruff check *.py experiments`. PASS a private layout-only Chromium exercise over the two completed streams at 320, 390, 768, 1024 and 1440 px with no detected horizontal overflow, including opened partial rows. It used placeholder selection and historical refresh data while the independent trials ran, gives no timing or promotion evidence and is superseded by the final `python check_study.py` below.
- Next verify the actual study with the completed measurement set, `python check_contracts.py`, `python check_mcp.py` and `ENGINES=chromium,webkit,firefox python check_study.py`. The calls intentionally require a complete audited selection before serving any decision. The new small six-aircraft turn experiment and the fifth policy remain in a separate development checkout.

## Four-method replication B on 4ac1d5628679dfd662b80e1e7450bd4083ab918e

- PASS `python audit_fleet.py results/capacity-study/stress/report.json` on 28 paths of `python -u fleet_study.py --measure results/capacity-study`. The five complete means were 9,584,569 baseline, 6,880,964.6 delay, 6,384,215.2 bounded search and 6,332,737.2 capacity. Capacity beat bounded search on four full cutoffs, tied on the overnight shift and lowered each matched subtotal. Neither partial case has a total. The slowest ordinary board took 74.76723 s including full fallback. The largest ordinary forecast time was 75.88877 s. Each plan kept all eight protected SOIs. No timeout.
- The original four methods continue from the same sealed clone. Small offline tests and a local layout check shared the workstation during these replications. Larger development timing will wait for the measured lane to finish. The first three streams reproduce the original workload families. Next evaluate both unseen four-method studies, reproduce the selected path on three input modes, then recheck every physical placement and measured file.

## Paired aircraft contribution view after d9c518a14358b5108f9f71046f7e4e2fee32ced7

- Users can now see the largest increase and decrease on each cutoff, the associated finish difference and charge on both plans, and the exact change on the other priced aircraft. A missing price never participates. PASS `python -m unittest -q test_contracts test_fleet_study_view.StudyPairs` (7), `ruff check *.py experiments` and `node --check web/fleet-study.js`. A local edit targeting the wrong quote style was rejected before writing. Corrected the selector and preserved the existing checks of shift navigation. The browser and complete API tests still need the final selection.
- In the initial Replication A plan from `4ac1d5628679dfd662b80e1e7450bd4083ab918e`, capacity versus baseline cost 510,050 more synthetic units on A15 and 666,042 less on A21. The other 26 decreased by a net 2,877,492. Total change −3,033,484. This compares two entire feasible forecasts. No claim that one move alone produces the difference.
- The separate fifth-method prototype recorded its own tests. No new measured inputs or solver changes entered the four-method comparison. Next check the two unseen reports and verify the contribution view on phone and desktop with `python check_study.py` after selection.

## Four-method first unseen workload at 4ac1d5628679dfd662b80e1e7450bd4083ab918e

- PASS all 28 measured paths and `python audit_fleet.py results/capacity-study/challenge_a/report.json` in the registered `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -u fleet_study.py --measure results/capacity-study`. To repeat just this comparison use `python fleet_benchmark.py --suite challenge_a --offset 3 --out results/first-challenge`. All protected entries held. No timeouts. The complete-case means were 10,924,306.8 baseline, 9,302,264 delay, 8,546,081.2 bounded search and 8,388,173.8 capacity search. Capacity improved on all five full cases and both comparable subtotals. Busy and late remained unknown in total. The largest ordinary board and forecast times were 82.29741 and 83.39427 s, including the deliberate in-cycle failure.
- No failed benchmark checks. Earlier small unit checks shared the workstation for parts of this timing run. Next finish challenge B, repeat the selected method with all refresh modes, reconstruct every file and recheck both comparison and dispatch dashboards. Later optional search development is in a separate checkout. No solver selection is final yet.

## Derived management summary at 8d9339baf24c4fd4fda98f9573df939ad021a566

- PASS `python -m unittest -q test_fleet_brief.HeadlineTests.test_first_study_is_still_distinct test_fleet_brief.HeadlineTests.test_reject_stale_certificate_or_artifact` and `ruff check *.py experiments`. The first-study control reproduced 29.70%, the independent 7.90% maximum gap limit and the original 60 ordinary results. Changing a price census, forecast, gap limit or clock was rejected. No failed check here.
- `python fleet_brief.py` rebuilds the current selection, timing, staffing and stability summary from matched receipts. It checks the relationship to saved price evidence. The independent proof and physical audit remain separate commands. The current main-page equality test needs the second study, including the verified refresh and price files. Next complete those checks before advancing the public branch.

## Second unseen workload and four-method comparison on 4ac1d5628679dfd662b80e1e7450bd4083ab918e

- PASS all 28 paths of challenge B in `python -u fleet_study.py --measure results/capacity-study`, reproducible separately with `python fleet_benchmark.py --suite challenge_b --offset 0 --out results/second-challenge`. PASS `python audit_fleet.py results/capacity-study/challenge_b/report.json`. Five full means were 11,361,718.8 for the baseline, 9,655,681.4 for delay, 8,844,662 for bounded search and 8,554,265.4 for capacity. The two partial subtotals improved against bounded search by 256,331 and 241,405 on the same priced identities. The second challenge's maximum ordinary board was 75.18486 s and forecast 76.33567 s. No limits.
- PASS `python fleet_decision.py evidence/fleet-{development,heldout,stress,challenge_a,challenge_b}.json | cmp - evidence/fleet-decision.json`. All 140 paths reached verified lead boards. Across 25 fully priced comparisons capacity averaged 7,550,845.44 versus 10,527,598.16 for the control, down 28.276%. Compared with bounded search it had 24 wins and one tie, including ten of ten full wins on both unseen sources together. Zero matched regressions. All ten partial comparisons were cheaper on the common priced aircraft. The worst ordinary capacity board and forecast were 102.06844 and 103.55465 s. Plan development initially met 135 of 494 preferred levels and the tie-break met 321. For critical seats the figures were 2,333 then 10,294 of 11,910.
- The registered gate selected capacity for the refresh comparison. The full physical audit, independent cost bounds, workspace checks and clean-clone checks are still pending. Next require identical results on the three refresh paths and complete those remaining checks before releasing this study branch.

## Matched refresh and 115 ordinary checks from 4ac1d5628679dfd662b80e1e7450bd4083ab918e

- PASS `python audit_fleet.py results/capacity-study/refresh/report.json`, `python fleet_evaluation.py | cmp - evidence/fleet-evaluation.json` and `python fleet_evaluation.py --markdown | cmp - FLEET_DECISION.md`. The refresh matrix can also be generated with `python fleet_benchmark.py --suite heldout --matrix refresh --refresh-method capacity --out results/refresh-only` from the measured revision. No ordinary failures across the 161 paths. All 115 ordinary runs including 22 forced fallbacks met the 900 s gate. Maximum ordinary board 102.06844 s, forecast 103.55465 s. Across the five method-comparison streams, selected initial boards took 58.29–65.22 s and separate recovery boards took 60.89–70.63 s.
- Matched full reconstruction had an ordinary median of 64.9744 s. Incremental was 68.0637 s and verified reuse 68.3138 s, with one forced failure each. Every input mode reproduced the same selected assignments, commitments, final prices and through-completion artifacts at each corresponding cutoff. The published comparison uses the recorded durations. It makes no prediction about a plant network.
- PASS `python -m unittest -q test_fleet_audit test_fleet_decision.DecisionTests.test_original_control_and_challengers_are_frozen test_fleet_study_view.StudyPairs` (11). Next finish the physical rechecks over all 161 paths and verify the resulting three files against these receipt-based outputs. Complete independent integer certificates, all UI checks and the clean-clone run. The next challenger resumed offline development after the timed lane finished.

## Four-method study views and rejected release orders

- PASS on `94f4ca955c5bffcc2fb2d6ff6019aab3592fc117` with `ENGINES=chromium,webkit,firefox WIDTHS=1440,768,390,320 python check_study.py` (12) and `ENGINES=chromium,webkit,firefox WIDTHS=1440,390,320 python check_economics.py` (9). Set `SCREENSHOTS=results/screens` for output. Inspected the narrow paired aircraft cost card, desktop comparison, complete and partial decision boards. The late shift shows 24 priced identities, three missing finishes and one missing clock. The total remains unknown. Review the complete board and the exact change in the matched subtotal separately.
- REJECTED six physical proposals on the development set. At `50d217568bc53fa75221dce438c036848bf9dd4b`, `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/suffix.py --solve initial busy removal` tried the stronger relaxation’s order with two staffing orders. Costs rose 39,143 and 8,462 on the initial forecast, 31,859 and 4,723 on busy's matching partial census, then 31,985 and 11,330 on removal. See `evidence/fleet-suffix-trials.jsonl`. Keep the proof as a lower bound only. A local shell wrapper typo impeded the first integration-test launch, corrected before any child started.
- Next check every published API surface, complete the physical reconstruction across all five streams and refresh, reproduce the price bounds and run the clean clone tests.

## Solver initialization failure and independent price checks

- FAIL at `beb7f87839ff451fb48a769334b41174c3f775d9` with the new price files and regenerated summary, `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q` (256 passed, three errors). SciPy HiGHS returned "Status 0: Not Set" on three optional neighborhood tests. Reproduced with `python -m unittest -q test_fleet_certificate.CertificateTests.test_optional_proposals_do_not_establish_their_own_validity test_fleet_neighborhood.WindowTests`. Reversing the module order passed four of four. The optional LP initialized a process-wide scheduler with the default worker count before the restricted model requested one thread.
- Fixed both interfaces on one thread. PASS four cases in each order plus `python -m unittest -q test_fleet_solver_order` launching a fresh interpreter per order. No change to the four measured methods, original receipt timestamps or independent certificate verifier. Both SciPy paths are offline experiments for this study. Full regression still required.
- PASS on the same pre-fix revision, `export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` then `for suite in development heldout stress challenge_a challenge_b; do python fleet_quality.py --build "$suite" > "evidence/fleet-prices-$suite.json"; done`. Rechecked saved witnesses with `python fleet_quality.py > FLEET_QUALITY.md`, including separate backward ordering proofs. Maximum gap limit 1.25% over 25 fully priced forecasts. On the other ten, only the same priced identities are bounded. Global optimality remains unproved.
- PASS `FGI_REFERENCE=results/render-verified python check_contracts.py` (191 responses, 11 negative), `python check_mcp.py` (12 tools, two resources and four templates) and `python check_acp.py` with the local SDKs. PASS `FGI_REFERENCE=results/render-verified python check_ui.py` on the separate role fixture (18 views across seven widths). With `ENGINES=chromium,webkit,firefox`, PASS `python check_mobile.py` (6), `python check_inspections.py` (9) and `python check_fleet_board.py` (9). The prior reference folder came from the synthetic FGI role exercise. Next repeat all Python tests and check a standalone plan before the clean-clone verification.

## Whole-suite rerun and separate plan delivery at 6a0de7b490ec4703d4b8e775947606173a3a6f90

- PASS `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q` (260) after aligning the optional HiGHS interfaces. PASS `ruff check *.py experiments`. The earlier three errors are retained above.
- PASS `PYTHONHASHSEED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python fleet_plan.py --scene removal --out results/cap-selected`. A separate full pull reproduced the stored input, 411-SOI board, staffing witness, frozen plan and forecast for Replication A. All 30 priced at 8,361,345 total, with eight locked commitments. Board 96.62842 s and forecast 97.28362 s under shared CPU load. This additional check has no weight in the matched timing table.
- Next complete the separate clean-checkout test, every published file reconstruction, and all 161 physical rechecks from the measured revision before releasing this study. No deployments or workflow edits.

## Clean-checkout confirmation of the four-method package

- PASS at `6a0de7b490ec4703d4b8e775947606173a3a6f90` using `git clone --local --no-hardlinks --branch feature/fgi-fleet-search . ../fgi-verify-cap-6a0de7b` and `cd ../fgi-verify-cap-6a0de7b`. With `export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=2431`, `python -m unittest -q` passed all 260 tests. `python fleet_evaluation.py --markdown | cmp - FLEET_DECISION.md` and `python fleet_evaluation.py | cmp - evidence/fleet-evaluation.json` agreed byte for byte. `python fleet_release.py --verify` rechecked all 140 saved artifacts, `python fleet_quality.py | cmp - FLEET_QUALITY.md` reproduced the price proofs, and `git status --porcelain` was empty.
- Next reconcile the independently reconstructed physical study against this checkout before publication. Further algorithm development remains separate.

## Four-method physical verification complete

- PASS all 161 paths with the measured revision `4ac1d5628679dfd662b80e1e7450bd4083ab918e`. From a clean checkout run `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -u fleet_study.py --measure results/capacity-study` with Playwright and local Chromium. The full serial experiment including a second physical reconstruction of every path and all training witnesses took 12,998.2 s. All 42 groups reconstructed. The per-cycle maximum over 115 ordinary boards was 102.06844 s, including 22 fallback paths. Maximum separate forecast time was 103.55465 s. The selected method was capacity search, labeled best verified plan found. The timings are synthetic.
- PASS on `5408898ac5b8a6f7c1df5ffa140b2a49af74a52c` with `for s in development heldout stress challenge_a challenge_b refresh; do cmp "results/capacity-study/$s/report.json" "evidence/fleet-$s.json"; done`, `cmp results/capacity-study/fleet-decision.json evidence/fleet-decision.json`, `cmp results/capacity-study/fleet-evaluation.json evidence/fleet-evaluation.json`, `cmp results/capacity-study/FLEET_DECISION.md FLEET_DECISION.md` and `git diff --check`. The three reconstructed summaries and all six raw input studies match the checked artifacts byte for byte. The measured checkout stayed clean. No change to any workflow.
- Next preserve this exact release in the feature branch history and as the four-method control. Complete the separate 9,000-job pilot and preregister the two new arms and unseen tests before evaluating new workloads.

## Development of a fifth policy at 80b5324777f1f537316ca4636d84e67431417ce0

- Kept development separate from the four-method record. All small commands below use `export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`. The development screens ran at low priority during earlier synthetic timing. None is a readiness measurement. PROGRESS and small comparisons refer to the development commit above. Neither of the next large sources or new oracle validation sets was used.
- FAIL the first displacement design missed all nine exact optima and all three partial optima on the new six-turn fixtures. PASS `python experiments/turns.py --local-only | cmp - evidence/fleet-turns-local.json` reproduces this outcome. Mean gaps on full cases were 1,451.1 for the control, 856.6 delay, 726.1 bounded, 635.6 capacity and 488.7 for the first local model. PASS `python experiments/turns.py | cmp - evidence/fleet-turns-dev.json` after allowing the whole small calendar for at most 512 task/turn cells across at most 64 turns. It matched all nine proved optima and the minimum comparable subtotal on all three with an unpriced aircraft. No dropped work. Both reports matched the pre-screen results byte for byte. Both automatic small enumeration shortcuts are bypassed in this test.
- A necessary capacity filter now enumerates only cheaper joint release prices if the number is small. It propagates deadlines up the precedence network and checks every consecutive crew and tool interval. On the stored development busy forecast at `4ac1d5628679dfd662b80e1e7450bd4083ab918e`, `python experiments/intervals.py --home results/capacity-study/development` reduced one slow exclusion from 15.58 to 1.43 s. Another window retained the 3,225 improvement with 322 edited bookings including crew ties. A third excluded all nine cheaper vectors in 0.09 s. Repeat without screening by appending `--no-profiles`. Timings are diagnostic.
- FAIL the first timeout injection no longer reached the solver because capacity ruled out every cheaper price. Kept that case as a test that the solver is never called, and required a real injected limit on a different development seed. FAIL the initial 72 comparisons contained no partial case. Added 12 partial comparisons. PASS independent screen checks over 325 small resource instances and all 84 screened/unscreened model comparisons, including equal time-move counts.
- PASS `python -m unittest -q test_fleet_observation test_fleet_closeout test_fleet_deadlines test_fleet_neighborhood test_fleet_turns.TurnTests.test_denominator_is_the_true_exact_solution test_fleet_turns.TurnTests.test_mixed_protected_and_joint_release_controls test_fleet_oracle test_fleet_cycle` (31), `ruff check *.py experiments`. The new station templates were tested only with development seed 107 at 9,000 jobs. Both endpoints of a required observation must be staffed together. Dropped observers, wrong times, changed staff and wrong calendars fail. Directed edges without the additional all-or-none requirement retain the original semantics. One variant adds mixed specialist work and a station access delay.
- Next compare larger neighborhoods, alternative propagation and repeat passes on earlier development outputs. Verify the five-method pilot from source through both rendered boards before registering held-out evaluation. This branch still needs new benchmark receipts and the latest study interface before any selection.

## Optional resource propagation at 627b307a26c1143aaf0664766c4bfb40fc1dcac6

- PASS `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q test_fleet_intervals`. In 720 small resource examples, saturated intervals excluded no legal placement. Propagating those exclusions and precedence bounds preserved the same restricted costs and number of jobs moved in 84 paired comparisons. No difference in the assumption checksums of the three original synthetic workloads. PASS `ruff check *.py experiments`.
- The optional filter adds work per candidate. Its correctness alone does not justify adopting it. No failed tests at this checkpoint. Next compare `PYTHONPATH=. python experiments/intervals.py --tight` and `PYTHONPATH=. python experiments/local_search.py --tight initial busy removal` with the original development path, including cumulative time. The filter is absent from the measured policy pending that comparison.

## Solver failure and external predecessor at 569218734e70f3c10d3eeaefac9047e704560f7b

- FAIL a new fault injection exposed a missing `slices` field in the audit. Failed and unsupported solves now fail the acceptance check explicitly. If a restricted model cannot be used or reports a numerical error, the earlier verified incumbent remains available. The trial and reason are recorded. No partial gains are retained. A missed deadline continues to count as a limit.
- FAIL the first serialization exercise hit a missing aircraft lookup for an external predecessor known only by its finish time. The source now preserves its actual time with a null aircraft. It cannot satisfy aircraft-matched shift credit or earn unplanned credit. FAIL the next check correctly rejected the oracle's midnight UTC cutoff as a shift start. Moved the test to an equivalent local 22:00 start with the same physical penalty anchor. Both physical and credited time checks stay enabled.
- PASS `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q test_fleet_closeout test_fleet_search test_fleet_neighborhood test_fleet_cycle test_shift_cycle test_fleet_follow` (49) and `ruff check *.py experiments`. The serialization unit test checks both cell requests, saved dispatch, full forecast and recorded solver fault. It uses a test reader and establishes no browser timing. See `CLOSEOUT.md` and `CONSTRAINTS.md`. Next run the real independent development screen and browser path after the four-method timing lane closes.

## Matched-source guard at 68257bbe6304c3a665c9c97dee6eeee40a2f6dde

- Static review found a stale five-stream assertion and two additional receipt fields that would have changed the older measurements. Require exactly seven streams, retain all original field comparisons and emit the additional input fields only for the two new station variants. Check every mixed specialist identity independently of the roster compiler.
- PASS `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q test_fleet_intake test_fleet_observation` (6, run as separate modules), covering the original source checksum and the exact input records on all 28 paths of the 9,000-job four-method pilot. No acceptance criterion was relaxed. PASS `ruff check *.py experiments`.
- The original preliminary windows used the final verified staffing. For method evaluation, recover the economic incumbent before the staff preference pass. PASS `python -c 'from pathlib import Path; from experiments.suffix import source; c,p,r=source(Path("results/order-smoke"),"late",before_crew=True); print(len(p.work),len(p.blocked),p.total,r["subtotal"])'` on the prior low-scale pilot (8,349 bookings, 608 blocked activities, unknown total, priced subtotal 1,442,467). The script verifies both schedules, time priority and evidence. Next perform the larger development comparison from that economic starting point.

## Development limits and repeat visits on a4ab4de49844a3eaac1bd274703ef5687c15879b

Reproduce from the four-method development forecasts with `export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` and `python experiments/local_search.py OPTIONS initial busy removal`. Replace OPTIONS as shown. Each run undoes the final staffing preference, checks the incumbent, reconstructs real bookings and compares independently repriced fleets with identical coverage. Local timings omit the rest of the delivery cycle. Several offline checks shared this machine, so these screens guide development only.

|Receipt in evidence/fleet-closeout-*.jsonl|Options|Initial decrease|Busy matched subtotal decrease|Removal decrease|
|---|---|---:|---:|---:|
|base3|`--passes 3`|21,840|16,575|24,900|
|tight3|`--passes 3 --tight`|21,840|16,575|24,900|
|balanced3|`--passes 3 --balanced --tight`|21,840|16,575|24,900|
|r2-16|`--width 16 --group 1 --radius 2 --passes 2`|5,820|4,710|4,815|
|r2-24|`--width 24 --group 2 --radius 2 --passes 2 --tight`|LIMIT|19,155|23,010|

- PASS all nine ordinary radius-one development passes per configuration. Changing the pairs on the second visit saved 10,740 then 6,270 partial and 8,595. The third saved another 0, 615 partial and 2,760. The strongest propagation matched cost using at most 2.30 s in a single window, compared with 6.84 s without it and 7.64 s with extra balance constraints. The latter equations added no measured value. The single-release version stopped improving after one pass.
- FAIL radius two in the 24-slot test exceeded the 20 s solver allowance during the initial cutoff. Its entire proposal was discarded. Elapsed window time includes setup. Keep this trial as a failure even though the busy subtotal improved. Next implement a transaction covering multiple passes with explicit evidence for each intermediate schedule, check the other four development shifts and compare additional filters. No held-out results entered these parameter choices.

## Audited multi-pass moves at 635177dcb9fd78a0630c827e6682598ae47a609f

- PASS `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q test_fleet_passes test_fleet_closeout test_fleet_neighborhood test_fleet_deadlines test_fleet_intervals test_fleet_cycle test_fleet_turns.TurnTests.test_denominator_is_the_true_exact_solution` (30) and `ruff check *.py experiments`. A six-aircraft test with three local passes improved to 24,139 then 23,242 then held. The auditor reconstructs and independently checks every intermediate placement, its price and the net shift list. It rejected all 17 altered records. Four faults after a first improvement returned the fully verified earlier capacity incumbent with no credit. The refresh audit now also requires identical search decisions and intermediate evidence.
- PASS on the remaining four development scenes using the equivalent prior grouping in `experiments/local_search.py` at `a4ab4de49844a3eaac1bd274703ef5687c15879b`. The only change affecting this development command since that revision is an equivalent first-pass iterator. With `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/local_search.py --tight --passes 4 quiet late fallback recovery` the first three passes saved 19,146 full, 20,905 partial, 25,965 full and 44,340 full. A fourth saved only 15 more on recovery and zero elsewhere. The maximum single window was 4.94 s under shared load. `PYTHONPATH=. python experiments/intervals.py --tight` excluded ten of eleven, three of ten and nine of nine candidate price vectors before solving. Retain the development probes in `evidence/fleet-closeout-tight4-rest.jsonl` and `evidence/fleet-closeout-intervals.jsonl`.
- Separately, the complete regression on the four-method branch found that a prior price LP could interfere with the new solver in one process. It is being addressed before merging. Next evaluate how restricting every remaining slot compares with restricting just the latest one. Enforce the final policy only after development screens and preserve the earlier limits.

## Whole position domains at 45a5e384fc1277c56d6748a7fd930c4ff9e82120

- PASS `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q test_fleet_intervals test_fleet_deadlines test_fleet_passes` (14). For each price selector, an integral cut limits the operation to the union of its remaining slots. The wide-domain fallback retains at least every individual selector's set. All 84 unscreened comparisons still agreed on actual fleet cost and count moved in time.
- PASS `PYTHONPATH=. python experiments/local_search.py --domains --passes 3 initial busy removal` from four-method development: 21,840 full, 16,575 matched partial and 24,900 full again. The price filter with only upper bounds was already sufficient. FAIL `PYTHONPATH=. python experiments/local_search.py --domains --passes 2 --radius 2 --width 24 initial busy removal` exceeded the 20 s single-solver budget again in the last initial window. The other cutoffs repeated the same economics. Raw results in `evidence/fleet-closeout-domain*.jsonl`. Preserve both radius-two failures. No benefit to routing ordinary cases through the more elaborate cuts.
- Next compare the actual restricted models in two independent integer engines on fixed development windows, including the failed one. Keep processor and time allotments equal. This is separate from the matched delivery run. The solver in that run must be chosen before new fixtures are opened.

## Backend experiments and interval integration

- Test command from `ac4494d5ff02d14b808fc5def31430f01296cbbb` with `export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` and `python experiments/solver_comparison.py --repeats 2`. Used OR-Tools 9.15.6755 and SciPy 1.17.0 with the same eight development windows twice, reversing execution order. Both received identical integer matrices including all bounds, row limits, cost and tie terms. Both had one worker, 20 s solver allowance plus setup and verification, and secondary limits of 5,000 conflicts or 5,000 MIP nodes. Those secondary units have different meanings. See `evidence/fleet-solver-windows.jsonl`.
- PASS 15 of 16 restricted optima with HiGHS including 12 of 12 radius-one windows. FAIL one radius-two timeout. Median elapsed including checks was 4.827 s. CP-SAT proved one of 16 and hit 15 limits, median 23.441 s. On the one comparable optimum both saved 495 units on the matched priced fleet with 164 time changes. No incomplete solve displaced the original work. PASS `python -m unittest -q test_fleet_engines` on `cb762a3513f8fdde60daa249e29811e773b62fd0`, including the six-aircraft 2,925 result, joint inspections and a partial case in both engines. The initial sandbox blocked the package download. Isolated optional wheels worked and are outside the repository.
- PASS with `python experiments/local_search.py --tight --passes 3 --width 36 initial busy removal` on `ac4494d5ff02d14b808fc5def31430f01296cbbb` and `python experiments/local_search.py --tight --passes 3 --advance 0 initial busy removal` on `cb762a3513f8fdde60daa249e29811e773b62fd0`. Longer windows and advancing only the tight final chains by an additional slot gave the exact same costs. See `evidence/fleet-closeout-{long3,advance}.jsonl`. No case for adding either restriction to the selected candidate.
- Moved the previously optional saturation check to the main restricted model. FAIL static check caught the old class name in the diagnostic before executing it. Fixed the import. PASS `ruff check *.py experiments` and `python -m unittest -q test_fleet_engines test_fleet_neighborhood test_fleet_deadlines test_fleet_intervals test_fleet_passes test_fleet_closeout test_fleet_observation test_fleet_intake test_fleet_cycle test_fleet_turns.TurnTests.test_denominator_is_the_true_exact_solution` (40, both optional engines installed) at `a39daea862cb71ed800faa0f2822be1b4f69e8af`. Next compare full CP-SAT linearization on the same models and check whether starting from the next-best order can change the outcome.

## Second engine test, alternative starting orders and resource checks

- PASS `python -m unittest -q test_fleet_environment` at `bcfe27f6ad10f93a3b35126598757cb0fb87aad2`. The new study records actual resource ceilings, package versions and browser identity. Different environments cannot be pooled.
- Full CP-SAT linearization at `20ec3d1172a88deead0fbb6d92543262e6d13e09`. Run `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/solver_comparison.py --full-lp --repeats 2 --home results/capacity-study/development` with the same optional engines installed. HiGHS proved 16/16, median 5.667 s. CP-SAT proved 8/16, median 22.307 s, FAIL eight limits. The eight joint proofs agreed on actual price and movement count. Retain HiGHS for the restricted windows. Do not erase the earlier radius-two failure or infer comparative performance on other kinds of models. Raw logs in `evidence/fleet-solver-windows-lp.jsonl`.
- PASS 20 development refinements at `f80a015ca3edd55f82f6d120eb82ae24b40e0a52`. Run `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/restart.py --home results/capacity-study/development --count 2 initial busy removal quiet late fallback recovery`. The unbuffered order with the natural roster began 9,754 above the verified incumbent on quiet, then reached 5,731,537, another 3,726 below the first refinement. On busy the same restart saved a further 6,312 across the same 28 priced aircraft. The other four distinct trials lost and the recovery start was already selected. The other roster heuristic lost all seven. No interchangeable group had a better priced permutation after refinement. Raw results in `evidence/fleet-closeout-restart.jsonl`.
- Next test the unbuffered restart separately as a sixth method. Reprice and verify its entire path, including all rejected moves. Require a strict win on both development and newly reserved fully priced shifts plus the same end-to-end time and coverage gates. No tuning on those reserved inputs.

## Sixth method and rejection lineage after dbe3bbde3606d2b0361368d974d5a45bb8ed52cc

- Added `restart` as a nested challenger. It reuses an already verified physical schedule if the unbuffered ordinary-roster start is different and comparable. It reconstructs the same closeout incumbent first, retains all of its intermediate evidence, and only then tries the second verified order. Delivery includes the cost of both paths. If the second start fails, runs out of time or ties, it cannot replace the first. A failed method cannot advance.
- FAIL first `python -m unittest -q test_fleet_passes test_fleet_closeout`, 11 passed and a standalone receipt lacked its control trial. Added the missing incumbent to the fixture and an explicit rejection for absent control. Preserved the original mutation attempts against the proposal. PASS `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q test_fleet_passes test_fleet_closeout test_fleet_restart` (17) and `ruff check *.py experiments`. Included 16 new altered histories, discarded proposals, duplicate orders and three faults in a second start. All 45 development combinations of the twelve turn cases and three named fixtures with compact, one-pass and three-pass policies also reconstructed in a separate diagnostic. Two examples with three passes won by 1 and 461 full units. One single-pass case won only on its priced subset.
- Next exercise the full six-method matrix on 9,000 synthetic jobs. Compare all original outcomes to the archived four-method pilot and check the physical files, the on-screen board and the shift witnesses before registration.

## Reproducible development comparison

- Added `ENGINE_DECISION.md`, `experiments/review.py` and negative checks for changed model fingerprints, missing repetitions, limits that incorrectly earned gains and partial costs relabeled as totals. Bound these comparisons to the actual capacity dispatch and preference revisions from the four-method development receipt. Updated the API contract to require all six distinct comparison entries on a saved cutoff. No change to measured code after `97f6556cfdc57047f6b737c3fa3e417d6f3bbacc`.
- PASS `PYTHONPATH=. python experiments/review.py | cmp - ENGINE_DECISION.md` over both engine settings, nine window designs and 20 alternate starts. PASS `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -q test_engine_review test_fleet_engines test_fleet_neighborhood test_fleet_passes test_fleet_closeout test_fleet_restart test_fleet_observation test_fleet_environment test_fleet_turns.TurnTests.test_denominator_is_the_true_exact_solution`, 35 tests with the optional CP solver. The first two pilot cutoffs passed the receipt checks. Next finish all 42 delivery paths and then recheck every saved booking.

## Explicit comparison membership at 7a606b1e1285f62ccef1b0163f8aa38830a85b9e

- Review of the prior entry found an overstatement. The contract required six entries and checked their labels, but the same label could occupy two places. Added an exact per-label count while keeping presentation order free. A separate test compares the API roster to the independent auditor and scheduler. PASS `python -m unittest -q test_method_contract test_engine_review` (5) including 18 invalid comparison lists. PASS `ruff check *.py experiments`.
- Next apply the same exact census to the cohort comparison on integration, then validate the complete API on the new receipts.

## Station variants on seed 107

- FAIL first `PYTHONPATH=. python experiments/paired_duties.py` from the worktree based on `d84edb802a7396541e41b3e787426d5de2d75a34`. The diagnostic passed a dictionary where its test helper expected the search policy dataclass. That first run exited with TypeError and earned no result. Called the actual auditors directly for both closeout and restart and retained all checks.
- PASS `PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/paired_duties.py` on the 9,000-job busy development revision only, with each artificial station variant. The three methods accounted for all 28 priced aircraft and both unknown finishes, two witnessed pairs, five protected bookings and 14 independent alternate starts on each run. Capacity subtotal was 1,643,083, both refinements 1,641,253. The alternative order never changed that result. These six runs use no display timer and do not enter promotion. See `evidence/fleet-paired-duties.jsonl`.
- Next finish physical verification of the ordinary pilot and generate the small development and previous replication comparisons.

## Six-method pilot and small replications

- PASS from `97f6556cfdc57047f6b737c3fa3e417d6f3bbacc`, with `export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` and `python -u fleet_benchmark.py --suite development --offset 0 --jobs 9000 --out results/window-smoke`, followed by `python -u audit_fleet.py results/window-smoke/report.json --files --witnesses`. All 42 paths independently reconstructed and verified, including 30 ordinary board checks. All 28 earlier paths exactly reproduced their inputs, schedules, costs, aircraft prices and finishes, crew, commitments, board, forecast, churn and shift closure. Shared-host maxima among ordinary paths were 37.13117 s board and 37.61906 s forecast. Closeout saved 315 and 1,875 on fully priced removal and fallback, and 1,830 and 1,125 on the matched busy and late subsets. Three ties. All seven second starts lost. The smaller workload is excluded from the promotion comparison. PASS `python -m unittest -q test_fleet_pilot` (2), including seven altered histories.
- PASS at `bf4a08d144bf0df96fa9abfc431306d9c28743d2`, `export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` followed by `python fleet_probe.py` and `python experiments/coupled.py` with no extra option, `--held-out` and `--challenge`. Also ran `python experiments/turns.py` with no flag and `--local-only`. All previously recorded results in those eight files matched exactly. Without the enumeration shortcut the sixth method matched all 42 coupled full optima and 14 matched-subset minima and all nine full and three partial compact turn cases. The narrow one-pass version still missed all 12. The original five-method pilot is retained at `evidence/pilots/five-method`. No new validation fixture was inspected.
- Next combine with the verified four-method branch, recheck the solver initialization in both orders and register the final study before opening the reserved examples.

## Six-method registration after d6ef657aa82ff837347e67c38671f4d44a00f1d8

This entry fixes the study before generating the new validation or challenge inputs. The previous five workloads are development or replication data. The new station rules have only been exercised on seed 107 so far. There will be no tuning on the retained fixtures, no replacement of failed runs and no change to the 900-second acceptance test.

- Integration at `d6ef657aa82ff837347e67c38671f4d44a00f1d8` with both solver initialization orders checked. PASS `python fleet_oracle.py | cmp - evidence/oracle.json`, `PYTHONPATH=. python experiments/review.py | cmp - ENGINE_DECISION.md`, `ruff check *.py experiments` and 118 tests with both optional solvers using `export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` and `python -m unittest -q test_fleet_beam test_fleet_bound test_fleet_capacity test_fleet_certificate test_fleet_clock test_fleet_closeout test_fleet_crew test_fleet_cycle test_fleet_deadlines test_fleet_dispatch test_fleet_engines test_fleet_environment test_fleet_intake test_fleet_intervals test_fleet_neighborhood test_fleet_observation test_fleet_oracle test_fleet_order_check test_fleet_packing_order test_fleet_passes test_fleet_pilot test_fleet_priced_order test_fleet_restart test_fleet_search test_fleet_slack_exact test_fleet_solver_order test_fleet_suffix test_fleet_tail test_fleet_turns.TurnTests.test_denominator_is_the_true_exact_solution test_engine_review test_method_contract`. The cohort view now requires every alternative once. The measured implementation fingerprint remains `d1232559926ab1098e328593c44bcf33bff55aeab0e16e31e78df2a7451d5692`, the same as the pilot. No update to deployment or workflows.
- Freeze all six methods on the same inputs in the order `baseline`, `delay`, `search`, `capacity`, `closeout`, `restart`. The first four reproduce [the four-method release](evidence/second-study/README.md) on its workloads. The fifth uses three passes over groups of two releases with offsets 0, 1, 0. Consider up to 30 slots per window with one additional slot after the release and move radius one. Use a single whole-calendar neighborhood only at 64 or fewer slots and 512 or fewer job-slot combinations. Allow 20 s and 5,000 nodes per solve with one HiGHS worker. The sixth preserves this incumbent, then tries the already checked unbuffered roster start if available and distinct. Reconstruct the second path even if it loses. No unverified, costlier or tied trial can displace a verified incumbent. Use the same synthetic 150-minute threshold and exact experience evidence for all arms.
- First run `python fleet_probe.py --validation` (451–470), `PYTHONPATH=. python experiments/coupled.py --validation` (4001–4024) and `PYTHONPATH=. python experiments/turns.py --validation` (5301–5340). Treat the exact minima with unknown aircraft as covered minima only. No new solver selection from these results.
- Use a clean checkout of this registration, Python 3.12.14, SciPy 1.17.0, NumPy 2.3.5, Playwright 1.62.0 and local Chromium. From the checkout run `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -u fleet_study.py --measure results/window-study`. Use one serial timing lane. Rotate the order across workloads and shifts. Sources in order are development 107, replications 2713 and 8617, prior challenges 31847 and 90713, then unseen C (143837, joint observations) and D (235831, joint observations plus mixed staffing and a restricted station calendar). All use 30 planned aircraft and the 50,000-job reference with seven cutoffs. Check every method against the independent date and open-work census.
- Of 294 method paths, require a verified ordinary board by 900 s from the earlier of first pull or cutoff including in-cycle fallback, all assignments and desktop and phone readback. Stop search at 735 s, reserving 120 s for verification and 45 s for publication. Time forecast separately. Report cold initial and exceptional recovery separately. Re-run the provisionally selected method in all three refresh modes on the first replication, adding 21 paths. Expect 315 paths in total, 225 ordinary including 44 with a forced recovery. Verify every physical output and preference witness again before final selection.
- Require a strict fully priced win against the current incumbent both on development and on new C/D workloads, no loss on any complete or comparable partial cutoff, identical priced, finished and blocked identities, zero hard-rule failures, no timeouts and passing delivery. No comparing unknown subtotals to whole-fleet costs. Use the same hierarchy of signed fleet cost, verified experience tie-break and locked work. Report runtime, churn and the price of a second start even when rejected. Whole-fleet optimality is unproved. Further offline certificates can only bound remaining improvement.
- Next execute this registration, preserve each receipt and recheck the released role and evidence views before updating the branch. The four-method revision remains available for use until the new release is complete.

## Read-only shift results on the measured synthetic fixture

- Working from `8aa2b8fb21c8632dfd045c7221e96b0e9096f296`, added `GET /api/v1/economics/performance` and an equivalent read-only `fleet_performance` MCP tool. Every closed result reconciles the immutable plan to the following visible snapshot. The latest snapshot never earns credit for its own new plan. No intrashift event writes a plan. This fixture has team and shift but no captured organization chart. The team-to-unit and shift-to-position groups are explicitly synthetic reporting assumptions.
- FAIL on first `python -m unittest -q test_fleet_results test_contracts`. Jan 2 through Jan 3 has five completed shifts at recovery, with the Jan 3 afternoon still open. Fixed the expected census, require a null headline on incomplete periods and a distinct two-night check. The API inventory also needed the new 38th route. PASS all eight tests and `FGI_REFERENCE=results/render-verified python check_contracts.py` on 198 serialized responses with 12 rejected mutations. PASS `ruff check *.py experiments`.
- Next add phone and desktop controls, help and a direct link to each frozen plan. Check all three browser engines, local MCP and ACP before inclusion.

## Measured shift score on phones

- Added `/?cut=recovery&view=results#economics` and links to each frozen board and tracker at close. The score reads the next available source. Its period, credited dates, shift, scope and breakdown controls include position, team and MBU. Unknown coverage or unconfirmed evidence withholds a final grade. No write endpoint is used. Synthetic posting counts are sparse and unsuitable for individual appraisal.
- FAIL the first Chromium run on `2e88d99b388a84ef25c06384413cf5adc02ed242` with the new front end. It sent grouping choices before there was a closed shift and received HTTP 400. Fixed the initial request and added a no-alert check. PASS three widths, then improved label contrast and moved the score ahead of the phone filters. PASS all 12 runs of `ENGINES=chromium,webkit,firefox WIDTHS=390,1440,768,320 python check_fleet_results.py`. Each test used a client clock in Tokyo, checked Eastern credit, the day boundary, all organization filters, incomplete periods, two complete nights, immutable plan identifiers and the tracker link. Reviewed the narrow and desktop screenshots. PASS `ruff check *.py experiments`.
- Next apply to the measured six-method release, then repeat the API, SDK and browser integration tests.

## Sealed small-case results from 379db7b9a2a15094b7723d1b1e09b052be0324e1

- PASS from a clean checkout with `export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=.`, `python fleet_probe.py --validation`, `python experiments/coupled.py --validation` and `python experiments/turns.py --validation`. All 20 new tariff draws reached their proved optima with each bounded method. The raw delay order matched five and the control matched none. Worst control gap was 3,435. All methods reached the optimum on the 18 full coupled draws and the same-priced minimum on all six incomplete draws.
- The 40 new shared-turn cases bypass both small permutation shortcuts. The frozen control matched two of 30 full optima and one of ten covered minima. Capacity matched 11 and four respectively. Each closeout method matched 30 and ten. On full cases the mean gaps were 1,450.6 for baseline, 570.6 for capacity and zero for closeout. The largest was 4,923 on the baseline. No timeout and no change of coverage. The new methods tied each other on this family. This measures a small constrained calendar and does not establish fleet-scale optimality.
- Launched `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -u fleet_study.py --measure results/window-study` at 08:09:23 UTC on the same clean registered revision. It uses its own directory, no cached answers or external inputs. Offline evidence presentation work uses a separate checkout. Next reconstruct small-case tables, check replicated large forecasts, and wait for all new receipts and subsequent file audits before evaluating the decision.

## Oracle reconciliation and reproducibility at 8589cdc76af6d4d5bd0486d7dfa8fd2eb344da48

- PASS `python -m unittest -q test_fleet_examples test_fleet_turns.TurnTests.test_oracle_coverage_and_gaps test_method_contract test_engine_review` (8) with the new report. PASS `python fleet_examples.py | cmp - FLEET_EXAMPLES.md` and `ruff check *.py experiments`. The report distinguishes delay proposals before fallback, whole-fleet gaps and covered gaps. It verifies the signed cost of each reversal and rejects 12 altered claims. The new validation counts are 68 full and 16 partial cases. The compact whole-calendar model can attain each of these reference minima. No inference of large-instance optimality follows.
- Documented the measured environment and commands, the rule inventory links and the original operating limits. The registered benchmark runs separately from this reporting code. The complete development closeout matched the original first-pass screen at 5,599,268 on 28 priced aircraft, a 21,840 improvement from capacity. This first-cut measurement alone cannot justify selection.
- Next verify whether the benefit survives new inputs. Show a conservative upper limit on remaining improvement from the offline certificates, separately from total savings relative to the frozen control.
