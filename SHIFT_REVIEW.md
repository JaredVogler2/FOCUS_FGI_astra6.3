# Team reasons on a phone

Open [Team reasons on the heavy shift](https://focus-fgi.vercel.app/?cut=busy&view=blockers#outlook) in a fresh tab. The 50,000-job example uses synthetic assignments and the part ECD forecast. The view opens on the previous shift’s results. Choose **Go to open shift** to report a problem as it happens. The original dispatch list and mechanic assignments stay fixed.

## Two shifts on the same screen

|What the lead is reviewing|Opening plan|What the next snapshot shows|
|---|---|---|
|Jan 2 · Shift 3, starting Jan 1 at 10 p.m. Eastern|[401 frozen SOIs](https://focus-fgi.vercel.app/?cut=quiet#outlook)|At 6 a.m., 19 were confirmed and 382 remained open. Before any reports, 203 of those misses had a possible predecessor delay and 179 had no signal.|
|Jan 2 · Shift 1, starting Jan 2 at 6 a.m. Eastern|[390 frozen SOIs](https://focus-fgi.vercel.app/?cut=busy#outlook)|At 2 p.m., 8 were confirmed and 382 remained open. [See the new close](https://focus-fgi.vercel.app/?cut=late&view=blockers#outlook) with 181 possible predecessor delays.|

**For the shift in progress**, open the [Assembly tracker at minute 465](https://focus-fgi.vercel.app/?cut=busy&view=tracker&scope=mbu%3AAssembly&at=465&queue=review#outlook). A lead can investigate a flagged assignment, check its crew or add an observation. Only the next snapshot closes the shift. The reporting date credits the previous night to Jan 2. Scheduled 744 entry still uses the local date at the actual cutoff.

[Log a reason](#log-a-reason) · [Check the receiving desk](#check-the-receiving-desk) · [Close the shift](#close-the-shift) · [Run the shared test](#run-the-shared-test)

## Log a reason

Open **Team reasons** from the tabs or the **More** menu. Choose **Go to open shift** for current work. Select the organization and SOI, then choose **Log reason**. Mechanics select an assigned BEMSID. Leads and managers can add their own observations to the same report. The log records who observed the issue, the observation time and when it was reported.

For a missing link, enter the proposed predecessor. Select **Partial release** if one completed operation made work possible on the floor. The report stays in the log. An existing finish-to-start link still requires completion of the entire predecessor SOI and any required wait. The scheduler never treats a partial-operation note as completion.

To reproduce the screen below, use the prior night shift under **See last close**. Look up `A01-0129`, enter `A21-0739` as the proposed predecessor, select **Partial release** and record the observation at 10:37 p.m. Eastern. Use synthetic text only.

<img src="evidence/shift-form.png" width="320" alt="Mechanic reporting a partial release on a missing predecessor, with the observed time and both engineering recipients">

## Check the receiving desk

|Reason|Who gets the report|Effect on the score|
|---|---|---|
|Missing predecessor link|Manufacturing Engineering and Industrial Engineering|No adjustment, including after both engineers confirm.|
|Missing part or kit, time spent searching|Fulfillment|No adjustment.|
|Delay on an existing required predecessor|Both engineering desks and, when identified, the predecessor owner|Must show the whole assignment was blocked. A partial release or an unresolved release check prevents approval.|
|Inspection hold, tool unavailable or access restriction|Quality, Tool support or Production support respectively|Requires technical confirmation and independent review of the entire missed assignment.|
|Other|Shift lead|No adjustment.|

In the first report the predecessor owner has acknowledged the issue. Manufacturing Engineering has confirmed it and Industrial Engineering still needs to respond. All **90 planned minutes** stay in the target even after both confirm. The right queue shows two separate feedback items sent to Fulfillment. Routing means adding an item to a review queue in the app. It does not email anyone, revise the network or assign a penalty to a different team.

<img src="evidence/shift-desk.png" width="310" alt="Both engineering desks on one report with zero minutes excused"> <img src="evidence/shift-fulfillment.png" width="310" alt="Fulfillment queue for a missing part and time spent searching, both marked feedback only">

## Close the shift

At **See last close**, each confirmed missed SOI gets one entry. In the night-shift example below, the team has logged two separate misses. Of **382 misses**, two have reports, 202 have only an automatic predecessor signal and 178 still need a reason. These synthetic postings are deliberately sparse so a lead can test follow-up. A snapshot can prove a miss while leaving the cause unknown.

Use **No team report** to find all 380 without a report. A mechanic can add evidence throughout the shift. A lead can check the same SOI, filter by team or download the outstanding review queue. A manager can start from **Results**, select a credited period and open the matching assignments.

<img src="evidence/shift-no-report.png" width="310" alt="382 captured missed assignments with 380 still lacking a team report"> <img src="evidence/shift-followup.png" width="310" alt="Closed results with original and adjusted performance, a new conflicting observation and a link to the 380 assignments">

The warning concerns a **separate, previously approved delay on an existing link**. A later partial-release observation returns it to independent review. An explicit reversal restores the target. A valid adjustment reduces planned person-minutes once and leaves the earned work unchanged.

In this example only the original assignments earned credit. The raw score is 100 × 1,710 ÷ 35,685. Approval of 90 minutes changes the denominator to 35,595. The difference is 0.012 points before rounding, so both scores display **4.8 out of 100**. The original result stays visible. The [scoring guide](WORKSPACE.md#report-a-blocker-or-review-a-missed-assignment) covers other credits and deductions.

## Run the shared test

With published study evidence and the browser dependencies in [Workspace verification](WORKSPACE.md#verification), run the following commands.

```sh
ENGINES=chromium WIDTHS=390 SCREENSHOTS=results/review python check_blockers.py --shared
python -S check_reason_evidence.py
python workspace.py
```

Open [Team reasons for Fleet plan](http://127.0.0.1:3000/?cut=busy&view=blockers#outlook) in two browsers using the same local service. Submit a reason from one and refresh the log in the other. Both read the same synthetic journal. An out-of-date edit must be reviewed before retrying. The public and Connect demonstrations keep trials in the current browser tab. A private deployment needs authenticated users, team access rules and a shared durable journal before using real reports.

For the separate [arrivals-only control](https://focus-fgi.vercel.app/?cut=busy&view=blockers#economics), append `--control` to the first two commands. Its night shift had 402 commitments and 383 misses. Keep the two opening plans separate when comparing counts.

See [review and scoring rules](WORKSPACE.md#report-a-blocker-or-review-a-missed-assignment) and [verification history](PROGRESS.md).
