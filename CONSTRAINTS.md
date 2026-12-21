# Rule inventory and synthetic contract

Reference reviewed read-only at the revision in [PROGRESS](PROGRESS.md). Sources were the scheduling constraints reference §§3–6, optimization checklist, duty ledger, independent dependency, commitment, duty and economics checks and benchmark cycle tooling. The prior implementation depends on its own intake, policy, publication and full-WIP data model. This implementation directly reuses the FGI starter evaluator and ports rule semantics and the validation and timing patterns without importing that stack.

The supported domain consists of globally unique synthetic remaining operations, explicit holds, actual arrival evidence, dependency endpoints, admitted pools, effective qualifications and disjoint physical windows in UTC minutes. Each aircraft stop prevents all its placements. A slot admits one operation per person. External duties occupy the whole slot. All work is required. No implicit calendars, overtime, loans, unlimited tools or estimated receipts. All published inputs are synthetic. Unsupported source semantics require additional modeling before any broader use.

## Crosswalk

All booking rules below are independently reconstructed by `verify.verify` after shared input admission. Symbols refer to the normalized planner and replay, with ETRAC evidence in `etrac.py`, labor in `experience.py`, frozen obligations in `shift_cycle.py` and reporting in `management.py`. Test names omit the `test_` prefix. Run `python -m unittest -v` for the named tests and the commands in [README](README.md) for matched reference runs. The last column identifies omissions or deliberate policy changes. No legacy parity claim is made.

