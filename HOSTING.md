# FGI interface review on Vercel

The hosted application presents verified synthetic replays. It has no operational credentials, external feeds, paid runner setup, scheduled jobs or production write path. GitHub workflows are unchanged. The deployment must use the FGI repository and a separate FGI project. The older full-work-in-progress project is outside the release.

## What to try

The [11:17 walkthrough](https://focus-fgi.vercel.app/walkthrough.html) follows the heavy shift through close. Its [Command center section](https://focus-fgi.vercel.app/walkthrough.html#command) begins at 5:20 and the [integration chapter](https://focus-fgi.vercel.app/walkthrough.html#integrations) begins at 8:44. **Fleet guide → Video QR code & shift card** displays the code at a desktop. The [printable card](web/shift-card.pdf) includes the same QR and five clickable chapter links.

Choose a role on the [Fleet plan](https://focus-fgi.vercel.app/?cut=busy#outlook) and open **Practice a shift**. The [role guide](WORKSPACE.md#your-first-shift) explains how to change or clear the view. The picker is temporary personalization. It never authenticates a visitor, gives review authority or restricts access to internal routes. Keep this deployment synthetic.

The root opens the Eastern heavy-shift example. On phones, **More** and the menu button open links for the selected fleet. Change the cutoff and check the lead board, Quality, customer visits and Run times against it. **Team reasons** and **Performance** follow the selected reporting group. Use **12-aircraft overview** to open the separate UTC role exercise.

|Visit|What to check|
|---|---|
|`/?cut=busy&view=command#outlook`|Seven current follow-ups, latest original close, held-open fleet price, risk assumptions and whether coverage changed.|
|`/?cut=busy&view=command&panel=interventions&trial=A14-0001#outlook`|Assigned crew, target time, synthetic support signal, suggested Fulfillment route and an editable empty report.|
|`/?cut=busy&view=command&panel=impact&trial=supplier-SIM-LONG#outlook`|The original ECD adds 81,600 modeled fleet units to the tested alternative. No proposal changes today’s assignments.|
|`/?cut=busy&view=command&panel=risk&tail=A29#outlook`|Nine illustrative joint paths, hold weight, P50 and P90. Change to the correction cutoff to see unknown fleet prices.|
|`/?cut=busy#outlook`|Full projected fleet, lower and higher aircraft costs, the supplier warning and the frozen lead board|
|`/?cut=busy&view=parts#outlook`|Feb 12 original ECD and Jan 23 scheduling date. Choose linked SOIs, inspect a job and go back.|
|`/?cut=late&view=parts#outlook`|Jan 10 supplier revision, a separate overdue part and an unpriced aircraft|
|`/?cut=removal&view=parts#outlook`|Actual arrivals and the unchanged history of the earlier estimates|
|`/?cut=busy&view=tracker#outlook`|Open commitments throughout the shift. Compare the last few minutes with the opening ECDs.|
|`/?cut=busy&view=inspections#outlook`|Open Quality. Look up an issued tag, trace it to the shift evidence, then follow the remaining reserve through write-up completion.|
|`/visits.html?cut=quiet&timeline=outlook`|Compare current and forecast customer visits. The customer page requests its own restricted response. The synthetic host has no customer authentication.|
|`/?cut=busy&view=blockers#outlook`|Switch to the open shift, log a reason and see who still needs to respond. Use the two engineering queues for a missing link and Fulfillment for a part or search. Try an export.|
|`/?cut=busy&view=training#outlook`|Find a scarce credential and inspect eligible training candidates and affected jobs. Training recommendations confer no qualification.|
|`/?cut=recovery&view=results#outlook`|Shift, day or inclusive-range results by reporting unit|
|`/#overview` and `/#mechanic`|UTC role exercise with synthetic engineering feedback and a handoff|
|`/customer`|The narrower customer lookahead. Only its public projection is requested.|

### Check the app revision

Open [Run times](https://focus-fgi.vercel.app/analytics) and select the build link below the title. **App commit** identifies the code serving the request. **Measurement commit** identifies the code used to time and verify the selected scheduler. Both are separate columns in the CSV. Compare the full app commit with the GitHub commit you meant to review. A deployment built from `main` may be older than the current tip.

Vercel supplies the source revision when its system Git variables are present. The offline Connect packager writes a single checked Git SHA to `review-commit.txt`. The app returns only a recognized origin label and a valid SHA in `X-FGI-Release`. The local development workspace can lack this header. In that case the app commit is unavailable and the CSV fields are blank. No request parameter or incoming header can set the value. No branch lookup or third-party script runs in the browser.

## Video and QR handoff

Keep `walkthrough.html` stable when refreshing the lesson. Both the PNG and the printed QR encode `https://focus-fgi.vercel.app/walkthrough.html`. That public destination contains only synthetic examples. It has no session, job, team or identity parameters. The player waits for a tap before playing with sound. A chapter link such as `walkthrough.html#tracker` opens the lesson at that chapter. The transcript is in the HTML so the instructions remain readable with media blocked.

The player, script, stylesheet, poster, movie, captions and handouts are same-origin files under `web/`. The app does not load the movie on a board read. Vercel serves it as a static asset outside the Python bundle. The local and Connect handlers stream single byte ranges in chunks of at most 256 KiB. Test range requests through the actual internal proxy before issuing cards. No streaming service or speech API is required. The recording uses an offline synthetic English voice (Kokoro-82M, `af_heart` via kokoro-onnx). Model weights and capture tools are outside the deployment.

For a private edition, replace both QR images and the links in the PDF with reviewed internal addresses before distribution. Update the public-site wording in Help and on the video page. Re-record in a clean synthetic tab if the screens, shift evidence or role policy change. Keep the player links relative to the Connect mount. Preserve the portrait H.264/AAC fast-start MP4, visible captions, timed VTT and matching transcript. Test all chapter links before updating the reviewed file hashes in `test_walkthrough.py`. Scan the PNG, the displayed code in Help and prints of the PDF. Confirm that they reach the same approved page on a phone with sound enabled. The web tests use browser engines and viewport sizes. They cannot verify a physical camera, speaker or private network.

## Review data

Only use synthetic examples. Do not enter personal, proprietary or production information. Standard HTTP requests still reach the host. This public exercise does not provide operator authentication or a multi-user coordination service.

Each tab keeps its validated handoffs and review proposals in `sessionStorage`. The host replays those submissions against a fresh temporary log for each interaction and discards that log after the response. Other visitors cannot read a shared event store. The hosted API rejects direct writes to `/reviews` and `/handoffs`. The demo UI uses a bounded simulation endpoint. Changing an assignment or a price is never an available action. Choose **Reset trial** from a feedback or handoff panel to clear the tab. Browser storage restrictions can limit retention to the current page. The local workspace still uses its original append-only journal.

An empty hosted tab starts without downloading two blank logs. A returning tab requests both lists in one validated read. If a saved trial is out of date, corrupt or temporarily unavailable, use **Retry** to preserve it. **Reset trial** requires confirmation. Canceling leaves the original contents in the tab. A failed load cannot display a partially restored list.

## Build and verify

`vercel.json` serves `web/` and rewrites the versioned API, schema and agent requests to `api/index.py`. The single Python function uses the standard library and reads the committed synthetic evidence. The Linux runtime needs IANA time zones. The external scheduling and browser benchmark dependencies in `requirements-fleet.txt` are only needed to regenerate the study and execute browser and JSON Schema checks. A status of ready on the host is a different measurement from the scheduler’s 15-minute gate.

```sh
python -S -m unittest -q test_hosted
python -B -S -m unittest -q test_first_shift test_walkthrough
ffprobe -v error -show_streams -show_chapters -show_format web/walkthrough.mp4
ffmpeg -nostdin -v error -xerror -i web/walkthrough.mp4 -f null -
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_walkthrough.py --connect
ENGINES=chromium WIDTHS=390,1440 python check_walkthrough.py --url https://focus-fgi.vercel.app
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_hosted.py
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_roles.py
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_roles.py --connect
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_blockers.py --shared
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_training.py
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_fleet_inspections.py --connect
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_fleet_navigation.py --connect
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_run_times.py --connect
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_run_times.py --connect --timeline economics
```

The second command starts a loopback-only instance of the same handler with Vercel-style rewrites. The Run times rehearsals follow the complete trip from each fleet through the nested Connect path, CSV export and back to the same shift. They inject a synthetic release marker so the test can check the separation between the application revision and the recorded solver revision. To validate the actual release, run `python check_hosted.py --url https://your-fgi-origin` with the deployed origin. This checks the root, original and applied date, full board identity, preview isolation, customer view, handoff, feedback and reset. Use the deployment's exact Git revision, verify that the selected project is FGI, and retain the prior ready deployment before any later release.

## Source checks for job drill-downs

Seven compressed, synthetic input snapshots under `evidence/job-network` mirror the normalized physical inputs of the held-out replays. Each opening checks the entire uncompressed byte stream against the recorded source ID from the experiment. The read model keeps only facts needed to follow jobs, inspection work, shared constraints and completed predecessors. It reconciles open work across the full source separately from eligible work in the forecast, applies the arrival history through that cutoff, then checks conditional work against the frozen assignments.

A missing or rejected file triggers reconstruction and independent verification from the original source. A failed rebuild leaves the detail unavailable. This lookup cannot issue assignments or replace the scheduling verifier. Its read times measure a job detail under local conditions, outside the pre-shift board timing.

```sh
python -S build_network.py --verify
python -S check_network.py
```

The first command regenerates the source and checks every job and related fact against each snapshot. The second compares every job trace, in both timelines, with fresh reconstructions of the selected plans. Use `python -S build_network.py --build results/new-job-network` to prepare a new set in an empty location.

## First load of a team or part

The offline worker builds 14 compressed projections, one for each timeline and cutoff. Each contains the complete ordered SOI list for filtering and paging, team membership at opening, group totals and crew statistics. The tracker reads frozen assignments, predecessor links and opening crew preferences from that plan, then computes progress and material availability at the selected minute. ECD projections also include the initial linked SOIs for each part and their network details. A person can switch from a shift to a team or inspect an ECD without waiting for a second reconstruction of every job. Filters still select over the complete SOI population. Penalties, board contents, completion evidence and reporting rules come from their original sources.

`fleet_views.py` checks the pinned inventory, the complete decompressed projection, the exact selected result row, the underlying archive and the original network file. Missing or rejected data takes the original checked route. A failed reconstruction leaves the result unavailable. The index contains no action, role, credential, user note, adjusted score or material clearance authority. In a private deployment generate projections **after** verification, associate them with an immutable plan and source version, and enforce access rules before selecting or exporting records. Keep the team journal separate.

```sh
python -B -S build_openings.py --verify
python -B -S -m unittest -q test_fleet_views test_fleet_organization test_package_connect
```

The first command reruns both complete scheduling decisions, then regenerates every read projection from original artifacts. For each cutoff it compares all job rows, membership, part paths, traces and group totals. The reported read times exclude the network and browser. The separate pre-shift benchmark always uses complete desktop and phone readback.

On first opening a published shift, the reader compares the complete source reports, decision files, registered benchmark implementation and decision checks with the two offline study fingerprints in `STUDIES`. Any difference requires a fresh decision audit. The browser, Ask FOCUS and the protocol readers can reuse the same verified decision on that exact match. They still check the price certificates against the complete reports, join each plan to its evidence and recompute the requested comparisons. The scheduling commands, archive checks and command-line decision tables always run the original audits. The reason log uses the frozen direct links only to suggest possible delays at close. Each report requiring graph evidence still checks the underlying network. To reproduce the decision fingerprints alone use `python -B -S build_openings.py --decisions`.

For a new synthetic study run `python -B -S build_openings.py --build results/new-openings` with a new destination. Review the decisions and independent file replays before copying the output to `evidence/shift-views/`. After a successful review update `STUDIES` and `INVENTORY` in `fleet_views.py` from the verified fingerprints. Rerun the verification and browser tests from the new commit.

### Switching between saved plans

Each warm Python worker keeps up to seven entries in each of three read caches. These cover the verified team and SOI view, the frozen opening, and the checked dispatch bytes. The two timelines share the budget. The least recently used entry is evicted when a new one needs space. An evicted shift can always be read and checked again. Seven is the number of saved synthetic cutoffs, independent of the forecast horizon.

The caches fill on demand. They keep their original keys and verification checks. The tracker still computes the selected minute and organization on each request. A new worker starts cold. No shared session, journal, user-specific response or new permission is introduced.

Within a verified opening, repeated crew lists and labels share immutable values. A forecast page receives its own lists. The opening also keeps references to its committed rows in their original order. Only committed rows have a crew preference. This lets protected, critical, unknown-slack and development searches filter just those assignments. Other searches retain the full forecast, including blocked and conditional work. A preference on an uncommitted row or a missing preference on an assignment rejects the saved view and triggers the original checked read.

Run three independent trials from a checked stage in a fresh directory. To compare another revision, stage its checkout separately and point the same benchmark script at that stage.

```sh
python -B -S package_connect.py --stage results/history-review
python -B -S package_connect.py --check results/history-review
script="$PWD/experiments/history_reads.py"
(cd results/history-review/fgi-review && for run in 1 2 3
do
    python -I -S -B "$script" || exit 1
done)
```

The benchmark opens 21 distinct responses across seven ECD snapshots. Those responses must match the original release fingerprint. Eight concurrent readers then make 84 interleaved dispatch, protected-work and Assembly tracker requests. Every response must match its reference body and release header. Compare the median of the three per-trial `p95_ms` values. Keep `warmup_s` and peak worker memory separate. These local WSGI measurements exclude network and browser time. They do not measure solving a shift or a hosted service guarantee.

## Kiro transfer and Posit Connect rehearsal

For an independently deployed application and Python API, follow [POSIT_API_HANDOFF.md](POSIT_API_HANDOFF.md) and [the routing examples](web/guide/connect.html#split). Prefer two protected paths on the same origin when both can authenticate the viewer. The staged Python review uses one mount. Publishing the static API documentation separately does not create a second service.

The [isolated private service](service_lab/README.md) is a synthetic reference implementation in the full source archive. The public web handler and the staged Connect review do not mount it. `web/api-docs/service-openapi.json` documents that separate service while `openapi.json` describes the demo. The two specifications travel together in the guide and API-only bundles. Do not substitute the private contract at the public base URL.

Run `ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python -Bu check_decisions.py --connect` for the nested prefix and omit `--connect` for the root path. On an existing synthetic review, use `python -Bu check_decisions.py --url https://focus-fgi.vercel.app`. The script checks live decision links without submitting any reports. The offline Connect profile additionally compares all four panel payloads between simultaneous and serial reads. It excludes authentication, network transfer and presentation.

The integration guide starts at `/guide/index.html`. The standalone HTTP, MCP and ACP reference is `/api-docs/index.html`. `python -S build_guide.py` renders the shared templates and data dictionary from the declared records, SQLite DDL, checked-in constraints and OpenAPI schema. Use `--check` to detect stale exports or unexpected public files. The build process reads only repository-owned synthetic contracts.

|Artifact|Purpose|
|---|---|
|`web/guide/kiro-kit.zip`|Extract locally for the HTML chapters, CSV, JSON, disabled MCP template, SQL examples, private prompts and standard-library rehearsal scripts. The application source transfers separately.|
|`web/guide/guide-site.zip`|Extract for a static Connect content directory with local documentation and public kit downloads.|
|`web/api-docs/api-docs.zip`|Independent static API reference and machine-readable OpenAPI document.|
|`connect_review:app`|Optional WSGI entry point for a synthetic, tab-isolated rehearsal under a Connect content prefix. No scheduler is invoked on page load.|

```sh
python -S build_guide.py --check
python -S -m unittest -q test_migration test_guide test_connect_review test_hosted
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_guide.py
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_guide.py --bundle
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_hosted.py --connect
python -S connect_review.py --prefix /content/demo-fgi --port 3081
```

Open `http://127.0.0.1:3081/content/demo-fgi/` for the rehearsal. The tests use the actual WSGI callable, a temporary loopback mount and the measured synthetic plan. The bundle test extracts the kit into a temporary folder, serves it on loopback and rejects external browser requests.

Keep the live application and source adapters in a private project. Connect needs its own authorization, a durable shared store, a separately controlled planning worker, real source watermark checks and actual end-to-end measurement. A browser-tab demonstration cannot authorize work or coordinate users. Posit advises against SQLite on network-mounted content home directories. Use the direct content URL since the review denies framing. See `web/guide/connect.html` for the implementation and approval checklist.

## Offline Posit Connect transfer

Use CPython 3.12 with time zone data and a reviewed full Git release. Use a new destination. The staging script reads a fixed list of committed files from `HEAD`. It refuses to substitute a smaller pilot, local results or an uncommitted file. It imports the staged application with `-I -S -B`, runs WSGI read checks, verifies fourteen board hashes across both studies, checks the heavy shift and compares every staged byte to the selected commit. No publishing client is needed for this step.

```sh
python -S -m unittest -q test_package_connect test_connect_review
python -S package_connect.py --stage results/posit
python -S package_connect.py --check results/posit
```

To estimate the cost of serving a saved shift, run `python -S package_connect.py --profile results/posit > results/reads.json`. Use a transfer that has passed the checks above. The profiler verifies staged files before and after a new isolated CPython process. It checks the 50,000-job case and board hash, then compares all response bytes across first and warm requests. It exits on any mismatch. Keep the report outside the transfer.

- `import_s` covers importing the application. `first` includes the first heavy-shift summary and complete board GETs. `warm` repeats both. The CPU, OS, filesystem cache and available memory can change timings.
- `first_parallel_roles` uses four overlapping requests in one worker for the tracker, parts, a team forecast and closed performance. Compare with `warm_serial_roles` and `warm_parallel_roles`. The report also includes both method studies and run history. Per-request measurements include WSGI validation. Batch wall times include response hashing and thread setup.
- `peak_worker_mib` is the worker's cumulative resident high-water mark on Linux or macOS. Budget for multiple processes, authenticated sessions, additional libraries and safety margin. Recheck actual platform limits in the private environment. These local reads exclude network, authentication, the hosting proxy and browser rendering. They measure neither production capacity nor scheduler readiness.

For a local Python manifest, use a separate approved client environment. The following POSIX example uses Posit CLI 0.3.0 with rsconnect-python 1.34.1.

```sh
posit connect write-manifest api --entrypoint connect_review:app --python "$(command -v python)" results/posit/fgi-review
python -S package_connect.py --check results/posit
```

Recheck from the same trusted commit after transfer. The inventory records the release commit and file digests. An optional CLI manifest is verified separately. Keep the inventory outside the site. Only `fgi-review/` is an application. The independent `fgi-guide/` and `fgi-api-docs/` directories are static HTML. Run local experiments outside these staged directories. Changing the publishing client may require reviewing manifest format changes.

See the [step-by-step Connect guide](https://focus-fgi.vercel.app/guide/connect.html#stage) for the administrator handoff. No Connect server, account, database or production identity is required for local checks.
