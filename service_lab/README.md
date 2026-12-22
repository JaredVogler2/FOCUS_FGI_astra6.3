# Private FGI service rehearsal

This is a synthetic reference for the private coding team. Run it locally in the full source checkout. The hosted review, the Connect sample and the public role picker have no route to this service. All personnel, assignments, reports, tariffs, source marks and dates in this exercise are fixtures.

Start with the [two API contracts](../web/guide/api.html#service-lab) and [field dictionary](../web/guide/catalog.html). The [private specification](../web/guide/service-openapi.json) stands alone. Keep its base address separate from the web demo. There is no identity provider, database connector, broker, external agent connection or LLM in this package.

## What this adds to existing interfaces

| Need | Synthetic application | Rehearsal and production handoff |
|---|---|---|
| Explain a cost or finish | Read-only `outlook/decisions`, `fleet_decisions` and Ask FOCUS | Validate the same calculation under a published revision and server clock. Keep weights synthetic until prospective testing supports them. |
| Share a shift | The public preview retains reports in one tab. A local exercise can share its journal. | Two trusted subjects can see the same approved scope on one host. Server grants authorize every action. Replace the fixture directory and journal before using operational data. |
| Subscribe to changes | Direct queries select a replay cutoff. | Poll a durable, ordered cursor. Invalidate cached results on withdrawal. Use a unique stream identity per site and environment in the private implementation. |
| Recover safely | Saved examples show full rebuild and fallback evidence. | An isolated worker reconstructs evidence and publishes one immutable opening by generation. Stale writers fail. A withdrawal closes dispatch until verified recovery. |
| Restrict agent reads | The demo intentionally exposes synthetic roles and test IDs. | The restricted MCP and ACP launchers use the same authority boundary as HTTP. Machine results exclude personnel, user notes and score adjustments. |

## Reproduce without an enterprise system

Use CPython 3.12 with IANA time zones. Run from the repository root. The first group uses the standard library. Each test or load script uses a temporary local database. The CLI example uses a fresh local directory under the ignored results folder. Do not reuse a rehearsal directory for another release.

```sh
python -B -S -m unittest -v test_service_lab
python -B -S check_service_load.py
mkdir -p results/lab
python -B -S -m service_lab.worker results/lab/release.db --scene busy --initialize --expected 0
python -B -S -m service_lab.worker results/lab/release.db --scene late --expected 1
python -B -S -m service_lab.worker results/lab/release.db --scene late --expected 2 --withdraw
python -B -S -m service_lab.worker results/lab/release.db --scene late --expected 3
```

The first run publishes generation 1. The second publishes the adjacent cutoff as generation 2. The withdrawal is generation 3. A manager can inspect the reference to the historical busy board while generation 3 is withdrawn. No previous shift can dispatch in its place. Generation 4 serves the fully checked late board again. Its missing economic term for A26 still withholds the full fleet total.

With approved optional packages, the following exercises use `jsonschema==4.26.0`, `mcp==1.29.0` and `acp-sdk==1.0.3`. Run the protocol test with local loopback available. It starts a temporary listener on an ephemeral port, an isolated stdio process and no external clients. Use the dependencies your organization approves. Neither the API service nor the web review requires these SDKs just to start.

```sh
python -B check_service_contract.py
python -B check_service.py
```

The load exercise starts two independent processes, each with four reader threads. It checks a duplicate submission, an exact board census, per-person scope, redaction, stable responses, traces and outbox counts. The 64 measured warm requests cover an eight-request mix including all four command panels. These are local WSGI reads with serialization, audit and decoding. They exclude the solver, external network, login and browser. Run `package_connect.py --profile` separately on the reviewed Connect bundle. Test the complete pull-to-usable-board limit again in the intended environment.

## Publish or refuse

1. **Choose the physical cutoff.** Site-local time determines entry. The 22:00 third shift belongs to tomorrow for reporting. It does not admit tomorrow’s scheduled unload. The fixture clock is UTC epoch minutes. Real adapters must preserve source precision and prove time-zone treatment.
2. **Prove the sources.** `manifest.checkpoints` generates four complete-through marks from the fixture. Scope and constraints, roster and assumptions, material availability and penalty terms need independent evidence privately. Require owner-provided sequence or change coverage, extraction and schema revisions, overlap for late corrections, deletions, and a known-through instant. Reject mixed cuts. A maximum business timestamp is insufficient.
3. **Verify away from the web request.** `worker.fixture` reconstructs the raw synthetic inputs. `worker.verify` binds forecast, physical clearance, active holds, conditional work, source reference, all board cells and HTML digest. A changed artifact, incomplete reference, missing evidence or failed ordinary-cycle gate cannot replace the incumbent. The worker rechecks an archived solved case. Use the real cycle worker to collect data and solve in private.
4. **Commit one generation.** Verify first. Then take the writer transaction, check the expected epoch and clock again, insert the manifest, audit and outbox record, and commit together. A repeat of an identical verified opening is a recheck, never a second plan. A withdrawal blocks active reads. Reverify to recover. Never fill a shift gap by forwarding yesterday’s assignments.
5. **Keep enrichment separate.** The optional post-forecast study has its own revision. Unavailable analysis cannot produce a quote. A late study cannot modify the original dispatch or score. Preserve initial build, normal, ordinary fallback and exceptional recovery durations separately. Measure from the earlier of first pull or cutoff through complete authorized on-device read-back. Record forecast and optional analysis readiness separately.

## Bind identity at the server

`Service(store, model, grants, clock)` is the boundary for each transport. The arguments are server configuration. A client never supplies the grants, authenticated actor, database location, site clock or a publication command. The included models simulate a single site, two hard roster teams and a single grant per subject. The private directory must provide immutable subject IDs, effective assignment history, site, approved duties and role/organization combinations. Refresh on revocation. Test group or assignment changes under concurrent reads.

| Grant | Visible | Allowed action |
|---|---|---|
| Mechanic | Own frozen assignments, team interventions and team reasons, team close | Report or add an observation for an SOI assigned to that person at opening. |
| Lead | Team board, interventions, team reasons and relevant upstream ownership | Report, add an observation, acknowledge an owned prerequisite, or handle a routed lead review when independent. |
| Manager | Internal fleet views, authorized reports, original and reviewed score, audit | Report or add an observation. The manager grant cannot decide relief. |
| Technical desk | Routed records only | Confirm or decline for that desk. Recorded delays require both engineering groups to check full blockage. |
| Independent reviewer | Case details and review history | Decide only when policy permits. A reversal is another event. A former reporter or technical confirmer cannot decide the same case by changing grants. |
| Consumer | Redacted board, aggregate decisions and scenario evidence, status and change references | Read only. No notes, crew assignments by person, review decisions or audit access. |

`service_lab.http.Application` is a WSGI callable with no listener. Supply `REMOTE_USER` only through a trusted authenticated server path. Require the non-header boolean `fgi.write_authorized` from middleware after checking origin, anti-forgery protection and explicit write permission. Strip untrusted identity headers at the edge and deny any direct path around it. The tests deliberately reject browser-supplied identity and authorization lookalikes. The adapter sends private no-store responses.

A customer requires an independently authorized redacted customer projection. The consumer grant is for an internal machine and can see fleet economics. Do not route customer traffic through that grant. A view picker, BEMSID, free-text report, historical touch or chatbot statement has no authority to approve work, override certification or change a schedule.

## Consume a consistent release

Read `GET /api/v1/status`. Require `current`, a trusted site and a known source cut. Pin `publication`, `plan_id`, source `revision`, `forecast_revision`, `availability_revision` and the study revision for economic scenarios. Match the returned as-of time before combining intrashift counts or pages. Pin current scope, authority and log version for reviews. Check expiry and re-read status before presenting a multi-request result. Discard the entire selection on a changed revision, access loss or expired cutoff.

- For an internal data consumer such as a future BLACKBOX adapter, use versioned read models and the reference stream to index the latest permitted publication. Persist source lineage, scope and the query version together. Re-read after a correction.
- For a future NEO or NEXUS view, follow the same revision check for drill-downs. Choose one independently approved projection per consumer. No connection or approval for any named application is implied.
- For an agent, `service_lab.mcp_server.build` binds a trusted subject. Its read tools cannot change scope by optional identity arguments. The optional CLI fixes a synthetic consumer and a test clock at process launch. Keep it off shared listeners. ACP implements synchronous plain-text read requests only. The [LLM handoff](../LLM_HANDOFF.md) describes the separate approved-model pilot.

Poll `GET /api/v1/changes?after=0`. Each page has at most 50 references. Deduplicate by environment, site, stream and event ID. Process references and durable local cursor updates atomically. Persist `next_cursor` only on success. A filtered stream may skip IDs. A grant change needs a new authorized snapshot and cursor. A future broker relay needs retries, deduplication, bounded backlog, lag alerts, dead-letter recovery and a verified resnapshot protocol. The current outbox is pull-based. It sends no external messages.

## Report, review and correct

Read the current board and `GET /api/v1/reasons`. Use the returned `publication` as `epoch`, current `plan_id`, journal `version` and a fresh stable retry `key`. The [worked HTTP example](../web/guide/api.html#service-lab) uses the synthetic busy shift. Posting an observation cannot change the approved graph, schedule, completion signal or original score. To cite a prior assignment, set `event.opening` to its published shift. Authorization checks the frozen assignment. Keep the real observation minute and server record time distinct.

An identical authorized retry for the same actor and key on the same active publication returns its first serial. A different payload with the same key or an outdated version produces conflict. After a cutoff change, reload the current envelope and reconcile existing history before a new submission. Never replay blindly. One global journal version suffices for this exercise. Use scoped stream versions with transactional uniqueness for one approved relief per opening and SOI at scale.

Missing precedence routes to both engineering desks. Missing parts and search time route to Fulfillment. None of those cases grants relief. A partial operation release remains evidence only. Full predecessor completion still gates scheduling. The case engine checks adjacent close, original obligation, evidence, technical confirmation, independence and previous decisions before a qualifying adjustment. Read `GET /api/v1/results` to compare original and adjusted values.

## Private replacement checklist

- Keep this database off shared content drives. SQLite WAL demonstrates single-host transactions. A database administrator could modify the file. Replace it with controlled shared storage, server-side grants, independent retention, audit export, backup recovery and tested schema migration. Move growing histories to checked, versioned projections with replay from immutable evidence.
- Persist source high-water marks and verified output artifacts outside the web process. Rehearse missing feeds, schema drift, duplicate and late postings, failed fallbacks, clock changes, lost writers, stale cached answers, revocation and restore. Make withholding visible.
- Record API latency, connection pool saturation, authorization failures, backlog, drop or retry counts, storage growth, per-stage wall times and board read-back from a representative phone. Compare observed outcomes to the weighted scenarios over many closed cohorts before using forecast confidence operationally.
- Use only approved private infrastructure for credentials, source mappings, the data adapters, clock policy, role matrix, audit retention, messaging and the LLM gateway. Keep this public exercise synthetic.
