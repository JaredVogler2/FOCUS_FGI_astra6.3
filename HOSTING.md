# FGI interface review on Vercel

The hosted application presents verified synthetic replays. It has no operational credentials, external feeds, paid runner setup, scheduled jobs or production write path. GitHub workflows are unchanged. The deployment must use the FGI repository and a separate FGI project. The older full-work-in-progress project is outside the release.

## What to try

The root opens the Eastern heavy-shift example. The primary navigation also opens the smaller UTC role exercise. Keep each exercise on its own timeline.

|Visit|What to check|
|---|---|
|`/?cut=busy#outlook`|Full projected fleet, lower and higher aircraft costs, the supplier warning and the frozen lead board|
|`/?cut=busy&view=parts#outlook`|Feb 12 original ECD and Jan 23 scheduling date. Choose linked SOIs, inspect a job and go back.|
|`/?cut=late&view=parts#outlook`|Jan 10 supplier revision, a separate overdue part and an unpriced aircraft|
|`/?cut=removal&view=parts#outlook`|Actual arrivals and the unchanged history of the earlier estimates|
|`/?cut=busy&view=tracker#outlook`|Open commitments throughout the shift. Compare the last few minutes with the opening ECDs.|
|`/?cut=recovery&view=results#outlook`|Shift, day or inclusive-range results by reporting unit|
|`/#overview` and `/#mechanic`|UTC role exercise with synthetic engineering feedback and a handoff|
|`/customer`|The narrower customer lookahead. Only its public projection is requested.|

## Review data

Only use synthetic examples. Do not enter personal, proprietary or production information. Standard HTTP requests still reach the host. This public exercise does not provide operator authentication or a multi-user coordination service.

Each tab keeps its validated handoffs and review proposals in `sessionStorage`. The host replays those submissions against a fresh temporary log for each interaction and discards that log after the response. Other visitors cannot read a shared event store. The hosted API rejects direct writes to `/reviews` and `/handoffs`. The demo UI uses a bounded simulation endpoint. Changing an assignment or a price is never an available action. Choose **Reset trial** from a feedback or handoff panel to clear the tab. Browser storage restrictions can limit retention to the current page. The local workspace still uses its original append-only journal.

An empty hosted tab starts without downloading two blank logs. A returning tab requests both lists in one validated read. If a saved trial is out of date, corrupt or temporarily unavailable, use **Retry** to preserve it. **Reset trial** requires confirmation. Canceling leaves the original contents in the tab. A failed load cannot display a partially restored list.

## Build and verify

`vercel.json` serves `web/` and rewrites the versioned API, schema and agent requests to `api/index.py`. The single Python function uses the standard library and reads the committed synthetic evidence. The Linux runtime needs IANA time zones. The external scheduling and browser benchmark dependencies in `requirements-fleet.txt` are only needed to regenerate the study and execute browser and JSON Schema checks. A status of ready on the host is a different measurement from the scheduler’s 15-minute gate.

```sh
python -S -m unittest -q test_hosted
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_hosted.py
```

The second command starts a loopback-only instance of the same handler with Vercel-style rewrites. To validate the actual release, run `python check_hosted.py --url https://your-fgi-origin` with the deployed origin. This checks the root, original and applied date, full board identity, preview isolation, customer view, handoff, feedback and reset. Use the deployment's exact Git revision, verify that the selected project is FGI, and retain the prior ready deployment before any later release.

## Source checks for job drill-downs

Seven compressed, synthetic input snapshots under `evidence/job-network` mirror the normalized physical inputs of the held-out replays. Each opening checks the entire uncompressed byte stream against the recorded source ID from the experiment. The read model keeps only facts needed to follow jobs, inspection work, shared constraints and completed predecessors. It reconciles open work across the full source separately from eligible work in the forecast, applies the arrival history through that cutoff, then checks conditional work against the frozen assignments.

A missing or rejected file triggers reconstruction and independent verification from the original source. A failed rebuild leaves the detail unavailable. This lookup cannot issue assignments or replace the scheduling verifier. Its read times measure a job detail under local conditions, outside the pre-shift board timing.

```sh
python -S build_network.py --verify
python -S check_network.py
```

The first command regenerates the source and checks every job and related fact against each snapshot. The second compares every job trace, in both timelines, with fresh reconstructions of the selected plans. Use `python -S build_network.py --build results/new-job-network` to prepare a new set in an empty location.
