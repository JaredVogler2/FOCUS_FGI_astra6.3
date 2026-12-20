# FGI operations workspace

Run `python workspace.py` with Python 3.12. The default listener is local to this computer on port 3000. The interactive example starts at 06:00 UTC on March 18, 2031. Its synthetic inputs are created by `operations.fixture`, passed through the existing cutoff evaluator and scheduler, then independently verified before serving. No operational feed is read. This demo has no identity provider or role enforcement. Keep it private. Never enter real data.

## Try a shift

|View|What to do|
|---|---|
|Overview|Look at the last closed shift score, then check today's assigned and blocked jobs. Hover over a chart point or focus the information controls. Press / to find an ID, crew member or operation.|
|Lead dispatch|Filter the 52 verified assignments by aircraft, team or protection. Open a row to see the whole crew, dependencies and tool. Export the filtered rows to CSV.|
|My work|Select a mechanic. Acknowledge an assignment, report completion or submit an issue. The assigned crew can retract an incorrect completion after dependent reports have been retracted. These local events never count as verified work.|
|All work|Use View all jobs in Overview. Compare the three distinct states for 144 jobs. The fixture places 52 in the next shift and another 63 in the forecast. Seven direct stops also prevent 22 downstream jobs.|
|Fleet outlook|Inspect each goal, projected release, known penalty and unresolved aircraft. No fleet total is available while any required release is unknown.|
|Customer view|Select Clean view or open `/customer` for a printable projection. Only the customer endpoint is requested there. The application itself still exposes other endpoints to anyone with workspace access. Do not use this route as an external security boundary.|
|Quality|Check inspection appointments, staffing and all required predecessors. The next-shift plan does not prove current physical readiness.|
|Supply chain|Choose Receipt now for PK-317. The hypothetical receipt makes a sixth aircraft forecastable but delays two other releases. Examine displaced work. This calculation does not confirm a receipt.|
|Support desk|Filter by missing receipt, production hold or dependency. Follow a blocked release back to its root, then open the linked job or submit a report.|
|Engineering|Review the two discipline queues. A proposed predecessor must finish before the target starts. Adding a duplicate or cyclic edge and removing an absent edge are rejected. Select Review for an ambiguous conflict. Industrial engineers see observed elapsed minutes against the job's planned duration.|
|Performance|Compare pooled standard minutes, verified relief and the unearned gap. Select a team to see history alongside today's key jobs. Current stops cannot establish why a prior shift missed its target.|
|Scale replay|Choose an initial, quiet, busy, late, removal, fallback or recovery cut. Review all three timings and, when attached, search individual bookings by operation, aircraft or person ID.|
|Data sources|See ownership of each fact, the schedule revision, API contract and discovery links.|

### Score and priority

The demonstration follows the earlier team scoring method. It uses a separate synthetic ledger of closed shifts, independent of future placements and local reports. Sum standard person-minutes before calculating. B is the frozen obligation including approved additions, E verified relief, P earned planned minutes, X eligible extra work and S deliberate out-of-sequence minutes. With net obligation D = B − E the score is

```text
60 × min(1, (P + X) / D) + 40 × P / D − 10 × S / B
```

Clamp to 0–100 and round half up once to one decimal. Missing evidence or no net obligation yields no score. The example scores 89.3 against a synthetic target of 90. Actual performance rules, eligibility for relief and attributed causality are unconfirmed. No individual scores are computed.

Operational priority sorts by aircraft late-hour rate, number of distinct downstream operations, start time and ID. The lead view uses scheduled time first. Do not add the rates of jobs on the same aircraft. The rate is exposure per additional late hour after the goal, not the savings from doing a specific job. This example uses constant synthetic curves through final release. The five receipt simulations solve and verify new schedules, retaining the same mandatory crew and slot pins. They compare newly placed jobs, changed shift assignments and later or lost releases. A change in known aircraft coverage prevents a fleet savings claim.

## Source ownership and integration

The authoritative evidence in this sandbox is the cutoff event stream and explicit model facts for scope, the verified solution for planned assignments, the synthetic shortage ledger for estimates, the confirmed receipt set for actual material availability and the independent historical ledger for scoring. The append-only SQLite journal is authoritative only for the simulation's reports and replies. A review disposition cannot approve a network change or modify a schedule. A production adapter would need independently authorized sources, identity, role checks, freshness controls, immutable acceptance records and the open rules in [CONSTRAINTS.md](CONSTRAINTS.md).