|Group|Implementation|Test or evidence|Limit or change|
|---|---|---|---|
|G00 scope|evaluate, eligible|ScopeTest, history|FGI replaces full-WIP dispatch|
|G01 identity|admit, Store.pull, materialize, History|input, bad_source, soi_is_the_job, bad_labor|Exact synthetic line and SOI, BEMSID and clock revisions. No operational joins|
|G02 cut|evaluate, Store.pull, materialize, History|fold, visibility_boundary, history_visible_at_observation_time_only, transaction_touches_as_of|No live freshness guarantees|
|G03 progress|Case.completed, decode, compare, track|history, boundary_credit_original_effort_and_unscheduled, unknown_evidence_withholds_grade|Source-confirmed completion only. No prorated relief from partial clock time|
|G04 conservation|eligible, verify, verify_inspections|readback, corruptions, conservation_throughout_the_four_shifts|Separate real SOIs, conditional CI person-minutes and inspection duties. No arbitrary task splitting|
|G05 duration|Job.minutes, Ledger.book|crew, calendar|Normalized demand only|
|G06 rework|normalize, inspection_events.replay, inspections.prepare|completed_and_cancelled_never_create_fresh_estimates, zero_findings_and_overrun, real_work_replaces_once_and_inherits_no_placeholder_staff|Exact synthetic bindings only. CI effort assumptions have no historical calibration|
|G07 precedence|respects, decode, whole_soi, Log.append|graph, concurrent_and_signed, test_whole_soi, precedence_proposals|Full SOI completion on finish prerequisites in FGI. Reject negative FS offsets at FGI intake. Feedback never edits the network|
|G08 concurrency|respects|concurrent_and_signed, graph|Require explicit SAME, OVERLAP or AFTER|
|G09 repair|Job.parents, decode, inspections.prepare|graph, rework_release, acceptance_before_completion_and_separate_appointment_credit|CI uses exact baseline links, explicit starts, issue and resolution events and finish gates. Other repairs require explicit edges|
|G10 calendar|Slot.allowed, decode, shift_calendar.credit and window|calendar, sunday_wednesday_and_boundaries, dst_changes_elapsed_time_only, adjacent_rosters|Local credit at 22:00 for next day. Dispatch uses the physical opening and explicit duty windows. No raw calendar intake|
|G11 breaks|admit, Slot.end|calendar, input, fold|Disjoint precomputed windows only|
|G12 start|Slot.last_start, decode|calendar, station_bounds|Slot starts only|
|G13 simultaneous demand|Ledger.book|crew, corruptions|Fixed roles|
|G14 certification|Holding, Ledger.book, prefer_crews|certification, team_shift_certification_and_availability_before_exposure|Full-task AND of OR groups, no course mapping|
|G15 pure pools|admit, Ledger.begin and book, verify|crew, tool_and_inspector, same_named_trade_does_not_fill_missing_team, off_shift_history_cannot_cover_a_critical_job|Named work requires exact team, active shift roster and BEMSID. Original anonymous control remains separate. No loans or attendance inference|
|G16 duty|Ledger.begin and book|history, corruptions|Globally disjoint slots only|
|G17 transfers|Ledger.last, book|travel|Reserve 15 minutes inside preceding window on each aircraft change|
|G18 budgets|Ledger.used|travel|Regular minutes only, no OT or split duty classifications|
|G19 activation|Ledger.cap and heads|crew_and_capacity_boundaries, corruptions|Floor 85% per admitted pool|
|G20 tools|Slot.tools, decode|shared_tool_contention, tool_and_inspector|Whole-slot reservation|
|G21 quality|Job.roles and parents, verify_inspections|tool_and_inspector, only_explicit_writeup_then_revalidation_allows_close, reaching_target_does_not_authorize_revalidation|Named opening and recheck crews for configured CI baselines. No implicit inspection allocation, embedded deduction or general WAIT expansion|
|G22 parts|Case.receipts, materialize, decode, forward_projection, audit_projection|parts, estimate_received_and_reopened, impact_level_receipts_removals_and_event_order, all_active_shortages_on_one_soi|Synthetic ETRAC per line, SOI and part. ECD enables a conditional forecast. Dispatch requires clearance of all impacts. No inventory allocation or external feed|
|G23 station|Job.earliest and latest|station_bounds|Resolved bounds only, no generation reconciliation|
|G24 virtual|Slot.roster, Ledger.book|crew, tool_and_inspector|Only named fixture staff, no separate virtual support or origin verification|
|G25 defense|Case.locks, decode|lock, reject_malformed_locked_predecessor|Exact pins mandatory, unsafe or unmet causes rejection, no alternate/move ladder|
|G26 freeze|freeze, Archive.record, compare, track|frozen_dispatch_exact_and_distinct_from_forecast, archive_conflict_corruption_and_rollback, tracker_time_travel_and_plan_integrity|Immutable local snapshots. No production acceptance or authenticated approval|
|G27 finish|outcomes|history, economics|All required releases, configurable synthetic handoff|
|G28 objective|Rule, price, solve, verify_schedule_priority|economics, milestone_and_unknown_coverage, no_forecast_crew_displacement, three_shift_control_and_staffing_evidence|FGI date replaces prior offsets. Labor preference follows the verified schedule. No approved rates, optimality certificate or liability history|
|G29 isolation|run, local output paths|cache_corruption_and_clock|Synthetic-only process, no scenario publication|
|G30 integrity|seal, verify, verify_board, audit, Archive.record|bad_source, independent_projection, readback, reference_claims, partial_or_reordered_browser_output_cannot_pass|Local content and readback checks. No concurrent production head transaction or authenticated source|
|G31 dispatch|Store.pull, evaluate, freeze, track|verified_reuse, history, provisional_evidence, reports_separate_and_no_backdating|Intrashift visibility and self-reports only. No live recheck, release or dispatch authority|
|G32 evaluation|cycle, changes, compare, grade, rollup|churn, adjacent_closure_and_distinct_next_assignments, pool_closed_shifts_by_credit_date, organization_and_position|Reconcile adjacent source captures separately from forecast churn. Synthetic scoring, no production relief or sequence policy|

## Conditional arrival and calendar checks

The [forward planner](FORWARD.md) adds estimated dates to the forecast while keeping the physical G22 checks on the frozen shift. Only synthetic part and hold inputs are present.

|Constraint|Implementation and independent check|Regression tests|
|---|---|---|
|Effective line, SOI and part history. Actual arrival, withdrawal, revised ECD or reopened impact|`forward_supply.arrivals` projects as-of revisions. `forward_audit.expect_parts` carries its own expected cases.|`test_forward_supply`, `test_forward_audit`|
|Limit a future supplier estimate to three site weeks. Preserve the original date, show both dates and flag overdue estimates|`forward_supply.estimate`, `forward_verify.planning_floor`, `forward_delivery.board` and `forward_risk.supplier_risk`|`test_forward_supply`, `test_forward_risk`, `check_outlook.py`|
|Apply every impact and independent hold, propagate through inspection and cross-aircraft dependencies, exclude conditional work from physical dispatch|`forward_projection`, `forward_verify.audit_projection` and `verify` on both plans|`test_forward_projection`, `test_forward_release`|
|Add only supplied shifts. Keep authorization, roster, tools, external bookings, station rules and protection intact|`forward_solver.append`, `forward_source.continuation`, `model.admit` and the physical verifier|`test_forward_calendar`, `test_forward_solver`|
|Incomplete price or finish, unknown availability, source conflicts and deadline failures remain visible|`forward_solver.Outcome`, `forward_audit.audit`, `forward_decision` and `forward_quality`|`test_forward_audit`, `test_forward_solver`, `test_forward_release`|

