# Team reasons on a phone

These screens come from the 50,000-job arrivals-only test with synthetic roles. The ECD plan uses the same review rules and has its own frozen assignments. A lead can intervene during a shift without changing the opening list. The next cutoff supplies the completion evidence.

[Log a reason](#log-a-reason) · [Check the receiving desk](#check-the-receiving-desk) · [Close the shift](#close-the-shift) · [Run the shared test](#run-the-shared-test)

## Log a reason

Open **More → Team reasons** or **Blockers**. Choose **Go to open shift** for current work. Select the organization and SOI, then choose **Log reason**. Mechanics select an assigned BEMSID. Leads and managers can add their own observations to the same report. The log records who observed the issue, the observation time and when it was reported.

For a missing link, enter the proposed predecessor. Select **Partial release** if one completed operation made work possible on the floor. The report stays in the log. An existing finish-to-start link still requires completion of the entire predecessor SOI and any required wait. The scheduler never treats a partial-operation note as completion.

<img src="evidence/shift-form.png" width="320" alt="Mechanic reporting a partial release on a missing predecessor, with the observed time and both engineering recipients">

## Check the receiving desk

|Reason|Who gets the report|Effect on the score|
|---|---|---|
|Missing predecessor link|Manufacturing Engineering and Industrial Engineering|No adjustment, including after both engineers confirm.|
|Missing part or kit, time spent searching|Fulfillment|No adjustment.|
|Delay on an existing required predecessor|Both engineering desks and, when identified, the predecessor owner|Must show the whole assignment was blocked. A partial release or an unresolved release check prevents approval.|
|Inspection hold, tool unavailable or access restriction|Quality, Tool support or Production support respectively|Requires technical confirmation and independent review of the entire missed assignment.|
|Other|Shift lead|No adjustment.|

The left report shows the predecessor owner's acknowledgment and the two engineering responses. **0 of 90 minutes** was removed from the target. The right queue shows two separate feedback items sent to Fulfillment. Routing means adding an item to a review queue in the app. It does not email anyone, revise the network or assign a penalty to a different team.

<img src="evidence/shift-desk.png" width="310" alt="Both engineering desks on one report with zero minutes excused"> <img src="evidence/shift-fulfillment.png" width="310" alt="Fulfillment queue for a missing part and time spent searching, both marked feedback only">

## Close the shift

At **See last close**, each confirmed missed SOI gets one entry. The night shift beginning at 10 p.m. Eastern on January 1 is credited to January 2. In this deliberately sparse example 402 commitments yielded 19 confirmed completions and **383 misses**. Two have a team report, 181 have only an automatic predecessor signal and 200 still need a reason. These are test counts. A snapshot can prove a miss while leaving the cause unknown.

Use **No team report** to find both the 181 and the 200. A mechanic can add evidence throughout the shift. A lead can check the same SOI, filter by team or download the outstanding review queue. A manager can start from **Results**, select a credited period and open the matching assignments.

<img src="evidence/shift-no-report.png" width="310" alt="383 captured missed assignments with 381 still lacking a team report"> <img src="evidence/shift-followup.png" width="310" alt="Closed results with original and adjusted performance, a new conflicting observation and a link to the 381 assignments">

The warning on the right is from a **separate previously approved delay**. A later partial-release observation returns it to independent review. An explicit reversal restores the target. A valid adjustment reduces planned person-minutes once. It never adds earned work. This small change rounds to the same displayed tenth of a point. The original result stays visible.

## Run the shared test

With published study evidence and the browser dependencies in [Workspace verification](WORKSPACE.md#verification), run the following commands.

```sh
ENGINES=chromium WIDTHS=390 SCREENSHOTS=results/review python check_blockers.py --control --shared
python -S check_reason_evidence.py --control
python workspace.py
```

Open [Team reasons for the control](http://127.0.0.1:3000/?cut=busy&view=blockers#economics) in two browsers using the same local service. Submit a reason from one and refresh the log in the other. Both read the same synthetic journal. An out-of-date edit must be reviewed before retrying. The public and Connect demonstrations keep trials in the current browser tab. A private deployment needs authenticated users, team access rules and a shared durable journal before using real reports.

See [review and scoring rules](WORKSPACE.md#report-a-blocker-or-review-a-missed-assignment) and [verification history](PROGRESS.md).