The default log is `results/reviews.sqlite3`. Set `--db` to isolate exercises. Workflows are scoped to a deterministic snapshot revision. UI polling refreshes journals every 15 seconds while visible outside a dialog. Journal times use the actual recording clock. Plan times use the synthetic UTC clock. Reviews progress from Reported to In review, then Accepted or Declined and Closed. Needs detail sends the matter back for a Reported reply. Decisions remain visible in My work. No messages are sent externally.

### REST v1

The application serves OpenAPI at `/openapi.json`. All paths below use the `/api/v1` prefix. Requests with bodies use JSON.

|Path|Contract|
|---|---|
|GET /snapshot, /sources|Verified projection or source catalog with cutoff and revision.|
|GET /jobs, /dispatch|Filter by aircraft, team, status or exact person. Dispatch restricts results to the verified next shift.|
|GET /jobs/{id}|Operation, aircraft, dependencies and root-cause paths.|
|GET /fleet, /customer, /shortages, /performance|Role projections. Customer omits internal costs, crews and review notes. Null finishes and penalties indicate unknowns.|
|GET /reference|Read-only benchmark with scene, status, q and offset filters. Page size 25. Kept separate from shift evidence.|
|GET /reviews, /events, /handoffs|Review threads, incremental review journal after integer cursor `after`, or crew handoff journal.|
|POST /reviews|New issue with revision, job, actor, kind and note. Precedence needs related ID and optionally relation. Duration may include integer observed minutes. Reply with revision, ticket, version, actor, state and note.|
|POST /handoffs|Send revision, job, assigned actor, state and version. Start with version 0 and Acknowledged. Next use the last event ID and Completion reported. Retraction returns to Acknowledged. Stale versions return HTTP 409.|
|POST /ask|Question and optional prior context ID. Returns answer, evidence links, context, source and revision.|

For example, to follow a release into its dependency network:

```sh
curl -s http://127.0.0.1:3000/api/v1/jobs/WO-4111
curl -s http://127.0.0.1:3000/api/v1/ask -H 'Content-Type: application/json' -d '{"question":"Why is WO-4111 blocked?"}'
curl -s http://127.0.0.1:3000/api/v1/ask -H 'Content-Type: application/json' -d '{"question":"Which part?","context":"WO-4111"}'
```

Ask FOCUS uses deterministic graph traversal and keyword matching. It can follow a job to predecessors, material evidence and its aircraft, explain a team score, search a crew name, or show a receipt simulation. It has no external model, arbitrary database access or authority to change evidence.

### Agent clients

- **MCP** uses the Model Context Protocol over stdio. With `mcp==1.29.0` installed, configure a client to run `python /absolute/path/to/agent_stdio.py`. Read-only tools are `trace_job`, `lead_assignments` and `ask_focus`. JSON resources are `fgi://snapshot/customer` and `fgi://snapshot/sources`. This process regenerates the same deterministic snapshot and excludes local journal writes.
- **ACP** means Agent Communication Protocol here. The HTTP process supports GET `/ping`, `/agents`, `/agents/fgi-guide` and synchronous POST `/runs` with one plain-text question. Streaming, stored runs, cancellation, sessions and other ACP variants are outside this subset. No external agent endpoint is contacted.

```sh
curl -s http://127.0.0.1:3000/runs -H 'Content-Type: application/json' -d '{"agent_name":"fgi-guide","mode":"sync","input":[{"role":"user","parts":[{"content_type":"text/plain","content":"What if PK-317 arrived now?"}]}]}'
```

### Verification

Run `python -m unittest -v` for the standard-library suite. Optional checks below require their own local dependencies and permission for loopback or subprocess communication. Use separate virtual environments if SDK dependency ranges differ.

```sh
# Playwright 1.62.0 and Chromium. Override CHROMIUM if necessary.
python check_ui.py
# Optional complete reference artifacts
python benchmark.py --out results/repeat
FGI_REFERENCE=results/repeat python check_ui.py
python workspace.py --reference results/repeat
# MCP 1.29.0
python check_mcp.py
# acp-sdk 1.0.3
python check_acp.py
```

The 50k read-only view audits the matched report and hashes, rebuilds normalized facts for the chosen cut and independently rechecks the saved full forecast and HTML board before exposing job pages. The interactive role fixture and benchmark use distinct clocks and identifiers. The measured offline benchmark time in [RESULTS.md](RESULTS.md) excludes this new web interface.