## Economic search crosswalk

The [fleet experiment](FLEET_SEARCH.md) keeps the normalized rules and independent verifier above. The legacy reference screen remains a separate control. All methods share the same eligibility evaluator, slots, hard facts and independent post-solve checks. A priority, backward window, exchange, crew target or estimated delay never authorizes a booking.

|Groups|New enforcement and independent evidence|Remaining limit|
|---|---|---|
|G00–G03, G31|`fleet_intake.check_scope` checks explicit site-calendar expectations, membership, flags, first goals, confirmed keys, and the complete open census against a separate fixture ledger. `test_fleet_intake` and `test_fleet_clock` test Eastern nights, stops, revisions and missing dates.|Full effective history or an explicitly approved contract anchor is required. Source capture is simulated.|
|G04–G06, G09, G21–G22|`fleet_source` and `fleet_intake` use exact impact IDs, ECD versus actual arrival, CI tags, explicit write-up completion, rechecks and unscored duties. `verify_inspections`, `test_fleet_dispatch` and `test_fleet_intake` check that conditional labor cannot become a lead assignment.|No inferred part arrival, implicit write-up completion, implicit baseline validation or probabilistic finding distribution.|
|G07–G08, G23|`fleet_dispatch.Network` and `fleet_oracle` use the inherited directed endpoints. `test_fleet_slack_exact` compares all endpoint types with exhaustive delayed placements. `test_fleet_oracle` combines a shared QA witness, cross-aircraft edges and hard windows. `Case.required_pairs` binds open observed tasks to their separately staffed observers. `verify`, `audit_fleet.check_observations` and `test_fleet_observation` enforce both endpoints and independently check the benchmark roster, tools and station calendar.|Forward construction can miss feasible negative-lag orders. An edge constrains placed jobs. A required simultaneous crew on one indivisible job must be an explicit joint-role demand. Separate observations need an explicit pair to require attendance. A directed edge alone applies when its successor is placed. Nonoverlapping model slots force SAME and OVERLAP tasks to have the same start in this workload. Staggered simultaneous starts and work split across shifts require a richer time model.|
|G10–G20, G24|Real placements reuse `Ledger` and the exact team, role and entire-window holding checks. `fleet_slack`, `fleet_crew` and `verify_schedule_priority` reconstruct affected duties. `test_fleet_crew`, `test_fleet_slack_exact` and `test_fleet_search` include the outside-duty transfer, reserve floor, certification and approval expiry, fixed mentor, unavailable worker and exchange guards.|Fixed, preauthorized lead and mentor pools only. Unknown approval is a skipped preference. A missing mandatory task credential blocks work. Named hard eligibility is required in the economic workload. The [completion search](CLOSEOUT.md) conservatively fixes people outside its transfer-safe roster. `test_fleet_neighborhood` checks its Hall inequalities against direct assignment. The anonymous unit-test controls do not supply operational qualifications.|
|G25–G26|All locked bookings and employees remain exact. `fleet_cycle.publish` pairs a frozen source and immutable dispatch with separate forecast publication. `test_fleet_cycle` rejects a partial second display. `audit_fleet` reconstructs the prior forecast and adjacent performance evidence.|An infeasible protected obligation causes rejection. There is no authority to move it. No distributed transaction or release to a plant system.|
|G27–G28|`PenaltyClock`, `Rule`, `fleet_cost`, `fleet_search`, `fleet_bound`, `verify.verify` and `audit_fleet.reprice` independently check modeled stops, cost, membership and coverage. `test_fleet_bound` and `test_fleet_oracle` include nonlinear, unpriced and partial cases.|Whole elapsed minutes, nonnegative piecewise marginal rates and release or fixed handoff lag. The large bound is a relaxation. Exact neighborhood certificates establish no global optimum.|
|G29–G30, G32|`fleet_benchmark`, `audit_fleet` and `fleet_decision` bind source, scenario, algorithm version, budgets, real browser readbacks, candidate outcomes, frozen plans and changes. `test_fleet_audit` mutates timing, coverage, identity, crew and publication evidence. `fleet_closeout_audit` checks the time windows, edits and repriced releases independently. `test_fleet_closeout` rejects false timeouts, invalid schedules and incorrect credits.|Trusted local files and a local browser. A source digest is an integrity check, not an authenticated source or delivery attestation.|
