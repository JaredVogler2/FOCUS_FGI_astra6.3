# FOCUS FGI

Synthetic-only scheduling research. No operational data, connectors, runner configuration, or dispatch authorization belongs in this public repository.

## Interactive workspace

Run `python workspace.py` and open [FOCUS FGI](http://127.0.0.1:3000/). This local simulation includes dispatch, mechanic handoffs, a customer lookahead, supply-chain receipt scenarios, QA, support, engineering feedback, team performance and a graph-based assistant. Use only synthetic entries. The role selector and actor names are for demonstration. No sign-in, access controls, outbound messages or operational writes are implemented.

To browse the 50,000-job run, first run the reference benchmark below, then use `python workspace.py --reference results/reference`. Without that directory the scale view shows the checked-in measurements. The 12-aircraft interactive example is a separate verified plan.

See [workspace guide and API contract](WORKSPACE.md) for the score, tradeoffs, optional MCP and ACP checks and reproducible browser tests.

![Synthetic FGI shift overview with score, priority work and aircraft at risk](evidence/overview.png)

## Run locally

Use Python 3.12 and system IANA time zones. No package install, network access or services are needed.

```sh
python -m unittest -v
python replay.py
python benchmark.py --jobs 3000 --out results/smoke
python benchmark.py --out results/reference
python audit_report.py results/reference/report.json --files
```

The reference benchmark generates a 30-aircraft source and runs seven cuts through three independently maintained refresh paths. Inspect `results/reference/initial/full/lead.html` for the complete first-shift roster, `forecast.json` beside it for the full horizon, and `results/reference/report.json` for timings and matched-output checks. Use a fresh output directory for each experiment. A failed run can leave diagnostic files. Only a successful exit passes the benchmark. See [results](RESULTS.md), [rule inventory and limits](CONSTRAINTS.md) and [reproduction log](PROGRESS.md).

## Scope and evidence

At each site-local cutoff admit all aircraft with open work whose scheduled 744 date is today or earlier. Actual unload has no effect. Replay events in physical time through the inclusive cutoff, then sequence order. Reject ambiguous ties. An empty scheduled date withdraws the goal. Report unknown dates separately from not-yet-due aircraft. Completed work stays closed absent an explicit reopening. Earlier constraint removals stick. Keep external reservations and completed predecessor anchors even when their aircraft cannot enter FGI. Missing or still-open external predecessors block the dependent operation.

`replay.py` steps across local midnight in New York and the following shift. An early unload cannot advance entry. A completed operation is absent, a removed stop is gone and a carried stop remains until the last cut. Two rostered workers permit one active worker under the inherited 85% rule. An outside booking consumes that capacity in shift two. In the two-aircraft comparison, finishing two high-rate operations first leaves 90 units on the one-operation aircraft. Reversing the order leaves 900 units on the high-rate aircraft. The held third aircraft makes the combined total unknown.

## Synthetic economics and scheduling

- Eligibility begins at the start of the scheduled date. For these fixtures lateness starts at **the next local midnight**. Both choices are explicit. No extra grace days are added.
- `model.Rule(curve=((0, 1), (1440, 3)), milestone="handoff", lag=30)` charges one integer unit per late elapsed minute for the first day and three thereafter. Handoff is the last required release plus 30 minutes. Use `milestone="release"` with lag zero for final release itself. `workload.assemble` and `replay.example` supply the synthetic rules. No monetary meaning or approved production assumptions are implied.
- An unplaced required operation means unknown finish. Missing rates mean unknown cost. A missing goal is a scope exception outside the eligible subtotal. JSON null signifies unknown. Never report a known subtotal as the fleet total.
- `planner.solve` tries fewer-open-jobs first and a marginal-rate per remaining person-minute priority, also enumerating aircraft orders on tiny inputs. Each decode respects exact protected bookings and prioritizes their ancestors. Compare verified candidates by strict reduction in unknown sets, then exact fleet cost on identical coverage, then fewer blocked jobs. Incomparable coverage cannot displace the incumbent. Small-order enumeration is still a greedy crew and slot search. There is no global optimality or infeasibility certificate.
- `verify.py` independently checks the normalized census, bookings, graph, crew, duty, calendars, locks and economics. The lead board is serialized, parsed back cell by cell and atomically renamed. The forecast is written and read back separately. Forecast booking tuples are operation key, UTC epoch minute and ordered crew. Finish times use the same minute basis. Blocked reasons distinguish missing evidence, holds, dependency failure and a placement search miss. Both outputs use the same conservative feasible assignments. Neither authorizes dispatch.

## Timing contract

The source simulator writes immutable aircraft shards and per-cut manifests before measurement. Its UTC clock advances by 12 hours per shift. The simulated cutoff coincides with the first local pull. `cycle` also accepts an earlier monotonic cutoff and charges that time. The clock includes manifest and shard reads, hashing, replay, resource construction, planning, validation, serialization, complete HTML file creation, readback, verification and rename. Forecast readiness is cumulative from the same start through verified JSON publication. The board waits for the full search. Neither a query nor a partial board stops the clock.

Full reads all shards. Delta fetches only changed shards and replays all cached history. Reuse also checks content and derived-state hashes, same UTC site day, forward cutoff and absence of newly visible events before reusing an aircraft's eligibility and completion anchors. Jobs, calendars, crew and cross-aircraft schedules are rebuilt in every mode. The cache is local to one run with fixed code and policies. A damaged entry triggers a fresh complete pull within the original timer. A corrupt source fails closed. Compared paths must agree on source, candidate economics, board and forecast hashes.

Initial build and a separate cold recovery are outside the ordinary 900-second gate. The injected fallback remains inside it. The benchmark measures offline file readiness on one machine. Live source latency, operator rendering and production end-to-end performance remain untested.
