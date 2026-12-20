# Rule inventory and synthetic contract

Reference reviewed read-only at the revision in [PROGRESS](PROGRESS.md). Sources were the scheduling constraints reference §§3–6, optimization checklist, duty ledger, independent dependency, commitment, duty and economics checks and benchmark cycle tooling. The prior implementation depends on its own intake, policy, publication and full-WIP data model. This implementation directly reuses the FGI starter evaluator and ports rule semantics and the validation and timing patterns without importing that stack.

The supported domain consists of globally unique synthetic remaining operations, explicit holds, receipt evidence, dependency endpoints, admitted pools, effective qualifications and disjoint physical windows in UTC minutes. Each aircraft stop prevents all its placements. A slot admits one operation per person. External duties occupy the whole slot. All work is required. No implicit calendars, overtime, loans, unlimited tools or estimated receipts. All published inputs are synthetic. Unsupported source semantics require additional modeling before any broader use.

## Crosswalk

All booking rules below are independently reconstructed by `verify.verify` after shared input admission. Symbols refer to `model.py`, `planner.py`, `refresh.py`, `benchmark.py` and `fgi_scope.py`. Test names omit the `test_` prefix. Run `python -m unittest -v` for the named tests and `python benchmark.py` for the reference assertions. The last column identifies omissions or deliberate policy changes. No legacy parity claim is made.

|Group|Implementation|Test or evidence|Limit or change|
|---|---|---|---|
|G00 scope|evaluate, eligible|ScopeTest, history|FGI replaces full-WIP dispatch|
|G01 identity|admit, Store.pull|input, bad_source|No source revision joins|
|G02 cut|evaluate, Store.pull|fold, visibility_boundary|No live freshness guarantees|
|G03 progress|Case.completed, decode|history|No partial clock reconciliation|
|G04 conservation|eligible, verify|readback, corruptions|No splitting or raw phase expansion|
|G05 duration|Job.minutes, Ledger.book|crew, calendar|Normalized demand only|
|G06 rework|normalize, cycle|reference mix assertion|Explicit synthetic durations, no historical estimation|
|G07 precedence|respects, decode|graph, concurrent_and_signed|No advisory templates|
|G08 concurrency|respects|concurrent_and_signed, graph|Require explicit SAME, OVERLAP or AFTER|
|G09 repair|Job.parents, decode|graph, rework_release|Explicit edges only, no automatic linkage or started-root logic|
|G10 calendar|Slot.allowed, decode|calendar|No raw night-shift derivation|
|G11 breaks|admit, Slot.end|calendar, input, fold|Disjoint precomputed windows only|
|G12 start|Slot.last_start, decode|calendar, station_bounds|Slot starts only|
|G13 simultaneous demand|Ledger.book|crew, corruptions|Fixed roles|
|G14 certification|Holding, Ledger.book|certification, crew|Normalized AND of OR groups, no raw course mapping|
|G15 pure pools|admit, Ledger.begin|crew, tool_and_inspector|No loans or attendance inference|
|G16 duty|Ledger.begin and book|history, corruptions|Globally disjoint slots only|
|G17 transfers|Ledger.last, book|travel|Reserve 15 minutes inside preceding window on each aircraft change|
|G18 budgets|Ledger.used|travel|Regular minutes only, no OT or split duty classifications|
|G19 activation|Ledger.cap and heads|crew_and_capacity_boundaries, corruptions|Floor 85% per admitted pool|
|G20 tools|Slot.tools, decode|shared_tool_contention, tool_and_inspector|Whole-slot reservation|
|G21 quality|Job.roles and parents|tool_and_inspector|Explicit inspector and AND gates only, no allocation, embedded deduction or WAIT expansion|
|G22 parts|Case.receipts, decode|parts|Explicit inherited requirements, no ETA credit or raw shortage expansion|
|G23 station|Job.earliest and latest|station_bounds|Resolved bounds only, no generation reconciliation|
|G24 virtual|Slot.roster, Ledger.book|crew, tool_and_inspector|Only named fixture staff, no separate virtual support or origin verification|
|G25 defense|Case.locks, decode|lock, reject_malformed_locked_predecessor|Exact pins mandatory, unsafe or unmet causes rejection, no alternate/move ladder|
|G26 freeze|cycle, changes|independent_projection, churn|Local readback only, no acceptance service or frozen grades|
|G27 finish|outcomes|history, economics|All required releases, configurable synthetic handoff|
|G28 objective|Rule, price, solve|economics, reference comparison|FGI date replaces prior offsets, no approved rates or liability history|
|G29 isolation|run, local output paths|cache_corruption_and_clock|Synthetic-only process, no scenario publication|
|G30 integrity|seal, verify, verify_board|bad_source, independent_projection, readback, reference_claims|No concurrent head transaction or authenticated source|
|G31 dispatch|Store.pull, evaluate|verified_reuse, history|Cutoff checks only, no live recheck or dispatch|
|G32 evaluation|cycle, changes|churn, reference report|No historical scoring service|
