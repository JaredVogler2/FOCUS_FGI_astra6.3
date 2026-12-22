# FGI operations workspace

Run `python workspace.py` with Python 3.12 and open [the local workspace](http://127.0.0.1:3000/). The default listener is local. This exercise uses only synthetic inputs. No live ETRAC, labor-clock, HR, maintenance or customer source is connected. Do not enter operational or personal data. A role view and an actor selector demonstrate workflows. There is no authentication, production authorization or external delivery.

## Your first shift

Scan the [shift card](web/shift-card.pdf) or choose **Watch video** on the welcome card, in the role picker or under the question mark. Tap **Play walkthrough** for narration. The video opens in another tab, so you can pause and try each step on your own screen. In **Fleet guide**, expand **Video QR code & shift card** to show the code at a huddle or save it for printing. The code opens the [public synthetic walkthrough](https://focus-fgi.vercel.app/walkthrough.html). No sign-in is required.

Use the chapter selector under the video or tap a title to jump. **Transcript** shows the spoken instructions even if playback is unavailable. **Open Fleet plan** opens a fresh tab for the example.

The 18 chapters run 11 minutes and 17 seconds. For the five new chapters, select **Command center** at the top of the video page. On any of the four Command center panels, use the question mark and **Watch this chapter**. The link carries only a chapter name. Your selected job, team, filter and notes stay in the application.

|Start|What to try on your screen|
|---|---|
|[0:00](https://focus-fgi.vercel.app/walkthrough.html#start)|Choose a role and find its shortcuts.|
|[0:25](https://focus-fgi.vercel.app/walkthrough.html#scope)|Confirm the local cutoff, credited shift and organization.|
|[0:52](https://focus-fgi.vercel.app/walkthrough.html#board)|Find the protected job and its times on the lead board.|
|[1:21](https://focus-fgi.vercel.app/walkthrough.html#mechanic)|Look up the mechanic's committed work and check the assignment.|
|[1:49](https://focus-fgi.vercel.app/walkthrough.html#reasons)|Log a missing predecessor. Review who gets the report and whether it changes credit.|
|[2:28](https://focus-fgi.vercel.app/walkthrough.html#desks)|Trace the report to the engineering desks or a missing part to Fulfillment.|
|[2:55](https://focus-fgi.vercel.app/walkthrough.html#tracker)|Compare a late posting with a missed commitment before intervening.|
|[3:33](https://focus-fgi.vercel.app/walkthrough.html#results)|Check which shift closed and calculate its score from standard minutes.|
|[4:18](https://focus-fgi.vercel.app/walkthrough.html#risk)|Read fleet exposure and distinguish modeled cost from a shift score.|
|[4:44](https://focus-fgi.vercel.app/walkthrough.html#parts)|Trace an ETRAC to the affected jobs. Compare the supplier date with the capped date.|
|[5:20](https://focus-fgi.vercel.app/walkthrough.html#command)|Set the organization and time. Compare active requests with status checks and the last closed score.|
|[5:54](https://focus-fgi.vercel.app/walkthrough.html#actions)|Open A14-0001. Check the missing kit, contact, response deadline and full predecessor requirement.|
|[6:47](https://focus-fgi.vercel.app/walkthrough.html#impact)|Trace the next handoff. Compare the valve’s supplier date and planning date in a separate case.|
|[7:37](https://focus-fgi.vercel.app/walkthrough.html#confidence)|Read A29’s P50 and P90. Ask about interventions and see why the next fleet cost is unknown.|
|[8:44](https://focus-fgi.vercel.app/walkthrough.html#integrations)|Find the REST endpoint, MCP tool and synchronous ACP guide. Identify the separate private rehearsal.|
|[9:39](https://focus-fgi.vercel.app/walkthrough.html#quality)|Distinguish inspection reserves, actual findings and customer visits.|
|[10:19](https://focus-fgi.vercel.app/walkthrough.html#training)|Review scarce credentials and possible training.|
|[10:40](https://focus-fgi.vercel.app/walkthrough.html#help)|Use Ask FOCUS, check run times and start a practice shift.|

Open [Fleet plan](http://127.0.0.1:3000/?cut=busy#outlook). The hosted review opens here automatically. The local root also offers a separate UTC exercise. Use the **role button** at the top of the Eastern plan, or **All roles** on the welcome card. On a phone, the button shows **Role** or the current role. Changing it preserves your cutoff, organization, active page and tracker time. To see your shortcuts from another page, select **Fleet** on a phone, **Fleet plan** in the sidebar or **Go to my Fleet plan** in the role menu. **Clear role** brings back the welcome card.

Start with **Practice a shift**. It follows one synthetic shop order identifier (SOI) on Jan 2, 2031. Each question shows evidence from the archived plan. Open its link in a new tab to see the same record in the full workspace. Your current shift and team stay in place. Practice answers are discarded when you leave the lesson. The question mark in the header gives help for the current page and role.

|Eastern time|What to look for|What to do|
|---|---|---|
|06:00 opening|SOI `A00-0180` is committed to synthetic mechanic `SIM-P401` from 06:15 to 07:45. The assignment is protected.|Check the crew and time in Work list. For the full lead board, use **Show site times** if the rows show UTC.|
|13:45 observation|Tracker shows **Due unconfirmed**.|Check with the crew and verify posting time. Use **Report a blocker** on the SOI if work stopped.|
|14:00 close|The same assignment has a completion posted at close.|Compare the original time, crew and evidence. Posting time alone cannot tell you exactly when the job finished.|
|14:00 next opening|Shift 2 opens. Results shows the closed Shift 1 plan.|Confirm the scope and coverage. This example earned 720 of 35,145 frozen standard minutes across FGI. The original score rounds to 2.0 out of 100. Sparse synthetic postings cannot measure individual productivity.|

### What needs attention

The first three actions depend on the role. The organization button beside the heading takes you to the MBU, superintendent position or team filter. The lead board, fleet cost and separate visit list always cover all FGI. Choose the desired shift and organization before acting. Use only synthetic IDs and notes.

|View|First action|Check before acting|
|---|---|---|
|Lead|Check assignments|Compare the frozen count and protections. Review progress opens the tracker queue at the indicated time.|
|Mechanic|Search committed work by BEMSID or SOI|Verify job, line, start and crew. An empty search lists all committed work in scope.|
|Manager|Review progress|Check posting gaps first. All FGI shows the prior shift’s original score. Narrower groups open their own Results without inheriting that number. Compare reviewed scores by shift, day or range. The cost of an eight-hour slip applies to one aircraft at a time.|
|Supply chain|Review part dates|Compare ETRAC, estimated arrival, scheduling date and actual arrival. Choose Fulfillment for missing kits or search time.|
|Engineering|Review missing links|Choose the Manufacturing or Industrial Engineering desk. Both review missing precedence. A partial-release observation cannot unlock a successor.|
|Quality|Inspect findings|Check the aircraft and line, real tags, outstanding write-up and revalidation gate.|
|Training|Find coverage gaps|Inspect packages with no backup. Check the proposed person’s credentials before considering coverage.|
|Support desk|Review team reports|Choose a review desk or work owner. Check evidence for the affected assignment.|
|Customer liaison|Open Customer visits|Use the separate visit document. Distinguish a forecast window, a firm visit and an actual recorded inspection. This role is an internal view.|

### Replace the picker when sign-in is available

- `web/roles.js` selects shortcuts, help and the order of suggested Ask FOCUS questions. It stores just an allowed role key in `sessionStorage`, scoped to the mount path. Reloads in that tab retain the choice. If storage is blocked the choice lasts for the open page. Neither a query parameter nor a saved key grants access. The picker never supplies **Report as**, **Respond as**, a mechanic identity or a qualification. Clearing the role leaves the trial journals intact.
- `web/shift-practice.js` reads checked synthetic observations and the adjacent score on demand. A changed opening, mismatched assignment or missing evidence stops the lesson. The fixed example filter is consumed once in its own tab. Keep this lesson on synthetic fixtures in a private implementation.
- At the private boundary, obtain a verified identity and permitted role and organization combinations from the server. Show the picker only for authorized combinations. With one combination, use it directly. With none, show no operational data. Recheck identity, scope and write authority on every request, including exports, direct links, Ask FOCUS, MCP and ACP. Validate review separation independently of browser choices. Derive the actor from the authenticated request and record it with the decision.
- Before switching identity or permissions, discard previous user data, drafts and pending replies. Test revoked roles, cross-team links, direct API calls, stale browser state and customer isolation. A shared public demo or a hidden navigation item cannot enforce a private access policy.

## Command center

Select **Fleet plan → Command center** or open the [busy shift](https://focus-fgi.vercel.app/?cut=busy&view=command#outlook). On a phone the four tabs are **Overview**, **Actions**, **Impact** and **Risk**. Organization changes the work and people shown. Fleet penalty and fleet P90 always cover all eligible aircraft. Each scenario retains its original opening. Changing the observation time does not start the solver.

1. At noon Eastern, **Intervene** shows 7 of 390 frozen SOIs. Five have active support requests and two have overrun estimates. The 362 separate checks include missing confirmations. A late post alone never proves a miss. The remaining 21 are monitored. The 4.8 out of 100 score belongs to the previous closed shift.
2. Select **A14-0001** to see the original crew, 13:00 planned end, Fulfillment contact and 11:58 follow-up target. The synthetic kit signal was observed at 11:35 and posted at 11:38. The target uses the earlier of the planned end and 20 minutes after the latest active posting. Signals more than 90 minutes old need a fresh status check. These are example thresholds. For an active ETRAC, use the scheduled start as the response origin.
3. **Log a reason** suggests the supported category when available. Confirm the facts before sending. **Team reasons for this SOI** opens that shift’s log. The public trial is limited to one tab. A reason is separate from an actual completion, a synthetic signal and an approval. At 14:00, eight SOIs have completion evidence and 382 are still open. **Review at next cutoff** takes the selected miss to the original shift’s ledger. The closed score is 2.0. It measures performance against the synthetic plan and posting evidence.
4. **Impact** compares one readiness change with the same opening. The **Original ECD** example retains the supplier’s Feb 12 estimate. The opening used Jan 23 under the three-week cap. Waiting until the supplier estimate increases modeled fleet cost by 81,600 units from 7,983,336. No actual arrival was inferred. At the next cutoff A26 lacks confirmed pricing, so fleet totals and deltas are withheld.
5. **Risk** shows P50 and P90 from joint paths. In this example 32% of the synthetic weight holds every aircraft’s forecast. A29 holds its projected finish in 32% of the weight. Its P90 is 5 days 16 hours later than its opening forecast. Follow **Tested jobs** or **Interventions** to investigate. An aircraft holding an already late projection may still incur penalties.

### What a tested impact means

The study tests the last movable forecast task per aircraft and task team, dated part changes and direct handoffs from committed work to the following shift. A handoff delays the successor’s availability and preserves the predecessor’s assignment. The repair can use available slots or a feasible reciprocal exchange. It verifies the complete fleet and the physically cleared subset, including crew, prerequisites, protected work and original dispatch. The comparison is the alternative fleet cost minus the opening fleet cost. A higher value is modeled exposure for that particular assumption. A zero means the verified comparison found no cost change. Neither establishes the actual cause of a miss. Do not add overlapping comparisons.

The busy opening has 223 separate comparisons and nine joint risk paths. The latter use synthetic weights of 32% unchanged, 15% assembly, 10% quality, 7% tool, 6% supplier, 8% rework, 9% last job, 7% combined assembly and quality and 6% severe. A named readiness delay affects the last movable job in that category on each applicable aircraft. Each percentile is the first value reaching its cumulative weight. The fleet cost is computed per joint path before taking percentiles. Missing coverage withholds that distribution. Validate the weights against future, independently closed cohorts before making probability claims.

To reproduce all seven studies, run `python -B -S -u decision_study.py evidence/decisions --verify --workers 3`. To generate separate trials, use `python -B -S -u decision_study.py results/new-decisions --workers 3`. This optional offline work sits outside the pre-shift publication path. Never replace the verified board while waiting for it.

## Use the fleet plan

Choose [Fleet plan](http://127.0.0.1:3000/?cut=busy#outlook) for the Eastern replay with projected material and hold dates. The [Parts view](http://127.0.0.1:3000/?cut=busy&view=parts#outlook) shows the original ECD alongside the scheduling date, affected SOI, line, supplier history, conditional successors and date needed for the booked slot. A **3-week cap** flag marks every shortened ECD. Select **View linked SOIs** to review each scheduled start, cross-aircraft dependency and outstanding material or hold. Each job appears once per impact. Open any job and return to the linked list. [Trace the example](FORWARD.md) across a revised estimate and an actual arrival.

- **Leads and mechanics** can open the frozen board and filter the work list to committed work. A conditional booking in the forecast cannot trigger a dispatch. Crew eligibility, certification, tool and dependency checks apply to both.
- **Supply chain** can follow a part to its exact SOI and the jobs it affects. The difference between the supplier date and the booking indicates where delivery needs attention. The separate aircraft penalty warning is a floor under the stated assumptions.
- **Managers** can open the [tracker](http://127.0.0.1:3000/?cut=busy&view=tracker#outlook) or [closed results](http://127.0.0.1:3000/?cut=recovery&view=results#outlook). Compare observations with the frozen opening list. During the shift, new estimates and completions are provisional. The next snapshot closes performance. Changes to forecast appointments never count as completed work.
- **Ask FOCUS** about `Fleet plan busy ECD cap`, `Fleet plan late SIM-VALVE` or `Fleet plan removal part 0029`. The account of what was known belongs to the selected cutoff. No live ETRAC connection or production action is involved.

On a phone, use **Fleet**, **Work list**, **Tracker** and **Results** for the active Eastern plan. **More** opens the same menu as the desktop sidebar. From there, open **Team reasons**, **Quality**, **Customer visits**, **Certification & training** or **Run times**. The lead board and customer visits open separately for the current cutoff. The board contains all firm commitments. The restricted visit list contains only customer-facing windows. Read **Help & guide** for the active exercise.

Switch between **ECD fleet plan** and **Arrivals-only study** to compare the same cutoff and reporting group under each material policy. Only the ECD plan has a Parts & holds view. Each timeline has its own plan IDs, frozen work and reason history. The separate **12-aircraft overview** runs on UTC.

## Inspect the arrivals-only control

Open [Fleet decisions](http://127.0.0.1:3000/?cut=removal#economics) for the independent Eastern workload. Each of seven synthetic cutoffs has a complete board, frozen SOIs and appointments, and a separate forecast. Select **Open lead board** for the full measured HTML. The source-backed role exercises below have their own UTC timeline. A common date or SOI label cannot join these two experiments.

- **Aircraft** compares the plan and baseline for each aircraft. Filter by higher cost to see where the plan made tradeoffs. Select a row to see the original and latest 744, finish changes and all penalty tiers. A decrease on some aircraft can outweigh an increase on others. Choose **8h delay exposure** to see the cost of finishing one aircraft eight hours later under its own tariff. Each row holds the other finishes fixed. These separate sensitivities cannot be summed or charged to individual jobs. Missing finishes and prices stay unknown.
- **Work list** searches real SOIs by job, aircraft, line, ETRAC number, affected part and assigned BEMSID. Only committed rows belong to this frozen shift. Select **Crew details** on a committed SOI to inspect role assignments, configured threshold, verified delay where available and reasons a preference did or did not apply. **Limited slack** shows unprotected commitments below the configured threshold. **Protected**, **Unknown slack** and **Verified openings** have separate filters. A verified opening requires a checked later placement and an eligible preference comparison. A filter cannot revise the frozen assignment. Estimated inspection findings have no dispatch row. The board labels unscored inspection duties separately.
- **Tracker** follows the original assignments at a chosen minute. A confirmation changes recorded progress only. Use **Close** for the next snapshot when available.
- **Results** pools verified closed shifts by credited date and unit. Choose a shift, calendar day or inclusive date range, with optional shift number. Drill into the relevant opening board or close.
- **Crew** shows task-assessment targets, how often they were reached, competing assignments and why seats were skipped. No assessment can substitute for an active certification or mandated mentor.
- **Evidence** shows per-method timing, a lower bound, prior frozen plan performance, changes from the previous projection and source revisions. The material impact shows the ETRAC, part, affected line, SOI and ECD known at the cutoff. On an open impact, **Find blocked SOI** goes to that exact job. A past ECD cannot release it. Every planning run is independent of the UI.
- **Ask FOCUS** follows this selected cutoff. Try “Compare fleet costs”, “Explain A02” or “Which part is late?”. From other role pages, use “Fleet replay busy coverage” to explicitly switch evidence. An economic response carries its own source revision and time.

Try [the overnight boundary](http://127.0.0.1:3000/?cut=quiet#economics), [open part impact](http://127.0.0.1:3000/?cut=busy#economics), and [late corrections](http://127.0.0.1:3000/?cut=late#economics). The first opens at 22:00 on Jan 1 even though its credit date is Jan 2. The second has 50,000 open jobs. The third has one missing goal and another aircraft with an unconfirmed liability clock. Both affected comparisons withhold a fleet total.

## Try a shift

1. Open [Overview](http://127.0.0.1:3000/). The site is set to UTC for this exercise. At 06:00 on March 18, 2031, 12 aircraft have 144 open jobs. There are 52 assignments for the shift, 63 additional placements in the forecast and 29 unplaced jobs. Two exact crew and time commitments are protected. A score of 89.3 belongs to the most recent **closed** shift.
2. Open [Lead dispatch](http://127.0.0.1:3000/#dispatch). Check the protected filter, open a job for the crew, task certifications and dependencies, then export the filtered rows. The opening snapshot is the accepted obligation for this exercise. Future placements stay separate.
3. Open [Shift tracker](http://127.0.0.1:3000/#tracker). Scrub from 09:59 to 10:00 to see PK-613 appear on part PN-8613, line 0205, SOI WO-4186. An SOI is the Shop Order Identifier and is the job itself. At 12:00, 31 of 33 due assignments are confirmed, 180 person-minutes are outstanding, and there are three blocked assignments. Blocked and overdue populations can overlap. Use Intervene to draft a routed report. Neither reports nor new observations change the plan or authorize work against a new restriction.
4. Scrub to 13:59 for 44 confirmations. Open the [14:00 snapshot](http://127.0.0.1:3000/?shift=second#performance) for 45 verified completions out of 52. Select **Review delta** and filter to the seven open SOIs. WO-4186 retains its original crew even though a shortage keeps it off the new dispatch list. One newly opened job is shown separately. At the cutoff 3,870 of 4,500 person-minutes were earned, giving 86.0 points.
5. In [third shift](http://127.0.0.1:3000/?shift=night#tracker), check the physical opening and credit date. At the [following first shift](http://127.0.0.1:3000/?shift=following#performance), the prior third shift closes with 21 of 28 jobs and 77.4 points.
6. Open the [full March 18 scorecard](http://127.0.0.1:3000/?shift=following&period=day&date=2031-03-18#performance). The three closed shifts earned 9,405 of 10,845 person-minutes and completed 109 of 125 SOIs. The score is **86.7/100**. Switch the organization, regroup by superintendent position or MBU, choose a duty number and an inclusive date range, or export the underlying shift rows. A partial day shows how many shifts have closed. A date without evidence has no score.

In the UTC role exercise the mobile navigation links Overview, Priorities, Tracker and Performance. More opens all roles. Choose Organization to narrow overview, priorities, dispatch, all work, customer and fleet lookahead, support, supply chain, engineering, quality, inspection queues, mechanic work and the directory, tracker and reconciliation. Use the path to return to a parent or choose a child. Shift changes preserve the selected organization. CSV rows honor the selection. The independent customer link stays free of the hierarchy and contains the whole customer summary. A superintendent selection represents a position at the time of the plan. Team relationships are frozen on each assignment. Performance links preserve filter choices on reload. The snapshot selector chooses a new exercise cutoff. Tap information controls for definitions or use keyboard focus and hover on desktop.

### Filter the Eastern fleet

Open [Quality work](http://127.0.0.1:3000/?cut=busy&scope=team%3Aqa&view=work#outlook). The opening organization stays with Aircraft, Work list, Crew, Parts & holds, Tracker and Results. Tap an open, frozen or conditional count to see the matching jobs. Use **Show jobs** on phones to move past the filters. Select **All FGI** to review aircraft outside the eligibility gate. Changing filters never schedules anything.

These synthetic cutoffs use their own hierarchy. Work reports to Assembly and Quality reports to Inspection. The shift’s superintendent position spans both. An unavailable position on another shift has no applicable work. Closed results use the captured reporting unit of each measured opening. Future and blocked work is attributed to the opening task team, with no performance credit for a forecast. The top summary, aircraft penalties, run times, study evidence, Ask FOCUS answers and complete lead board stay at fleet scope. Dependency panels can cross teams. Filters control presentation only.

The two fleet timelines return `reporting.paths` and `reporting.units` on their summaries. Supply `level=team&unit=qa` or `level=mbu&unit=Inspection` to `/forecast` or `/outlook/parts`. Each `scope` object covers the entire selected organization before status, search and pagination. The scope is null when the level is omitted. Each material impact includes linked work through other units. Its effect is null if no matching job exists. The part history and authority remain global.

### Review the fleet experiment

Open the [ECD study](http://127.0.0.1:3000/?study=all#outlook) under Insights or choose **Evidence → Compare across shifts**. Open the [arrivals-only control](http://127.0.0.1:3000/?study=all#economics) to evaluate its own competing schedules. The dashboard independently rebuilds each selection from saved measurements, reconciles refresh results and checks the published bounds. It never compares subtotals across the two timelines. Choose [Unseen workloads](http://127.0.0.1:3000/?study=unseen&against=search#outlook) to exclude development and earlier fixtures. Filters change the paired statistics only. The selected method and frozen commitments stay fixed.

The ECD experiment covers seven consecutive shifts in Replication A plus two matched shifts in each other workload. A timing marked **Not measured** means a selected workload did not include that cycle type. The study always measures the full eligible fleet. The **Shift view** link and mobile navigation restore the opening cutoff and organization. Ask **Why this method?** from the shift to see the matched evidence behind the choice. The answer and study share a revision identifier.

- The headline and bar lengths use the mean of fully priced cutoffs only. Each matched comparison has identical known finishes, priced identities and unplaced operations. Overlapping forecasts cannot be added as realized savings.
- **How much better could a schedule get?** gives conservative limits on further improvement. The share compares the verified reduction from the frozen baseline with the largest possible reduction to the independent lower bound. Changing the comparison method leaves that denominator fixed. Select the link to the cutoff with the largest remaining allowance. A missing price or finish excludes that cutoff from every fleet percentage. See [the proof](FLEET_SEARCH.md#independent-offline-gap-check).
- **Paired cutoffs** shows the negative and positive contributions separately. Select **Partial only** for missing releases or unconfirmed clocks. Each expanded row identifies missing observations, the aircraft with the largest charge increase and decrease, their finish shifts and the net change on the remaining priced aircraft. Compare these as plan differences. Changing one job in isolation may have a different effect. Replication A also links to the stored plan and complete job list.
- **Readiness by method** includes ordinary fallback. **Input refresh comparison** stays on Replication A because only that stream was timed on all input paths. The study JSON includes the measurement commit and implementation digest. These are synthetic local measurements.

### Review the measured economic plan

In [Fleet decisions](http://127.0.0.1:3000/?cut=busy#economics), choose one Eastern cutoff. **Compare with** changes the comparison plan and the per-aircraft deltas. The selected plan, assigned people, exposure for an eight-hour slip and the forecast remain fixed. Open **Work list**, look up `SIM-PART` under Heavy changes, then follow the SOI to see a required receipt on line 0013. Select its predecessor or successor to step through the graph. This view reconstructs the synthetic source and independently verifies the archived forecast on first use. Dependencies, conditions and appointments are the ones known at planning time. Every provisional inspection estimate is marked as a reserve.

**Tracker** opens six hours into the same frozen list. Choose a different observation time or team, filter by a BEMSID or SOI, or choose Review queue to check protected commitments and missing reports. A pending predecessor prompts a check only for completion-gated work. Each ordinary confirmation posts at the next cutoff in this source. The exercise may show many due jobs with no confirmation. The synthetic completions are fixed across methods to ensure a fair comparison and cannot predict crew behavior.

Select **Close** to reconcile against the adjacent opening, with one score for the frozen scope. The original closure has no adjustments. Its 0–100 score is 100 times confirmed standard minutes divided by planned minutes. Open **Blockers** to review exceptions and **Results** to see the original and adjusted targets together. Missing evidence withholds the score. An absent SOI without confirmation earns no credit. Recovery has no following snapshot. The separate role exercise uses the longer adjustment ledger and has intrashift postings and organization history.

### Customer visits and the Quality desk

Open [Quality](http://127.0.0.1:3000/?cut=busy&view=inspections#outlook) on the measured fleet plan. Choose an opening, MBU, superintendent position or team on either side of the check. Filter by aircraft or find a line, SOI or CI tag. **Findings and baseline SOI** opens the related job evidence. The arrivals-only control has a separate set of appointments at `#economics`.

- Watch the first check on line 0006. The allowance starts at 30. At `busy`, 12 issued tags replace 12 estimates. At `late`, five findings are resolved and 18 estimates still remain. The explicit write-up completion visible at `removal` releases those 18. The seven open findings keep revalidation closed until `fallback`. The recorded pass at `recovery` leaves baseline completion to do.
- Only appointments in the immutable dispatch are labeled **On board**. An estimate, an ECD-dependent visit or a blocked recheck cannot put an inspector on a firm list. A recorded event alone does not complete the baseline. Inspection appointments are separate from scored assignments.
- The [customer lookahead](http://127.0.0.1:3000/visits.html?cut=quiet&timeline=outlook) opens independently. Check **On shift board**, then **Forecast windows**. Each card shows both visits so the later check keeps its context. It fetches a restricted projection of every synthetic aircraft with these checks. There are no internal navigation links, names, line and job identifiers, free text or prices in that response. This example shares the public demo origin. A private release needs authenticated customer entitlements and a separately protected service that exposes only approved aircraft and fields.

### Certification and training

Open [Certification & training](http://127.0.0.1:3000/?cut=busy&view=training#outlook). Filter by MBU, superintendent position or team. Look ahead 1, 3 or 21 physical shifts. Search by BEMSID, SOI or certificate. Select a path to trace the job and any proposed exchange. CSV exports candidate paths for matching packages across the selected organization. It includes the original plan and forecast IDs.

- Each crew seat belongs to a synthetic package defined by team, credited shift, role and complete certificate requirements. A real deployment needs authoritative work packages, courses, release time and training approvals. Protected work, paired observations and jobs with lead or mentor duties stay fixed. Internal inspection activities and other commitments consume roster capacity.
- **No backup** means no other authorized person passes a same-time substitution or two-way exchange. **No spare holder** means the roster has only enough fully qualified people for this job. **Could gain backup** counts individual gaps reachable after a single additional credential. Every role, calendar, transfer, activation and duty check applies, including the incumbent’s vacated seat. Alternative certificates satisfying the same requirement are choices.
- Show reachable single-holder gaps first, then other reachable gaps, other flexibility, capacity conflicts and staffing or coverage reviews. Within a group prioritize the worst individual eight-hour slip on reachable work, critical seats, tight links and the smallest qualified pool. Slack below the measured threshold is critical. Missing slack never authorizes training. A tight link is a finish dependency with less than one shift between release and successor start.
- Advance the timing of one hypothetical slip through the existing network and booked crew order. Compare each modeled aircraft’s later finish with its verified price once. Suppress economic ranking if any fleet price or finish is missing. This diagnostic does not re-solve for calendars, resources or alternate order. It cannot predict course savings. Never add these overlapping scenarios.
- For each package, the shortlist greedily picks the credential and person reaching the most additional uncovered seats, or other flexible seats when no gap is reachable. A single worker can be an alternative for multiple seats. No simultaneous coverage is implied. Check external training permission, availability and proficiency independently. The display cannot award a certificate, assign training to urgent work or alter the accepted plan.
- Run `python -S -m unittest -q test_fleet_training test_replay_graph` and `python -S check_training_evidence.py`. The latter rebuilds the selected synthetic stream, verifies the shortlisted substitutions with the full independent checker, rejects the same changes without certification, and checks displayed SOI slip prices through a separate forward propagation. Add `--control` to check the arrivals-only timeline.

### Report a blocker or review a missed assignment

[Follow a missed assignment on a phone](SHIFT_REVIEW.md) from the mechanic’s observation through both engineering desks, Fulfillment and the next shift’s reconciliation.

Choose [Team reasons](http://127.0.0.1:3000/?cut=busy&view=blockers#outlook) on either fleet timeline. The cutoff at the top is the evidence horizon. The opening selector identifies the frozen plan to review. Select the current opening for an intrashift report or a closed opening to see confirmed outcomes. An SOI drawer for a committed operation can start a report.

- **Go to open shift** selects work in progress. **See last close** returns to the most recent outcome. The **Log reason** button shows the selected shift. Check the credited date and shift in the form. The shortcuts open reports for that shift, misses with no explanation, misses with only a predecessor signal, and pending actions across all visible shifts. The missed assignment list shows protected work first and then opening start time.
- **Review queue** can show work waiting for a particular desk, completed responses or the full history. Waiting counts include outstanding upstream acknowledgments. A shared report counts once overall, even if both engineers still need to respond. Outstanding reports come first in the order received. **Export filtered queue** writes every matching page to CSV for the chosen organization, desk and action filter. Formula-like values and leading zeroes are prefixed with a single quote for spreadsheet safety. **Export reviews** preserves the original strings and all decision evidence in JSON. These are synthetic handoffs. Neither file instructs a scheduling or network change.
- **Team reason log** lists entries by opening shift, credited day or all visible shifts. Filter by MBU, superintendent position or team. Mechanics can select an assigned BEMSID. Leads and managers can log an observation for a frozen assignment. An optional Eastern time records when the disruption was seen. Recording time and reported observation time are distinct.
- Open a report and select **Add a team observation**. Mechanics assigned to the original SOI, leads and managers can add evidence to the same review. Search by note, role, BEMSID or SOI. The team log shows each update in recording order with the newest first. The desk queue keeps one report. Its CSV includes the first and latest observations. The complete history is in the JSON export. A later partial-release observation on a recorded delay blocks a new approval. A conflicting observation after approval flags the independent desk and the affected performance view to recheck it. Only an explicit reversal restores a previously reduced target.
- At the adjacent cutoff the **Missed assignments** list captures every SOI still open once. It separates report only, automatic signal only, both and needs a reason. A gap remains visible until someone logs a reason. Unresolved completion evidence is counted separately. The export includes the complete scoped list. The automatic signal checks recorded finish prerequisites on the opening assignment list for a late or missing completion, including any lag. A signal alone never excuses a miss.
- Use **Missing precedence** for a link absent from the graph. Supply the exact related job key if known. Manufacturing engineering and Industrial engineering both receive the same report. The predecessor team and its original organization are shown separately where supported. Owner acknowledgment is independent of technical review and never reduces another team's score.
- Missing links, missing parts or kits, time spent searching and uncategorized reports are **feedback only**. They never reduce the target. Fulfillment gets both part and search reports. Shift leads receive uncategorized items.
- A recorded predecessor delay requires both engineers to verify the required work was unavailable throughout the assignment. An operation can make downstream work possible in practice. Report **Partial release** in the log to withhold relief for that delay. The manual network stays at the SOI level. A finish prerequisite still requires the whole SOI to finish. The log has no path to release a job, change an edge or authorize dispatch.
- Quality reviews inspection holds, Tool support reviews unavailable tooling and Production support reviews access restrictions. Each required group must confirm the blocker. An independent reviewer then checks that it prevented the entire missed assignment. No approval is possible for completed work, an ongoing shift, an unknown outcome, an unresolved or cyclic link, or a prerequisite cleared in time. A decline prevents relief. A reversal restores the target at the later horizon. The shift and graph remain unchanged.
- If another client submits first, choose **Refresh and keep my draft** in the local exercise. Check the refreshed evidence before submitting again. Reports and observations stay unsent until you submit. Approval decisions require a fresh review. The shared journal stores the time of recording separately from the observation minute on the original shift.
- Reproduce a full adjacent-snapshot audit with `python -S check_reason_evidence.py` on the ECD timeline or add `--control` for the arrivals-only study. It independently reconciles each SOI and person-minute against the archived closing facts, checks every team and signal, then adds feedback, observations and confirmations to every miss in memory. Neither journal nor dispatch files are changed.
- The demonstration subtracts the approved standard person-minutes for a still-open SOI from the adjusted target once. Earned production stays fixed. Example · three closed shifts totaling 410 planned and 20 earned minutes give 4.9 points. A verified 80-minute miss lowers the target to 330 and the adjusted score becomes 6.1. A zero denominator or incomplete period has no overall score. Explanations identify small changes hidden by rounding.
- Hosted trials stay in the current tab and use simulated roles. Mechanics, leads and managers on one local service share a versioned SQLite log with stale-write rejection. The log refreshes on return or while idle, and on demand. Run the local browser test with the additional flag `--shared`. The synthetic v2 policy has a separate journal from earlier exercises. The independent approval rule specifies the workflow. Authentication, separation of duties, evidence attachments, partial-delay policy and source corrections require private implementation and sign-off. See [the read-only comparison](AD_ASTRA_REVIEW.md) and the [API contract](http://127.0.0.1:3000/api-docs/index.html#post-blocker-review).

### Closed performance on the measured plans

Open [Results as of recovery](http://127.0.0.1:3000/?cut=recovery&view=results#economics). Select **One day**, Jan 2, 2031, all shifts and the superintendent breakdown. The overnight shift starts at 22:00 on Jan 1 Eastern and counts toward Jan 2. Select a team, superintendent position, MBU or all FGI. The grade pools earned standard person-minutes over the original planned person-minutes. A commitment uses duration times crew size. Extra work cannot replace missed work in these fixtures. A date range with insufficient coverage has a blank headline and lists the available closed shifts. Choose a single third shift to compare just the overnight teams.

In **Results** expand **without a team report** to see the selected credited shifts and the person-minutes that still have only automatic evidence. Open an individual shift to see the filtered assignments in **Blockers**. That list includes both missing explanations and signal-only records. A mechanic, lead or manager can add a report directly from the row. Multiple reports still cover one assignment. If the same job misses in a later plan it needs a fresh explanation for that shift. Unknown outcomes stay separate. Late reports appear only from the cutoff when they were logged. No count here authorizes relief.

The opening owns the jobs, assigned mechanics, planned times and protections. A shift cannot be closed until its following source is visible. The following shift gets its own commitments. Its change in plan is reported separately from completion evidence for the previous shift. Every result includes the opening plan identity and observation cutoff. Initial has no closed shift. Recovery can show six closed shifts and cannot score its own plan. A change of filter never writes to a source.

The measured fixture records teams and rotations but has no organization chart. For this view alone `synthetic-team-rotation-v1` groups work into Assembly and quality into Inspection and labels a shift's supervisor as Position 1, 2 or 3. These reporting assumptions have no effect on qualifications, economics or assignments. The small UTC role exercise uses a different organization ledger. Neither fixture supplies employee performance evidence for operational decisions.

### Physical time and credit date

Use `shift_calendar.credit` with an offset-aware timestamp and the site's IANA time zone. For the illustrative first and second shifts, the hours below are assumptions. Third shift opens the prior evening as specified. The demo clock is fixed at UTC. Calendar helpers also test non-UTC zones and 7/9-hour elapsed nights at daylight-saving transitions.

|Credited day D|Site-local physical interval, end excluded|
|---|---|
|3rd shift|22:00 on D − 1 through 06:00 on D|
|1st shift|06:00 through 14:00 on D|
|2nd shift|14:00 through 22:00 on D|

Sunday at 22:00 counts for Monday. Wednesday at 22:00 counts for Thursday. Midnight does not open a new shift. The reporting date never advances 744 eligibility. An aircraft with a Monday goal cannot enter Sunday’s 22:00 planning cutoff on the basis of shift credit. The next modeled cutoff is Monday at 06:00. Labor and material history remain available through their actual observation cutoffs.

The role replay has 42 historical training shifts followed by four selectable openings. The training exercise uses short, verified plans with explicit carryover and separate completion events. The four demonstration cutoffs use fixed input CSVs and an independently checked network. The 50,000-job reference is a separate replay, with deliberately sparse completions. Its diagnostic closeouts have no personnel meaning.

## Who uses which evidence

|View|Purpose|
|---|---|
|Priority work|Check open commitments and blocked work by aircraft rate, dependents and time. Filter to Needs attention for current overdue and blocked commitments. Search by line, SOI, aircraft, crew name or synthetic BEMSID.|
|Lead dispatch and My work|Inspect the verified slot and crew, acknowledge, report completion or retract an incorrect report. Reports have their own journal. Actual completion credit requires source evidence.|
|Mechanic history|Filter by duty and team. Open a BEMSID, then a historical SOI to inspect distinct labor transactions. Profiles show frozen assignments and the duty roster.|
|Quality|Check inspection appointments and all required predecessor releases. A planned inspection still requires a physical release.|
|Inspections|[Compare the frozen lead list with observed CI findings](INSPECTIONS.md). Check the remaining allowance per baseline, real crew effort, material receipt, signoff and revalidation. The separate [customer route](http://127.0.0.1:3000/customer?view=inspections) receives only the published inspection outlook.|
|Supply chain|Compare opening ETRAC records with intrashift revisions and missed ECDs. Trace each line and SOI, view its affected jobs, or simulate an isolated receipt. PK-317 makes a sixth release forecastable but moves two other releases later.|
|Support desk|Find direct stops and affected dependents. Open an operation for its root cause, evidence links and issue routing.|
|Manufacturing and industrial engineering|Both groups share one precedence thread and its original related work owner. Industrial engineering also reviews duration differences. An incorrect, duplicate, cyclic or missing relationship can be refused. Select **Carried over** for earlier open issues. Each review stores the original context even when the SOI has since completed. Replies record the plan and credited shift of the response. Returning to an older snapshot hides later replies and rejects stale edits. A disposition cannot modify the authoritative schedule or network.|
|Fleet and customer|Compare goal, projected release, coverage and open work. The [printable customer route](http://127.0.0.1:3000/customer) requests only the customer projection, omitting economics and crews. Anyone with access to the application can still reach the other APIs.|
|Performance|Review the most recent closed score, pooled periods, trends, position and team contributions and original SOI outcomes. The daily grade and intrashift observations have separate purposes.|
|Scale replay and Data sources|Inspect the matched runs, coverage, blocked counts, measured readiness and prior-board reconciliation. Open the source catalog and contracts.|

### Is the board ready within 15 minutes?

Open **Scale replay** and check **15-minute test**. The badge counts the ordinary refresh paths in the selected synthetic trial. The two maxima are measured independently. The same path need not be slowest for both. Choose a replay cut to compare input pull, verified file, desktop, phone and forecast times. Each value is cumulative. The phone column follows the complete desktop check. Tap **How is readiness measured?** for the clock and coverage rules. The file-only control withholds the display verdict.

The `/api/v1/reference` response includes `pull_timing` in seconds per mode and `readiness` for the whole selected trial. Use `measured_display` before reading `passed` and `slowest_display_s`. These values are null when only the file was verified. A successful board check says nothing about unresolved aircraft finishes. Check release coverage and the known subtotal separately.

### How assignments use experience

The measured fleet method uses [approved role and task assessments](FLEET_SEARCH.md#assignment-evidence-and-verified-opportunities). On an unprotected job it prefers higher assessed experience below the synthetic 150-minute threshold and lower assessed experience for a verified delay of at least 150 minutes. A later slot must fit the same resource calendar, tools, qualifications and downstream bookings without moving any aircraft finish. Unknown slack, incomplete approval and a required mentor each limit how people can be exchanged. The opportunity check cannot change the plan's time. Historical clocks are evidence of exposure only.

**Historical UTC exercise.** The following 90-minute demonstration predates the assessment policy and is separate from the fleet study.

The task schedule comes first. The planner selects a verified fleet schedule using the configured milestone and penalty curve. A separate deterministic pass can change named crew on the lead shift before freeze. It cannot move a task, change forecast personnel, lose a placement, change a release or penalty, or move protected commitments. It retries substitutions and same-slot swaps, rechecks the affected shift ledger and independently verifies the result. This is a bounded preference search, with no claim of finding every possible crew combination.

Only the task team on the active roster with the role, full-window certification groups, availability and sufficient hours may work. The example uses 72 synthetic identities on three disjoint 24-person rosters. External duties, activation limits, travel, protected crews and other hard constraints still apply. A worker on a later shift can appear in history without entering the current candidate pool.

A **touch** is one distinct, valid, positive-duration posted clock transaction on the exact BEMSID and SOI, known at the planning cutoff. The latest visible revision wins. Duplicate imports add nothing. A void removes the touch. Ambiguous revisions, changed identity and invalid intervals fail validation. A complete fixture census permits a zero count. Uncovered history is unknown. The archive binds the as-of postings, covered identities, SOIs and policy to the plan.

- Below the **synthetic 90-minute** slack threshold, prefer more touches. WO-4120 has 60 minutes. SIM-M004 has six prior touches and is eligible. SIM-M028 has nine and is off shift.
- At or above 90 minutes, prefer fewer touches where feasible for development. WO-4182 illustrates a qualified zero-touch assignment.
- Unknown slack, unknown incumbent history, protected work and inspection pools retain the original assignment. Slack here is a conservative estimate to the next fixed dependency, station bound or goal/release bound. It gives no permission to delay work. The clock preference does not shorten durations or confer qualifications.

Touch count measures exposure. Rework, split clocks and interruptions can increase it. A fresh unique SOI may have no history. Validate against duration, first-pass quality and supervision needs before treating it as a proficiency signal. No tenure, pay or individual performance grades are inferred.

### Which job could delay a release?

Open the [opening analysis](http://127.0.0.1:3000/?work=impact&elapsed=0#priorities) or [noon list](http://127.0.0.1:3000/?work=impact#priorities). Choose **If missed** under Work list. The tracker removes confirmed assignments from this list. Its timestamps do not enter the scenarios. An individual assignment's detail panel can also open the original analysis after a confirmation.

Each exercise delays one SOI and its current-shift descendants until at least the next cutoff. It pins every unaffected shift booking, prevents backfill and preserves existing hard constraints. A protected booking on the affected path stops the simulation. The solver recomputes a conditional forecast from the opening inputs. The independent verifier checks the result against the original rules and the additional scenario restrictions. No alternative is written as a plan, acceptance or observation.

At opening, WO-4120 affects WO-4123 and WO-4126. All 49 independent bookings stay fixed. The missed chain moves the modeled AC-202 release 480 minutes later and adds 3,360 synthetic units for that aircraft. Costs for only five of the 12 aircraft are comparable. The total fleet difference is unknown. At noon, WO-4120 has source confirmation. The remaining WO-4126 scenario shows an increase of 1,155 units for a 165-minute delay.

Escalate protected work, missing recoveries and lost release coverage. For later releases, the list highlights the largest individual aircraft increase in each scenario. The details include changes to other aircraft, including improvements. Unpriced scenarios remain visible. A zero increase for one aircraft gives no assurance that another release is safe. Scenarios overlap and must never be added. They measure forecast sensitivity given a missed job. They cannot establish actual cost, causation or an employee's performance.

### One score with a traceable denominator

For each plan, reconcile its original assignments against the **next source cutoff**. Use completions with matching SOI and aircraft, physical finish in (opening, closing] and observation by closing. Credit the original duration times crew size exactly once. Missing rows without proof stay unresolved and withhold the affected score. New jobs, self-reports and unrelated completions cannot earn planned credit. Copying or comparing two dispatch lists alone would lose the distinction between blocked and finished work.

Pool standard person-minutes before calculating. B is frozen obligation, E verified relief, P earned planned minutes, X eligible extra work and S deliberate sequence exceptions. With D = B − E, the synthetic formula is

```text
60 × min(1, (P + X) / D) + 40 × P / D − 10 × S / B
```

Clamp to 0–100 and round half up once to one decimal. Missing evidence or no net obligation withholds the score. The target of 90 and adjustment rules are unconfirmed. The replay grants no implicit relief, extra credit or sequence deduction, so E, X and S are zero. A lower score can reflect missing parts, access, staffing or quality gates. Inspect the original work before attributing cause.

Job priority uses synthetic late-hour exposure per aircraft, then distinct downstream jobs, start time and ID. The lead list puts scheduled time first. Multiple jobs on one aircraft share its rate. Do not sum those rates or interpret one as guaranteed savings. Receipt scenarios re-solve and verify all protected bookings. A change in forecast coverage prevents a fleet savings claim.

## Storage and sources of truth

The default database is `results/roster-workspace.sqlite3`. Set `--db` to isolate exercises. The archive is append-once per cutoff, with content and identity checked on readback. A conflicting capture fails. Use a separate database for a different fixture or calendar. Earlier two-shift exercises remain in their own databases. The journal records feedback and handoffs at their actual recording time. The tracker uses simulated observations, from elapsed minute 0 through 479, defaulting to 360. The UI polls the journal every 15 seconds while visible outside a dialog. It does not poll production systems.

|Fact|Synthetic authority|
|---|---|
|Scope and obligations|Cutoff events, explicit work, calendars, staff and protected slots in `demo_shifts.py`. The independently checked frozen baseline owns the dispatch list.|
|Completion and intrashift evidence|`fixtures/synthetic_completions.csv` for demonstration shifts, with separate finish and observation times.|
|Material status|`fixtures/synthetic_etrac.csv` contains per-impact part number, exact line string, SOI, need, ECD, status, effective time and recorded time. Both times must be visible. An estimate never releases work. Only a confirmed receipt satisfies an active requirement. A removal withdraws that requirement. Reopening reinstates the stop.|
|Labor|`fixtures/synthetic_clock.csv` contains revisioned postings per BEMSID and SOI. `workforce.py` supplies the synthetic directory and positions.|
|Customer inspection evidence|The separate synthetic exercise in `inspection_demo.py` supplies exact links and time-stamped source events. `inspection_events.py` folds visible revisions and `inspections.py` compiles the gates for the same planner. Read `plan_id` and `opening_revision` on this exercise. Do not join it to the control room by time alone.|
|Reported activity|SQLite journals with revision and version checks. Review states include Reported, In review, Needs detail, Accepted, Declined and Closed. A new report or a review cannot replan work.|
|Forecast and performance|The verified solver creates conditional forecasts. The next source snapshot closes the previous frozen plan. These are distinct records.|

Production integration would require authorized feeds, identity and field-level access, freshness and correction rules, acceptance records, change approval and resolution of the limits in [CONSTRAINTS.md](CONSTRAINTS.md). No real mappings, credentials or project-specific endpoints belong here.

## Integration contract

Bookmark a replay time with `?shift=night&elapsed=0#tracker`. Priority links accept `work=open`, `attention`, `impact`, `assigned` or `blocked`. Invalid date or organization links show an error before displaying a score.

OpenAPI is served at `/openapi.json`. All paths in the table use the `/api/v1` prefix. The four selectable role snapshots are `?shift=day` (default), `second`, `night` and `following`. The lookup key is a replay selector. Use the returned `shift_number` and `credit_date` for reporting. Match responses by revision and frozen plan ID before combining facts. Send JSON bodies for writes. Writes are confined to the exercise journal.

The OpenAPI 3.1 document describes the success payloads for 58 versioned operations. `contracts.catalog` supplies the same source manifest over REST and MCP. Match `plan_id` and `revisions.opening`, `revisions.materials` and `revisions.labor` to the frozen plan. Check the reporting date against `credit_date`. The catalog names the authority for each fact and the keys used to join records. A source revision is evidence of which synthetic inputs were used. For freshness checks, a server-bound grant and a durable publication reference, see the [separate private rehearsal](service_lab/README.md).

|Path|Contract|
|---|---|
|GET /outlook/decisions|ECD command panels. Choose `scene`, `panel`, `elapsed` and optional organization. Use `aircraft` outside overview. The intervention and impact lists support `q`, `filter` and `offset`. Match study and forecast revisions before comparing results.|
|GET /snapshot, /sources|Verified view and revision or the catalog of synthetic source responsibilities.|
|GET /calendar|Pass an offset-aware ISO timestamp with `at`. Omit it for the selected opening. Returns physical window, zone, credit date and shift number.|
|GET /baseline, /closure|Frozen dispatch for the selected opening, or the previous shift's outcome. Pass `plan_id` for a specific previously closed shift visible at this cutoff.|
|GET /jobs, /dispatch|Filter by aircraft, team, status, exact person, BEMSID, SOI or line number. Dispatch contains only verified lead work.|
|GET /jobs/{id}|SOI, aircraft, predecessor paths and causes.|
|GET /tracker|Supply `elapsed` in the range 0–479 for provisional totals, reports, ETRAC changes and assignment evidence. The end of the shift belongs to the next source snapshot.|
|GET /priorities|Opening work ordered by exposure. Excludes forecasts. With `elapsed`, set `view=open` to omit confirmed work or `view=attention` for overdue or blocked dispatch assignments.|
|GET /miss-impact|Read-only cutoff sensitivity for each frozen SOI. Filter by `soi`, `level` and `unit`. Each record gives its affected set, protected conflicts, independent bookings kept and per-aircraft changes if the alternative verified. `fleet_delta` requires both full totals.|
|GET /etracs, /shortages|Revision history known at opening or at optional `elapsed`. Exact `etrac_id`, `part_number`, `line_number` and `soi` filters. Shortages returns active opening impacts with receipt simulations.|
|GET /mechanics, /labor|Search mechanics by `bemsid`, `soi`, `team` or `duty` (all, on, 1, 2, 3). Labor requires both BEMSID and SOI and returns the underlying posted clock entries.|
|GET /inspections|Read the separate inspection plan, observations, previous close, actual tags, allowances, ETRAC and sensitivity. Use `shift` and `elapsed` from 0 to 479. The API defaults to the cutoff. The shared screen clock opens at 360 by default. `revision` identifies the observation. `opening_revision` and `plan_id` stay fixed within the shift.|
|GET /inspections/customer|Restricted published inspection summary for a shift. The customer route rejects intrashift filters and omits tag identifiers, personnel, estimated workloads and penalties.|
|GET /performance, /rollup|History and latest close or period-specific closed performance. Use `period=shift` and optional `plan_id`, `period=day&date=YYYY-MM-DD` or `period=range&start=...&end=...`. Optional duty 1, 2, 3 or all. Group by team, superintendent or MBU. `coverage` reports expected and closed shifts.|
|GET /fleet, /customer|Internal forecast or limited lookahead. An unresolved finish or cost is null.|
|GET /economics|The archive of the selected method on the independent Eastern workload. Supply `scene` of `initial`, `quiet`, `busy`, `late`, `removal` (default), `fallback` or `recovery`. The cutoff routes use this selector and reject `shift`. Check the full penalty, priced subtotal, coverage and any null change.|
|GET /economics/study|Read-only evidence across matched cutoffs. Use `cohort=all`, `unseen` or an individual workload key from `options`. Choose a method key in `against` (default `baseline`). Full and partial differences are mutually exclusive. `bounds` gives fleet limits for fully priced cutoffs only. Each case includes `quality`. A partial case has no baseline total, fleet improvement or captured share. Values ending in `_bp` are integer hundredths of a percentage point. No shift or scene parameter.|
|GET /economics/dispatch|Frozen assignments with crew, BEMSID, SOI, timing, protection and separate quality appointments. Match `plan_id` and `revision`.|
|GET /outlook|The separate ECD-based synthetic plan for `scene`. Includes timing, firm plan ID, selectable economic comparisons, conditional counts and source dates.|
|GET /outlook/study|Matched ECD forecast methods. Supply `cohort` and `against` as for `/economics/study`. Availability is bound to each cutoff. Missing timing types are null in shorter workloads. The shift view stays fixed.|
|GET /outlook/inspections, /economics/inspections|Measured baseline, released and reserved work, findings, write-up status and visit windows by `scene`. Optional `level` and `unit` include both baseline ownership and the inspection team.|
|GET /outlook/visits, /economics/visits|Customer projection. Accepts only `scene`. Each visit has status, event or window start and optional end.|
|GET /outlook/training, /economics/training|Certification opportunities for `scene`, `level`, `unit` and `window` (shift, day or week). No qualification changes.|
|GET /outlook/parts|Part, line, SOI, original ECD, date used, cap, overdue status, actual arrival, revision history and separate hold estimates for a scene. To include `effect`, pass the exact `impact` ID from the chosen scene. Follow `next_offset` in pages of 50. It counts distinct linked jobs and separately reports those still waiting on this part.|
|GET /outlook/dispatch, /outlook/board|The firm opening plan as structured data or verified complete HTML.|
|GET /outlook/forecast|Same filters as the arrivals-only forecast, plus `status=Conditional`. The conditional rows are outside the accepted dispatch list.|
|GET /outlook/job|Trace one `key` across the expected schedule with associated material and hold dates.|
|GET /outlook/runtime, /economics/runtime|Seven saved runs for the chosen scheduler by default. Optional `scene` includes only runs through that cutoff. Each record has separate board and forecast elapsed times, eight stage durations, fallback and verification status.|
|GET /blocker-review|Use `timeline`, `scene`, its `plan_id` and flat period filters to read original and adjusted scores and the missed-work handoff. The shared log is opened read-only. A fresh hosted tab has no journal.|
|POST /blocker-review|Read a queue or submit one versioned event. Hosted exercises keep the journal in the body to prevent leaking free text into URLs.|
|GET /outlook/tracker, /outlook/performance|Intrashift evidence and closed results against firm work, with the same time and organization filters as their respective economics endpoints.|
|GET /economics/board|The complete verified interactive HTML for the shift, including all rows and controls.|
|GET /economics/forecast|Pages of up to 50 real SOIs, including blocked reasons. Optional `aircraft`, `q`, `status` (Committed, Forecast, Blocked) and `offset`. Use `focus` (critical, protected, unknown, development) alone or with Committed for the same review filters as the app. Follow `next_offset` while checking both `plan_id` and `forecast_revision`. The `job` key is unique within a cut. Use aircraft, line and SOI together for recurring inspections.|
|GET /economics/tracker|Use `elapsed` 0–479 for provisional reports or 480 to request a verified close when the next snapshot exists. The default is 360. Optional `team` applies before aggregation. Source revisions, projected slack, due work, unconfirmed work and earned minutes refer to the same frozen assignments.|
|GET /economics/performance|Read closed performance visible at `scene`. Choose `period=shift` with an optional earlier `opening`, `period=day&date=YYYY-MM-DD` or `period=range&start=...&end=...`. Day and range allow `duty` of all, 1, 2 or 3. Filter by `level` and `unit` and set `group` to team, superintendent or mbu. Use `results.score` for a complete headline. A null result means there is no earlier close.|
|GET /economics/job|Use the precise `key` from a job row or a traversable edge. Returns one step in the predecessor and successor graph, relation, lag, cutoff state, required roles and certifications, tool, holds and receipts.|
|GET /reference, /reference/closure|Independent scale evidence. Specify `scene` and optionally `status`, `q` and `offset`. Pages contain up to 25 jobs. A prior-board comparison requires the original run directory. With no attachment the dashboard requests `sample=current` for the latest three-shift display measurements. The default API sample is the original file control.|
|GET /reference/board|Complete verified static HTML from an attached experiment for `scene`. Use `sample=inspections` on all three reference paths to select the separate CI run and bind `--inspection-reference` to its original directory for underlying jobs, appointments, closeout and board access. Independent of page and search filters. The scale summary includes `display_timing` only for browser-measured runs.|
|GET /reviews, /events, /handoffs|Review threads and events include earlier plans in this archive through the selected snapshot. Each thread includes `origin`, `evidence`, `carried` and `history`. Use integer cursor `after` within a snapshot. Handoffs are specific to one plan.|
|POST /reviews|New ticket with revision, job, actor, kind and note. Supply related SOI and relation for precedence or observed minutes for duration. Reply with revision, ticket, version, actor, state and note.|
|POST /handoffs|Submit revision, job, assigned actor, state, version and optionally elapsed minute. Start at version 0 with Acknowledged. Use the last event ID and Completion reported next. A retraction returns to Acknowledged. Stale versions and backdated updates are rejected.|
|POST /ask|Question, optional prior context ID and optional elapsed minute. Returns an answer, linked IDs, context, source, as-of time and revision.|

The tracker, priorities, mechanics, closure and rollup projections accept `level=fgi`, or `level=team`, `superintendent` or `mbu` with a corresponding `unit`. A date range or duty filter selects from the history visible at that cutoff. Check the selection markers on the trend before aggregating. The pooled summary and the group totals are already calculated on the selected shifts.

```sh
base=http://127.0.0.1:3000/api/v1
curl -s "$base/calendar?at=2026-12-20T22:00:00Z"
curl -s "$base/etracs?line_number=0205&soi=WO-4186&elapsed=360"
curl -s "$base/dispatch?bemsid=SIM-M004&soi=WO-4120"
curl -s "$base/inspections?shift=second&elapsed=90"
curl -s "$base/inspections/customer?shift=night"
curl -s "$base/reference?sample=inspections&scene=removal"
curl -s "$base/economics?scene=late"
curl -s "$base/economics/study?cohort=unseen&against=search"
curl -s "$base/outlook/study?cohort=unseen&against=search"
curl -s "$base/economics/forecast?scene=busy&focus=critical"
curl -s "$base/economics/forecast?scene=busy&status=Blocked&q=A13-0141"
curl -s "$base/economics/job?scene=busy&key=A13-0141"
curl -s "$base/economics/tracker?scene=busy&elapsed=240"
curl -s "$base/economics/tracker?scene=busy&elapsed=480"
curl -s "$base/economics/performance?scene=recovery&period=day&date=2031-01-02&group=superintendent"
curl -s "$base/economics/performance?scene=recovery&period=range&start=2031-01-02&end=2031-01-03&duty=3&level=mbu&unit=Assembly"
curl -s "$base/miss-impact?soi=WO-4120"
curl -s "$base/labor?bemsid=SIM-M004&soi=WO-4120"
curl -s "$base/priorities?level=team&unit=Structures&elapsed=360&view=attention"
curl -s "$base/rollup?shift=following&period=day&date=2031-03-18&level=mbu&unit=Assembly&group=superintendent"
curl -s "$base/ask" -H 'Content-Type: application/json' -d '{"question":"Which SOI is impacted by PN-8613?","elapsed":360}'
```

### Example material lookups

```sh
curl -s 'http://127.0.0.1:3000/api/v1/outlook/parts?scene=busy'
curl -s 'http://127.0.0.1:3000/api/v1/outlook/parts?scene=busy&impact=SIM-LONG'
curl -s 'http://127.0.0.1:3000/api/v1/outlook/job?scene=busy&key=A29-0141'
curl -s 'http://127.0.0.1:3000/api/v1/outlook/forecast?scene=busy&status=Conditional'
curl -s 'http://127.0.0.1:3000/api/v1/outlook/tracker?scene=busy&elapsed=465'
curl -s 'http://127.0.0.1:3000/api/v1/outlook/tracker?scene=busy&elapsed=465&level=mbu&unit=Assembly'
curl -s 'http://127.0.0.1:3000/api/v1/outlook/tracker?scene=quiet&elapsed=480&level=superintendent&unit=Position%203'
```

### Agent clients

Ask FOCUS uses deterministic graph traversal and keyword matching. Ask `Fleet plan busy customer inspections`, then `Revalidation A06 CHECK-01`. The reply distinguishes recorded events, frozen appointments and forecasts and links directly to Quality and the SOIs. Try `Fleet plan busy training priorities` and `Fleet plan busy valid excuses`. The latter gives policy guidance and a route to the reason log. It cannot read teammate notes. For the measured replay, try `Fleet replay busy · What is blocking A13-0141?`, `Fleet replay busy tracker at minute 120` and `Fleet replay busy shift close`. Ask `Fleet replay recovery performance 2031-01-02 shift 3` for the overnight score. `Fleet replay busy performance 2031-01-02` withholds the daily grade at the earlier cutoff. `Fleet replay recovery performance 2031-01-02 through 2031-01-03 for team work` shows range coverage. Use `Fleet replay removal lower bound` to see the maximum possible reduction for that exact measured schedule. Try `What if WO-4120 slips?`, `Why WO-4111?`, `Which part?`, `Touches for SIM-M004 on WO-4120`, `FGI score 2031-03-18` or `Sunday 10pm credit date`. It has no external model, arbitrary query execution or authority to change evidence.

- **Model Context Protocol** uses stdio. With `mcp==1.29.0`, configure a client to run `python /absolute/path/to/agent_stdio.py`. The nineteen read-only tools are `trace_job`, `lead_assignments`, `ask_focus`, `mechanic_history`, `closed_performance`, `priority_work`, `fleet_plan`, `planning_dates`, `fleet_economics`, `fleet_work`, `fleet_job`, `fleet_tracker`, `fleet_decisions`, `fleet_performance`, `fleet_runtime`, `fleet_training`, `fleet_inspections`, `fleet_study` and `customer_inspections`. Use `fleet_plan` and `planning_dates` to inspect the selected forecast. `fleet_inspections` reads internal Quality evidence for a measured cutoff. Use the exact line as a string when an SOI repeats. Filter by `key` to trace an issued CI tag back to its SOI. Keep this internal service separate from the restricted customer page. `fleet_training` returns scoped packages and up to three training paths per package. It defaults to the ECD plan and supports exact synthetic BEMSID filtering. For linked work, pass `impact=SIM-LONG` to `planning_dates` or ask `Fleet plan busy which jobs depend on the valve?`. Pass `timeline=outlook` to `fleet_work`, `fleet_job`, `fleet_tracker` and `fleet_performance` for the same scene. Their default timeline is the arrivals-only control for existing clients. Match the plan ID on every response. Use `fleet_performance` with `scene` and the performance filters above to pool closed shifts. Use `fleet_study` with `cohort` and `against` for the read-only comparison. Set `timeline=outlook` for the ECD study or `timeline=control` for the arrivals-only comparison. Each timeline has its own coverage, input revision and selected scheduler. The other economic tools use `scene` for the independent fleet replay. A request for `fleet_performance` on the initial snapshot with no filters returns a null result until the first close. `fleet_work` supports the committed `focus` filters. `fleet_economics` supplies each aircraft’s `delay_480` sensitivity and the current part impact. The last tool serves the internal synthetic inspection exercise. Ask about CHECK-01 or CI-01-012 with elapsed minute 360 for the first partial write-up. Tools support structured objects and text. Set `include_miss=true` on `trace_job` to inspect an assigned job’s cutoff sensitivity. Resources include `fgi://snapshot/customer`, `fgi://snapshot/sources`, `fgi://shift/{shift}/baseline`, `fgi://shift/{shift}/closure`, `fgi://shift/{shift}/tracker/{elapsed}`, `fgi://fleet/{scene}/dispatch` and `fgi://outlook/{scene}/dispatch`. This process rebuilds the synthetic cutoffs independently and excludes local journal writes.
- **ACP** means Agent Communication Protocol in this exercise. The service supports GET `/ping`, `/agents`, `/agents/fgi-guide` and synchronous POST `/runs` with one plain-text question. Streaming, stored runs, cancellation, sessions and other ACP variants are outside this subset. No external agent endpoint is contacted.

```sh
curl -s http://127.0.0.1:3000/runs -H 'Content-Type: application/json' -d '{"agent_name":"fgi-guide","mode":"sync","input":[{"role":"user","parts":[{"content_type":"text/plain","content":"What if PK-317 arrived now?"}]}]}'
```

### Verification

Install the pinned [fleet requirements](requirements-fleet.txt) and run `python -m unittest -v` for the full suite. The optional comparison with OR-Tools has a separate dependency. Optional browser checks use Playwright 1.62.0, a compatible local Chromium and installed Firefox and WebKit engines. Override `CHROMIUM`, `FIREFOX` or `WEBKIT` with an executable path as needed. The test creates a separate temporary database. Use isolated Python environments for SDKs whose dependency ranges differ.

```sh
FGI_SCREENSHOTS=results/screens python check_ui.py
python -B -S -m unittest -v test_first_shift
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_roles.py
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_roles.py --connect
SCREENSHOTS=results/fleet-screens ENGINES=chromium,webkit,firefox python check_economics.py
SCREENSHOTS=results/fleet-screens ENGINES=chromium,webkit,firefox python check_study.py
SCREENSHOTS=results/fleet-screens ENGINES=chromium,webkit,firefox python check_fleet_results.py
ENGINES=chromium,webkit,firefox python check_fleet_board.py
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_fleet_navigation.py
ENGINES=chromium,webkit,firefox WIDTHS=320,390,768,1440 python check_fleet_navigation.py --control --connect
ENGINES=chromium,webkit,firefox python check_mobile.py
ENGINES=chromium,webkit,firefox python check_inspections.py
# Attach the three-shift 50k run generated by the README commands
FGI_REFERENCE=results/rotation-crew python check_ui.py
python workspace.py --reference results/rotation-crew
# Optional complete timed browser benchmark in a fresh output directory
python check_readiness.py --out results/render-verified
python audit_report.py results/render-verified/report.json --files
FGI_REFERENCE=results/render-verified python check_ui.py
# Additional end-to-end check from generation through a fresh app and both clients
python check_delivery.py --out results/complete-delivery
python audit_delivery.py results/complete-delivery/report.json results/complete-delivery/delivery.json --files
# Optional response validation using jsonschema 4.26.0
python check_contracts.py
FGI_REFERENCE=results/render-verified python check_contracts.py
# Optional SDK checks
python check_mcp.py
python check_acp.py
```

The fleet decision check navigates a different browser time zone, including the overnight gate, release, shortage, lead board, approved experience, exposure, closure evidence and unpriced states. On the command line, `python fleet_release.py --verify` regenerates the synthetic source, unpacks each expected file in a temporary directory and independently checks the full held-out schedules. See [the benchmark guide](FLEET_SEARCH.md) for matched timing.

The scale view checks matched hashes, reconstructs normalized facts and verifies the saved forecast and lead board before exposing a page. Comparing successive sources is extra diagnostic work. No partial page stops a readiness timer. Browser simulations test small viewports and touch interactions, with Firefox using its touch-enabled narrow desktop viewport. They do not certify physical phones or external-network latency.

The extra application batch starts a single monotonic clock before generating the synthetic sources. It runs all 21 paths in sequence, checks the published files, starts a new workspace with an empty journal, then navigates desktop and phone through the application. Each client reads all 52 assignments across pages, checks the corresponding CSV, visits the tracker, supply, intervention priorities and closed performance, and opens all seven full-scale lead boards. The role exercise and scale exercise have separate job populations.

In `delivery.json`, all timestamps ending in `_s` except `worst_ordinary_s` are elapsed from this batch start. `benchmark_done_s` includes initial builds and exceptional recovery. Each `role_s` marks the role checks and each `elapsed_s` marks a complete 365-row board reached through the workspace. `complete_s` includes the final phone check. `charged_s` includes teardown. The 900-second batch check is additional stress testing. The ordinary shift gate still uses each path's original cutoff or first pull through its verified board. An audit can compare digests and reported clocks. Reproducing elapsed time requires a fresh measured run.

## Intervention during the shift

Open [Assembly at 13:45 Eastern](http://127.0.0.1:3000/?cut=busy&view=tracker&at=465&scope=mbu%3AAssembly&queue=review#outlook) or choose **Tracker**. Scope selects all FGI, a team, an MBU or a superintendent position on that opening shift. A bookmark keeps the reporting group, cutoff, time and queue. Free-text searches and BEMSIDs stay out of the URL. Results links reopen the matching group at the following cutoff when the group has work.

The measured tracker and `fleet_tracker` MCP tool accept `level` and `unit` as in Results, or `team` on its own. `units` lists reporting choices and `organization_model` identifies the synthetic rotation. The plan carries no invented manager assignments. The tracker evaluates predecessor evidence across all teams before narrowing the list. Scope changes counts, minutes, review ranks and the closing score. Fleet ETRAC updates remain visible to all teams. A scoped review changes neither the underlying lead board nor forecasts.

`review_order` is the one-based queue for checking exceptions. Protected work comes first, then material blocks within each protection group. Within these groups, reviews consider zero slack, unknown slack, limited slack, then the remaining work. Flag unknown costs first within the same group and slack category. Then sort known eight-hour aircraft delay exposures from high to low, followed by due time and job key. No confirmation means the lead should check the posting. It does not establish lost productivity.

`delay_480` reprices the aircraft's original projected milestone eight hours later under the same curve, holding all other finishes fixed. A missing finish or price leaves it unknown. Never sum this exposure across SOIs. It does not predict what a particular intervention saves. Only the next snapshot closes the score, using pooled standard minutes.

## How long does one shift take?

Select **Run times** under Insights, the Board ready tile, or [run analytics](http://127.0.0.1:3000/analytics). The shift list compares the time to a complete board. Selecting a run shows its physical cutoff, credit date, eight intervals and elapsed times. Expand a stage for the measurement definition. The four summary figures always describe all normal shifts. The filter changes the history list. CSV includes all seven runs at source precision. No timings from unrelated search methods are added together. Ask FOCUS “Run times for this shift” or request `fleet_runtime(scene="busy", timeline="outlook")` over MCP.

Production would use a scheduled worker outside the HTTP request. One approved method would process a consistent cutoff, with validation of any cached rows and a timed full fallback. Only a verified, complete plan can open dispatch. A late or missing plan needs a visible operations alert. Never fill its spot with a previous shift's board. The next shift closes the previous score and freezes its own list. Live confirmations feed the tracker without changing the assignments.

Durations start at the earlier of the first pull or the cutoff. The data stage includes input acquisition, normalization, verification and any initial wait. Per-database latency, queues upstream of the first measured pull and remote devices remain unmeasured. The search deadline is 735 seconds after origin, with 120 seconds for verification and 45 for delivery inside the 900-second normal-cycle limit. The board time includes independent desktop and phone readback. Forecast elapsed time starts at the same origin. Forecast release duration is its extra time after the board.
