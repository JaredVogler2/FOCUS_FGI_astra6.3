# What FGI can reuse from Ad Astra

## What was reviewed

The public Ad Astra deployment contained one static HTML file. The retrieved bytes matched the file identifier from its deployment manifest. Vercel supplied no linked commit. Comparing it with the reference checkout at `99169b0f31034dbac62d20c24ec18779a8e9902c` produced one different embedded fleet-data line in `focus-app/docs/execution/dashboard/index.html`. The blocker, review and staffing interface code matched. The separate reference application contains additional server and grading logic. Its presence in source does not establish that it was running on the public preview.

The comparison used a read-only inspection. It did not build, restart or modify the reference application. The FGI implementation uses its own synthetic shifts, organization, scope, cost model and verified dispatch records.

|Reference area|Finding|FGI decision|
|---|---|---|
|Static work list and report form|A mechanic can report a cause and the responsible desk can acknowledge. The predecessor control offers existing, same-line predecessors.|Capture a missing edge with a proposed job key when known. Keep an anonymous reference open for investigation. Missing precedence cannot excuse a miss. Route it to both engineering groups, including when the prerequisite belongs to a different work group or aircraft.|
|Static claims view|The illustration describes independent approval but offers no action to decide a claim.|Make the workflow operable in a synthetic trial. Capture evidence, technical review, owner acknowledgment, decision and reversal against a frozen opening.|
|`performance/disruption.py` and the automatic blocker tests|The reference separates reported causes, excusal decisions and missed obligations. Corrections can invalidate earlier relief. Time evidence matters.|Automatically flag possible upstream delays. Require review for every adjustment. Withhold relief for unknown or contradictory evidence. Preserve the original result and never count one missed job twice.|
|`performance/score.py` and lifecycle tests|Period scores pool their underlying counts. A change in evidence can alter the applicable target.|Pool original person-minutes by credited shift and original organization. Display the adjusted figure beside the original and show the denominator calculation. Never use recognition points as workforce evidence.|
|Staffing view|The preview explains activation limits and alternative coverage. The fuller staffing view distinguishes demand, alternatives and qualification.|Prioritize work-package training using complete requirements and actual opening rosters. Keep certificates, signed proficiency and experience counts distinct.|
|Quality call board and routing|Predict a service need, assign a support queue and confirm who saw it.|Keep forecast inspection demand separate from a real call. A private implementation needs an authoritative call ID, acknowledgment and release timestamps before calculating service time.|

## Separating a reason from a valid adjustment

An original SOI is reconciled with the next snapshot. The local team log keeps manual observations alongside the closing fact. A missing part or time spent locating it goes to Fulfillment, with no relief. An unmodeled predecessor goes to both engineering groups with no relief. For a recorded dependency, a partial release stays in the reason log. The scheduler continues to require full completion of each finish prerequisite. Only the synthetic reviewer workflow can adjust an eligible whole miss.

## Test the workflow

Run `python -S -m unittest -q test_fleet_claims test_workspace`. With the browser environment configured, run `ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_blockers.py --shared`. See [the workflow](WORKSPACE.md#report-a-blocker-or-review-a-missed-assignment) for the scoring example.

## Decisions for the private environment

- Identify the authority for late starts, actual arrivals, quality access, tooling, approved downtime and workforce availability. A supplier date alone does not prove an unavoidable loss.
- Require distinct authorized people for reporting, engineering confirmation and relief decisions. Record access-controlled evidence references and corrections. Acknowledging work ownership neither assigns fault nor validates an excuse.
- Approve how much of an interrupted assignment can be excused, how to handle available alternative work, which evidence is timely, and who can reopen a decision. Until then the demonstration only handles a reviewed whole missed assignment. Its scores are operational examples, unsuitable for individual ratings.
- Validate and publish a corrected network through the controlled manufacturing process. Retain the proposed dependency, source revision and outcome for audit. Apply a validated revision at a future cutoff. Never edit the accepted shift in place.
