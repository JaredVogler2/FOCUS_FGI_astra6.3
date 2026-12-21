# FGI interface review on Vercel

The hosted application presents verified synthetic replays. It has no operational credentials, external feeds, paid runner setup, scheduled jobs or production write path. GitHub workflows are unchanged. The deployment must use the FGI repository and a separate FGI project. The older full-work-in-progress project is outside the release.

## What to try

The root opens the Eastern heavy-shift example. On phones, **More** and the menu button open links for the selected fleet. Change the cutoff and check the lead board, Quality, customer visits and Run times against it. **Team reasons** and **Performance** follow the selected reporting group. Use **12-aircraft overview** to open the separate UTC role exercise.

|Visit|What to check|
|---|---|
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

## Review data

Only use synthetic examples. Do not enter personal, proprietary or production information. Standard HTTP requests still reach the host. This public exercise does not provide operator authentication or a multi-user coordination service.

Each tab keeps its validated handoffs and review proposals in `sessionStorage`. The host replays those submissions against a fresh temporary log for each interaction and discards that log after the response. Other visitors cannot read a shared event store. The hosted API rejects direct writes to `/reviews` and `/handoffs`. The demo UI uses a bounded simulation endpoint. Changing an assignment or a price is never an available action. Choose **Reset trial** from a feedback or handoff panel to clear the tab. Browser storage restrictions can limit retention to the current page. The local workspace still uses its original append-only journal.

An empty hosted tab starts without downloading two blank logs. A returning tab requests both lists in one validated read. If a saved trial is out of date, corrupt or temporarily unavailable, use **Retry** to preserve it. **Reset trial** requires confirmation. Canceling leaves the original contents in the tab. A failed load cannot display a partially restored list.

## Build and verify

`vercel.json` serves `web/` and rewrites the versioned API, schema and agent requests to `api/index.py`. The single Python function uses the standard library and reads the committed synthetic evidence. The Linux runtime needs IANA time zones. The external scheduling and browser benchmark dependencies in `requirements-fleet.txt` are only needed to regenerate the study and execute browser and JSON Schema checks. A status of ready on the host is a different measurement from the scheduler’s 15-minute gate.

```sh
python -S -m unittest -q test_hosted
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_hosted.py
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

## Kiro transfer and Posit Connect rehearsal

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
