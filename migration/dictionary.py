"""Field-level intent. Built against FGI code, never against an enterprise database.

Each typed entry follows the declared field order. The builder fails on additions,
deletions or surprising order. Logical rows have explicit types. A field's last
optional segment is a list of discovery words, never a claim about source names.
"""

import ast
import re
import sqlite3
from dataclasses import fields, is_dataclass
from importlib import import_module
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
catalog = []
SOURCE = "Input"
DERIVED = "Derived"
SETTING = "Policy"
LOCAL = "SQLite"
FIXTURE = "Fixture"
PROPOSED = "Proposed"
OUTPUT = "Output"
SCOPE = "Scope & identity"
WORK = "Jobs & dependencies"
LABOR = "Staffing & skills"
MAT = "Supply & holds"
CI = "Customer inspection"
COST = "Fleet economics"
OPS = "Shift operations"
FEED = "Engineering feedback"
RUN = "Run times & lineage"


def sqlite_layouts():
    """Inspect only literal table definitions in the local journals."""
    with sqlite3.connect(":memory:") as db:
        for filename in [
            "worklog.py",
            "shift_cycle.py",
            "fleet_claims.py",
            "service_lab/ledger.py",
        ]:
            tree = ast.parse((ROOT / filename).read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    sql = node.value.strip()
                    if sql.startswith("CREATE TABLE IF NOT EXISTS "):
                        # The isolated service journal defines four tables in one DDL literal.
                        db.executescript(sql)
        return {
            key: {
                name: typ + (" PK" if pk else " required" if required else " nullable")
                for _, name, typ, required, _, pk in db.execute(
                    "SELECT * FROM pragma_table_info(?)", (key,)
                )
            }
            for (key,) in db.execute(
                "SELECT name FROM sqlite_schema WHERE type = 'table'"
            )
        }


SCHEMAS = sqlite_layouts()


def define(
    code, table_suffix, layer, domain, title, grain, join, check, body, *, source=None
):
    # These are proposed application destinations. Never infer a source binding
    # from them. Keep the object name portable to 30-byte Oracle identifiers.
    table = "FOCUS_FGI_" + table_suffix
    suggested = "WEB_APP." + table
    if (
        not re.fullmatch(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*", table_suffix)
        or len(table) > 30
        or any(d["suggested_table_name"] == suggested for d in catalog)
    ):
        raise ValueError(f"Invalid or duplicate suggested table for {code}")
    if layer == LOCAL:
        layout = SCHEMAS[code]
    elif source is None:
        module, kind = code.split(".")
        record = getattr(import_module(module), kind)
        if not is_dataclass(record):
            raise ValueError(code)
        layout = {
            f.name: str(f.type)
            .removeprefix("<class '")
            .removesuffix("'>")
            .replace("typing.", "")
            for f in fields(record)
        }
        source = module + ".py"
    else:
        layout = None
    columns = []
    for line in body.strip().splitlines():
        key, meaning, *hints = line.strip().split("|")
        key, *datatype = key.split(" ", 1)
        if len(hints) > 1 or not meaning or not key:
            raise ValueError(line)
        typ = layout[key] if layout is not None else datatype[0]
        columns.append(
            dict(name=key, type=typ, intent=meaning, search=hints[0] if hints else "")
        )
    names = [c["name"] for c in columns]
    if len(names) != len(set(names)) or (layout is not None and names != list(layout)):
        raise ValueError((code, names, layout))
    catalog.append(
        dict(
            id=re.sub("[^a-z0-9-]+", "-", code.lower()),
            contract=code,
            suggested_table_name=suggested,
            layer=layer,
            domain=domain,
            title=title,
            grain=grain,
            join=join,
            check=check,
            source=source,
            columns=columns,
        )
    )


define(
    "fgi_scope.Event",
    "AIRCRAFT_EVENTS",
    SOURCE,
    SCOPE,
    "744, job and constraint history",
    "One known change on one aircraft. Order by UTC instant and sequence.",
    "Attach the aircraft key to each job or constraint event. Apply the recorded-time filter before calling evaluate.",
    "Reject ambiguous ordering. Replay history before 744. A later goal revision can change entry without changing the economic baseline.",
    """
    at|Timezone-aware event instant used for replay. Select only revisions actually available by cutoff.|effective change history
    sequence|Stable global tie order for equal instants. Unique with at, even across aircraft.|event sequence change ordinal
    aircraft|Canonical aircraft key across history. Preserve the separate line locator.|airplane unit serial
    kind|scheduled_date, actual_unload, open_job, complete_job, add_constraint or remove_constraint. Actual unload never controls entry.|event type status change
    value|ISO site date for scheduled_date, empty to clear it. Otherwise the normalized job key or the named constraint token as appropriate.|scheduled milestone unload goal date
    """,
)
define(
    "fgi_scope.Result",
    "AIRCRAFT_ELIGIBILITY",
    DERIVED,
    SCOPE,
    "Eligibility at cutoff",
    "One aircraft at one physical cutoff.",
    "Join open_jobs to Case.jobs by normalized key and aircraft. Keep pre-gate rows for dependency facts.",
    "Compare sets to an independent open-work and goal census. Count unknown dates explicitly.",
    """
    aircraft|Stable aircraft identifier after identity resolution.
    scheduled_date|Current scheduled 744 unload date in the site calendar. Null means the goal is missing.|planned target unload milestone
    open_jobs|Sorted open job keys after completions and any explicit reopening.
    active_constraints|Remaining aircraft-level stop tokens after matched additions and removals.
    status|no_open_work, unknown_date, in_scope or pre_gate. Only in_scope enters dispatch.
    first_scheduled_date|First nonempty known scheduled goal retained independently for the original penalty clock.
    """,
)
define(
    "operation_identity",
    "SOI_IDENTITIES",
    PROPOSED,
    SCOPE,
    "Private operation key registry",
    "One stable operation instance per source and site, with a separate revision history.",
    "Resolve all incoming SOIs, predecessor references, ETRAC impacts, clock entries, tags and assignments through the same approved registry.",
    "Round trip leading zeros and test SOI reuse on two lines. Reject collisions or one-to-many links. Keep the private crosswalk outside the public checkout.",
    """
    site string|Site namespace used to select the calendar and source system.|plant facility
    system string|Origin of the durable source key. Prevents merging unrelated records with equal printed IDs.|source system
    source_key string|Immutable native operation-instance key, including any occurrence discriminator.|operation key work order
    aircraft string|Canonical aircraft identity. Do not infer it by slicing a display label.|airframe serial unit
    line_number string|Exact line for the operation, including leading zeros.|line number airplane
    soi string|Shop order identifier for the job task. Preserve the display value even when reused.|shop order operation task id
    job_key string|Unique internal Case.jobs key. All joins must resolve to exactly one instance.|normalized operation identifier
    """,
    source="model.py · Case.jobs / shift_cycle.py · Assignment",
)
define(
    "revision_envelope",
    "SOURCE_REVISIONS",
    PROPOSED,
    SCOPE,
    "As-known revision envelope",
    "One version of one source event, including corrections and withdrawals.",
    "Wrap each source fact before converting to Python rows. Reconcile source key and version against the pull manifest.",
    "A later recording cannot alter an earlier frozen board. Detect equal versions with conflicting payloads and deleted facts before replay.",
    """
    source_id string|Namespaced source and stream, including site. Store private identifiers only internally.|source feed
    event_id string|Durable logical event key shared by superseding revisions. Separate from the entity ID.|change document id
    version integer|Source-defined monotone revision within the event. Never use arbitrary physical row order.|version sequence revision
    entity_key string|Entity the event changes, such as a job, impact or hold.|business natural key
    effective_at instant|When this change takes effect. A projected future ECD is separately carried in the payload.|valid from effective timestamp
    recorded_at instant|When this revision first became available at the approved source boundary.|posted entered commit timestamp
    observed_at instant|When the integration first observed it. Retain with extraction cursor and availability policy.|ingest load capture timestamp
    action enum|Upsert, supersede or retract an event. Business removals are explicit events with their own meaning.|deletion void reversal
    sequence integer|Stable source order for same-time changes. Establish a governed order across feeds or reject ambiguity.|change ordinal
    payload object|Typed source facts with units, raw date precision and status provenance. No automatic null coercion.
    """,
    source="Integration proposal · precedes fgi_scope.evaluate",
)
define(
    "model.Case",
    "FLEET_SNAPSHOTS",
    DERIVED,
    WORK,
    "Normalized solve input",
    "One internally consistent, validated fleet snapshot for one cutoff.",
    "Assemble all aircraft and shared constraints before selecting eligible jobs. Run model.admit and independent scope checks.",
    "Check row-to-job ownership, all required references, complete calendars and versioned policy. Missing material, lock or roster evidence must not imply clearance.",
    """
    rows|All evaluated aircraft rows, including pre-gate and unknown-date aircraft.
    jobs|Normalized operation key to Job facts. Keys are separate from Job fields.
    slots|Chronological supply of compatible start slots and their whole resource calendars.
    cutoff|Physical snapshot instant as integer epoch minutes. Distinct from the performance credit date.
    zone|IANA site time zone, for example America/New_York in the replay.
    rules|Aircraft key to penalty rule. A missing rate leaves cost unknown.
    receipts|Legacy field containing cleared requirement tokens. Populate actual clearances from in-hand evidence or a removed impact. No receipt feed is required.
    completed|Completed prerequisite key to physical start and end minutes, including external work.
    locks|Protected bookings with exact job, crew and start. Changes require authoritative release.
    inspections|Optional compiled customer inspection graph with its version. A missing feed is different from an approved empty population.
    required_pairs|All-or-none pairs of open operations. Their timing relationship still requires an explicit edge.
    """,
)
define(
    "model.Job",
    "SOI_REQUIREMENTS",
    SOURCE,
    WORK,
    "Job requirements",
    "One operation per unique Case.jobs key. An SOI denotes a job task.",
    "Join by normalized operation key. Resolve child-to-parent edges, impact tokens, certifications and required seats in separate child collections before assembling this record.",
    "One missing requirement census blocks execution. Reconcile baseline and rework counts separately. Never multiply duration through a many-to-many join.",
    """
    aircraft|Owning aircraft key. Must agree with open-work and inspection history.|airplane serial unit
    minutes|Positive elapsed job duration in minutes. Labor effort also depends on seat count.|standard duration hours estimate
    roles|Ordered required crew seats. A repeated role means additional distinct people. Include required lead and mentor seats.|trade skill staffing craft
    parents|Incoming timing rules. An empty set must be backed by a complete routing census.|precedence dependencies
    parts|All applicable material or impact tokens, each requiring clearance for firm dispatch.|shortage kit part requirement
    tool|Single modeled shared tool type consumed by this job. Empty only if no tool is needed.|equipment fixture tooling
    earliest|Earliest permitted physical start in epoch minutes. Include validated release limits.|not before release start
    latest|Latest permitted finish, inclusive, in epoch minutes. Null means no hard deadline here. A 744 goal is economic.|finish by expiration end
    rework|True for corrective work, false for baseline. Preserve actual CI rework separately from projected counts.|nonconformance repair tag
    hold|Hard job stop, independent of aircraft constraints and material estimates.|stop work suspended
    requirements|Each crew member must hold one valid alternative from every group. None means unknown census and () means explicitly clear.|authorization qualification certification
    team|Required team. Legacy synthetic fallback uses the seat role as team. Resolve actual team explicitly.|work center crew organization
    """,
)
define(
    "model.Edge",
    "SOI_DEPENDENCIES",
    SOURCE,
    WORK,
    "Precedence and concurrency",
    "One directed parent relationship in a child Job.parents collection.",
    "Resolve both endpoints to operation instances. A parent may reside on another aircraft or in Case.completed.",
    "Reject cycles, unmapped predecessors, unsupported types and ambiguous lag units. Do not convert concurrency to finish-to-start.",
    """
    parent|Predecessor job key. The child key comes from the enclosing Job.|predecessor upstream operation
    kind|FS, SS, FF or SF select parent and child endpoints. SAME requires equal starts. OVERLAP puts the child start inside the parent interval. AFTER requires parent finish first.|dependency relation type simultaneity
    lag|Minimum elapsed minutes for the four endpoint types. Special concurrency rules use their own timing tests.|lag offset waiting cure
    """,
)
define(
    "model.Booking",
    "SOI_BOOKINGS",
    SOURCE,
    WORK,
    "Protected or proposed booking",
    "One job in a booking set. Source locks and solver proposals use the same shape.",
    "Join key to Case.jobs. Align crew to Job.roles in order. Compare every lock against the verified plan.",
    "Check exact start and names, qualifications and capacity. Fail on a conflicting lock. A prior forecast alone creates no lock.",
    """
    key|Normalized job key in this case.|work order operation id
    start|Exact slot start, integer epoch minutes. End is start plus Job.minutes.|locked scheduled start
    crew|Ordered, distinct roster keys for every required seat. Keep the employee identifier mapping separate.|assigned technician mechanic
    """,
)

define(
    "model.Slot",
    "RESOURCE_WINDOWS",
    SOURCE,
    LABOR,
    "Physical slot and resource supply",
    "One discrete eligible start window in the site calendar.",
    "Map approved calendar intervals and breaks to nonoverlapping slots. Each shift has a consistent roster. Reference people by roster key.",
    "The current verifier books at the slot start, charges external duties to the slot and counts tools per slot. Stop if real interval semantics cannot be expressed safely.",
    """
    start|Inclusive allowed booking start, epoch minutes. Use the instant as the slot key.|calendar interval shift start
    end|Boundary by which work in the slot must finish. Duration must fit inside.|availability end break start
    shift|Relative roster period shared by several slots. This index is separate from the credited shift number.|roster rotation shift code
    allowed|Set of aircraft accessible for this slot after applying station or area calendars.|station access position calendar
    roster|Roster key to Person. Include all members used in the activation denominator, including unavailable people only per approved rule.|staffing attendance crew
    tools|Tool type to usable concurrent unit count. Missing type gives zero units.|equipment capacity inventory
    external|Pairs of roster key and aircraft consuming this entire slot, including other programs or pre-gate aircraft.|existing bookings reservation
    last_start|Optional inclusive upper limit on the booking start. A slot beyond that limit is unavailable.|last start restriction
    """,
)
define(
    "model.Person",
    "SHIFT_ROSTER",
    SOURCE,
    LABOR,
    "Mechanic or inspector on shift",
    "One roster key for a shift. Each roster record represents one person.",
    "Use a restricted effective-dated employee crosswalk. Resolve team and pool as of that shift. Match BEMSID to authorized assessment and clock history.",
    "Verify identical person facts within the shift and one-to-one roster identity. Enforce matching team, seat role, shift and certification for every minute.",
    """
    pool|Eligible staffing pool or seat role. Activation limits apply separately in each shift and pool.|trade craft skill class
    valid_from|Availability start, inclusive epoch minutes. Resolve approved attendance and leave.|available start attendance
    valid_until|Upper boundary for the entire booked interval. No work can extend past it.|available end shift end
    budget|Maximum duty minutes for the shift including modeled transfers and external work. Do not copy the demo default.|net available labor minutes
    holdings|Individual certificate validity records, including suspension or revocation evidence.|employee licenses skills
    team|Assigned team. Must equal the job team. Legacy null-team cases are synthetic only.|work center crew group
    bemsid|Stable employee identifier for joining controlled personnel records. Treat as restricted text and preserve leading zeros.|employee id personnel number worker
    """,
)
define(
    "model.Holding",
    "CREW_CERTIFICATIONS",
    SOURCE,
    LABOR,
    "Certification interval",
    "One person's qualification for a named certification during one intact interval.",
    "Join through Person.holdings. Match the approved certification identity and alternatives in Job.requirements.",
    "A certificate expiring partway through a task fails. Two adjacent short intervals cannot be stitched across one job by this verifier.",
    """
    name|Authorized qualification identifier for an allowed task requirement.|certificate skill authorization code
    start|Physical minute when the entitlement begins.|effective valid from
    end|Last allowed finish boundary. The entire job must be covered.|expiration valid to
    active|True only for an effective, usable holding. Resolve revocations and suspensions before assembly.|revoked status suspended
    """,
)
define(
    "fleet_training.Seat",
    "CERT_COVERAGE",
    DERIVED,
    LABOR,
    "Training coverage at a booked time",
    "One position in a crew on a synthetic booked SOI. Each alternative is evaluated independently.",
    "Use the exact forecast revision, job instance and zero-based role position. Reconcile to the roster for that same shift, team and role.",
    "Only one additional certificate may be assumed. Check every other requirement, protection, budget, transfer and exchange duty. Never grant a credential through this projection.",
    """
    key|Unique operation key within the selected forecast.
    position|Zero-based seat in the crew. Distinct from the superintendent position.
    role|Roster pool required for this seat. Roles cannot be exchanged between teams.
    qualified|Count of currently authorized same-role workers, including incumbents, valid throughout the task.
    required|Seats of this same role needed on the task at its scheduled start.
    backup|At least one other currently qualified person could cover at that time in an isolated test.
    fixed|Protected job, required pair or lead, mentor or observer coverage. No substitution candidates.
    critical|Below the verified slack threshold. Null means unknown and confers no training opportunity.
    price|Modeled additional fleet units from this one SOI slipping eight hours, holding crew order fixed. Null when fleet pricing is incomplete.
    downstream|Set of directly dependent jobs with less than one shift between required release and start.
    candidates|One-credential paths by BEMSID, course and independent staffing check. Never use as dispatch authority.
    """,
)
define(
    "training_eligibility",
    "TRAINING_ELIGIBILITY",
    PROPOSED,
    LABOR,
    "Private course eligibility and work package",
    "One worker, authorized work package and course version in a validity interval.",
    "Identify approved job-to-package and course-to-credential crosswalks before joining roster, skills and training calendars.",
    "This is a proposed private contract. The synthetic screen only tests future coverage. Require course eligibility, release time and authorization before enrollment or dispatch.",
    """
    bemsid string|Approved personnel key joining the protected shift roster and learning records.|employee worker staff
    package string|Authoritative work package for the task at the applicable source revision.|assignment job family package
    course_version string|Training definition and revision accepted for this task and site.|course qualification revision
    certificate string|Exact credential that can be issued following approval. Course completion alone is insufficient.|certification authorization skill
    prerequisites_met boolean?|Approved readiness evidence as of the decision. Missing evidence blocks enrollment recommendations.|prerequisite course status
    available_from instant|Earliest authorized release from assigned duties to attend training.|available training window
    available_until instant|End of this release interval in physical time. Recheck roster and duties at booking.|availability expiry training calendar
    recorded_at instant|Authoritative time this version became available for decision support.|recorded update capture
    """,
    source="Private handoff · proposed eligibility view",
)
define(
    "organization_history",
    "TEAM_HISTORY",
    PROPOSED,
    LABOR,
    "Team and position history",
    "One team-to-position assignment over a validity interval within a site.",
    "Attach at the plan cutoff to Assignment. Store the assignment with the frozen plan so later reorganizations cannot change history.",
    "Require one resolved team path at the cutoff. Access checks must use current permissions independently of historical reporting attribution.",
    """
    site string|Site namespace matching the plan.|facility plant
    team string|Canonical group on the shift roster and work requirement.|work center crew
    superintendent string|Position key for the superintendent hierarchy. Preserve the position across occupant changes.|supervisory position org node
    mbu string|Business unit grouping used by management rollups.|business unit reporting segment
    valid_from instant|Inclusive start of this organizational relationship.|effective date
    valid_until instant?|Exclusive end if superseded. Check that ranges do not overlap.|expiration end date
    recorded_at instant|When this hierarchy version was available to the snapshot.|update timestamp
    """,
    source="Proposed replacement for fleet_results.organization",
)
define(
    "experience.Clock",
    "LABOR_TRANSACTIONS",
    SOURCE,
    LABOR,
    "Labor clock transaction revision",
    "One posted or void version of a labor interval, keyed by transaction and recorded minute.",
    "Join BEMSID to the mechanic census and SOI to the approved task grain. Choose the latest known revision per transaction.",
    "Reject changed identity, equal-version conflicts and open intervals. Include only posted completed intervals. A missing coverage census means unknown history.",
    """
    transaction|Durable transaction ID through corrections. One live transaction contributes one touch.|labor posting clock punch id
    bemsid|Employee identity, held stable through the transaction revisions.|employee person number
    soi|Exact task identity to which time was charged. Avoid pooling unlike operations under a reused label.|shop order labor operation
    start|Clock-in instant in physical minutes.|labor start punch in
    end|Clock-out instant after start, no later than recording.|labor end punch out
    recorded|First available minute of this version. Exclude revisions recorded after cutoff.|posting correction date time
    status|posted counts once, void removes the transaction from the count.|transaction status reversal
    """,
)
define(
    "mechanic_touches",
    "MECHANIC_SOI_TOUCHES",
    DERIVED,
    LABOR,
    "Mechanic × SOI touch history",
    "One covered mechanic and task combination at a cutoff. Summary lists positive counts.",
    "Aggregate Clock after deduplication. Keep the census of covered employees and SOIs to distinguish zero from unknown.",
    "A corrected transaction counts once. A void counts zero. Neither tenure nor touch count proves proficiency or grants a certification.",
    """
    bemsid string|Restricted mechanic key.
    soi string|Task identity within the covered history.
    touches integer|Count of distinct live posted labor transactions for this pair.
    minutes integer|Sum of posted elapsed minutes, independent of touch count.
    last_end minute|Most recent clock-out across the retained intervals.
    """,
    source="experience.py · History.summary",
)
define(
    "fleet_crew.Approval",
    "TASK_PROFICIENCY",
    SOURCE,
    LABOR,
    "Approved task experience",
    "One assessment version per BEMSID, task and seat role.",
    "Join to explicitly approved task or task-family membership. The default is the exact SOI. Use effective then recorded order.",
    "Unknown or expired evidence leaves proficiency unknown. Hard qualifications and dedicated lead or mentor coverage are evaluated separately.",
    """
    bemsid|Employee assessed for the specific task and role.|employee personnel
    task|Exact SOI or approved comparable task family.|task family operation competency
    role|Seat role that the assessment covers.|craft job role
    level|Nonnegative ordered assessment score. Higher reflects more approved experience within this task and role.|proficiency level assessment
    effective|Minute from which this assessment applies. Future versions are ignored.|effective from
    expires|The appointment must finish by this instant.|expiration valid to
    recorded|Minute this assessment version became visible.|posted recorded date
    approved|False withdraws the endorsement for that version. Do not fall back to an older approval.|approval revoked status
    """,
)
define(
    "fleet_crew.CrewPolicy",
    "CREW_POLICY",
    SETTING,
    LABOR,
    "Schedule-preserving assignment policy",
    "One versioned preference policy for the run.",
    "Apply to eligible seats after obtaining a verified economic plan. Keep protected names, times, downstream bookings and cost unchanged.",
    "Confirm threshold and task families with owners. Compare verified fleet results before and after reassignment. Record reasons when no safe change exists.",
    """
    training_minutes|Minimum verified delay margin for a development opportunity. Fleet replay uses 150 minutes. Smaller known margins prefer more experience.
    roles|Set of seat roles eligible for preference. Dedicated lead and mentor seats are excluded.
    enabled|Preference switch. Disabling preferences leaves all hard rules in force.
    """,
)
define(
    "experience.TouchPolicy",
    "DEMO_TOUCH_POLICY",
    SETTING,
    LABOR,
    "Legacy exposure demonstration",
    "One policy for the separate small touch-history demonstration.",
    "Consumed by experience.History in the local demonstration. The economic fleet uses CrewPolicy and task approvals.",
    "Do not silently promote this older demonstration to the qualification or proficiency policy.",
    """
    critical_minutes|Earlier configurable free-slack threshold. Its example value of 90 minutes does not set the fleet policy.
    pools|Named demonstration pools that can use the exposure preference.
    """,
)
define(
    "fleet_slack.Margin",
    "VERIFIED_SOI_SLACK",
    DERIVED,
    LABOR,
    "Verified opportunity to delay",
    "One tested booking at the proposed schedule.",
    "Join to Booking and its fixed neighbors, shared resources and aircraft finish.",
    "Only a verified feasible delay counts as training slack. Missing proof never creates an opportunity.",
    """
    minutes|Proven feasible delay in minutes under the modeled finish and fixed other work. Null means unknown.
    witness|Alternative booking that demonstrates the delay when available. It never moves the frozen assignment.
    """,
)
define(
    "etrac.Operation",
    "ETRAC_SOI_LINKS",
    SOURCE,
    MAT,
    "Part impact locator",
    "One operation lookup entry for a line and SOI pair.",
    "Match exactly to ETRAC line_number and soi. The existing index expects its key to equal soi and the locator to be unique.",
    "Duplicate SOIs across lines require a tested adapter to namespace IDs on both sides and preserve original display values. Reject unresolved duplicates.",
    """
    line_number|Line identifier as source text. Preserve significant zero padding.|aircraft unit line number
    soi|Shop order identifier for the affected job task at this line.|operation task shop order
    """,
)
define(
    "etrac_impact",
    "ETRAC_PART_IMPACTS",
    SOURCE,
    MAT,
    "ETRAC part impact history",
    "One revision of one part impact on one line and SOI. A job may have several impacts.",
    "Resolve the operation using both line_number and soi. Join by etrac_id through revisions, keeping impact identity separate from part identity.",
    "Use only effective and recorded facts known by cutoff. A future estimate can drive the forecast. Only actual arrival or explicit removal clears the physical gate.",
    """
    etrac_id string|Stable unique impact identity. If a native case has several impacted jobs, obtain a durable per-impact key.|shortage exception ticket id
    part_number string|Impacted part identifier, separate from its summary label.|material part item number
    part_name string?|Human-readable description. The forward reader falls back to the part number.|item description nomenclature
    line_number string|Impacted aircraft line, including leading zeros.|aircraft production line
    soi string|Impacted job task. Require an unambiguous match with its line.|shop order operation task
    status enum?|open, reopened, removed or received. Optional in the forward reader. A received label requires an actual date.|shortage status cancellation
    recorded_at instant|When this revision became available to the planner.|posted update timestamp
    effective_at instant|When the impact change takes effect. The estimate itself can be later.|effectivity change timestamp
    need_at instant?|Requirement or need-by date for triage. Does not prove availability.|material required date
    ecd date or instant?|Current estimated part arrival. Preserve source precision, original value and revisions.|estimated completion delivery promise due
    actual_arrival date or instant?|Only populated when the part is in hand. Reject an actual later than its recording or cutoff. No separate receipt transaction.|actual arrival in hand date
    """,
    source="forward_supply.py · arrivals / etrac.py · materialize",
)

define(
    "forward_supply.ArrivalPolicy",
    "PART_ECD_POLICY",
    SETTING,
    MAT,
    "ECD interpretation",
    "One versioned site forecast policy.",
    "Use with forward_supply.estimate and the physical cutoff zone. Keep the three-week planning cap and the original source date.",
    "Test past, missing, date-only, offset-bearing and daylight-saving cases. A capped date never supplies in-hand evidence.",
    """
    date_minute|Local minute of day used for a date-only ECD. Midnight is the demonstration assumption.
    overdue_minutes|Delay from cutoff for an overdue estimate. Zero provisionally uses cutoff, None withholds the projection. Neither authorizes dispatch.
    """,
)
define(
    "forward_supply.Arrival",
    "PART_ARRIVAL_DATES",
    DERIVED,
    MAT,
    "Part date used in planning",
    "One latest known ETRAC impact per cutoff.",
    "Join impact to etrac_id, then line and soi to the operation. All active impacts must be respected.",
    "A missing estimate blocks projection for the unresolved gate. Recompute the cap at each cutoff. Keep used separate from actual_arrival.",
    """
    impact|Stable impact token used in material checks.
    part|Impacted part number.
    line|Line identifier copied from the source locator.
    soi|Exact normalized impacted operation.
    ecd|Original supplier estimate retained for display, even if capped.
    actual_arrival|Known in-hand date. Null while still outstanding.
    source_state|Normalized open, reopened, received or removed status.
    recorded_at|Timestamp when the selected version became known.
    effective_at|Timestamp when the selected impact change took effect.
    used|Earliest forecast minute for this restriction. At most cutoff plus 21 site calendar days, with the same wall-clock time.
    capped|True when the estimate used for scheduling was shortened to the three-week limit.
    overdue|True when the source estimate was already past under the approved date-precision rule.
    """,
)
define(
    "forward_supply.Release",
    "HOLD_RELEASE_DATES",
    SOURCE,
    MAT,
    "Expected release of a named hold",
    "One version of an estimate per aircraft and active stop token.",
    "Match hold exactly to Result.active_constraints. Use the newest version known by the cutoff.",
    "Only a true removal event clears the physical stop. An unrelated estimate cannot clear another hold. The ECD cap is specific to parts.",
    """
    aircraft|Canonical owner of the hold.|airframe unit airplane
    hold|Exact name or durable token of the active aircraft stop.|quality hold review suspension
    recorded|Physical minute the estimate was recorded.|recorded revision date
    estimated|Expected release minute. Null leaves the stop undated.|approval expected release forecast
    """,
)
define(
    "forward_projection.Projection",
    "FORECAST_INPUTS",
    DERIVED,
    MAT,
    "Physical and expected inputs",
    "One paired view of the same fleet snapshot.",
    "Project only dated restrictions. Propagate unresolved dependencies and required pairs through the verified schedule.",
    "Independently recheck every conditional job and all firm bookings. Reconcile changes in eligibility back to the original physical case.",
    """
    physical|Original Case with only confirmed clearances for actual work.
    expected|Forecast Case with modeled earliest starts for dated gates and projected availability.
    parts|Selected Arrival rows explaining every original and modeled date.
    holds|Selected aircraft hold estimates. They never grant clearance.
    policy|Version of the date rules used to interpret these estimates.
    """,
)
define(
    "forward_projection.Checked",
    "VERIFIED_FORECASTS",
    OUTPUT,
    MAT,
    "Verified conditional forecast",
    "One reconciled result at a cutoff.",
    "Link by cutoff and immutable input fingerprint to the published plan. Use firm for freezing the next shift.",
    "Require independent forward_verify.audit_projection. A forecast finishing all aircraft may still lack a complete economic price.",
    """
    projection|Source physical and conditional cases.
    forecast|Through-completion plan, including work gated on estimates.
    firm|Physical subset excluding uncertain work. Use only its accepted next-shift assignments for dispatch.
    conditional|Keys blocked in the firm subset that were schedulable in the forecast, including affected successors.
    """,
)
define(
    "inspection_events.Link",
    "CI_BASELINE_LINKS",
    SOURCE,
    CI,
    "Customer inspection identity",
    "One exact baseline locator.",
    "Resolve all three fields to a single normalized baseline operation. Keep the customer inspection registry private.",
    "A matching display SOI on another line cannot receive the tag.",
    """
    aircraft|Aircraft owning the baseline.|aircraft serial
    line_number|Exact aircraft line as text.|line number unit
    soi|Baseline shop order identifier, which can repeat on another line.|parent operation inspection task
    """,
)
define(
    "inspection_events.Inspection",
    "CI_REQUIREMENTS",
    SOURCE,
    CI,
    "Baseline inspection requirement",
    "One designated baseline instance and its approved demand templates.",
    "Join link to Link and key to Job. Load the effective set of designated baselines from an owner-approved private reference.",
    "Exercise nine synthetic designations with about thirty expected tags each. Do not issue a placeholder as a real rework SOI.",
    """
    link|Exact aircraft, line and baseline SOI identity.|baseline locator
    key|Unique planning key for the baseline instance.|inspection operation key
    expected|Nonnegative anticipated tag count. Thirty in the example. A reserve, never a maximum.|expected findings historical frequency
    opening|Job template for the initial inspection appointment, including duration and qualifications.|inspection opening labor
    estimate|Rework Job template per unissued anticipated finding. Forecast only.|estimated rework hours
    validation|Job template for revalidation before final baseline closure.|recheck customer witness
    """,
)
define(
    "inspection_events.Fact",
    "CI_EVENTS",
    SOURCE,
    CI,
    "Inspection event ledger",
    "One recorded revision of one inspection event.",
    "Join link to the baseline, tag to its unique normalized rework job when applicable, and event_id through corrections.",
    "Require an explicit inspection_complete or writeup_complete event. No inferred closure from quiet time, an estimate or a particular tag count.",
    """
    event_id|Persistent event identity for revisions or retraction.|inspection history transaction
    link|Aircraft, line and baseline SOI to which the event belongs.|parent inspection reference
    kind|started, issued, revised, resolved, cancelled, reopened, inspection_complete, writeup_complete, writeup_reopened, validation_passed, validation_failed, baseline_completed or retracted.|event action disposition status
    at|When the event physically took effect, epoch minutes.|inspection effective timestamp
    recorded|When this revision became known. Enforce both clocks at replay.|entry update posted timestamp
    sequence|Deterministic tie ordering of visible events.|event order sequence
    tag|Unique actual CI rework job key for tag events only.|finding discrepancy repair ticket
    work|Complete Job on issue or revision, including resource and predecessor requirements.|corrective task detail
    """,
)
define(
    "inspection_events.Tag",
    "CI_REWORK_TAGS",
    DERIVED,
    CI,
    "Actual CI rework",
    "One distinct finding after replay at cutoff.",
    "Link tag key to the baseline balance and the actual rework job.",
    "A resolved or cancelled finding still consumes one expected finding. A reopened finding blocks validation again.",
    """
    key|Normalized rework identity.
    work|Latest complete job facts for the actual finding.
    issued|First issue minute for this finding.
    state|open, resolved or cancelled at cutoff.
    ended|Effective end of a resolution or cancellation. Cleared by reopening.
    recorded|Recording minute for that ending decision, when present.
    """,
)
define(
    "inspection_events.Balance",
    "CI_BASELINE_STATUS",
    DERIVED,
    CI,
    "Baseline inspection state",
    "One reconstructed baseline at cutoff.",
    "Combine the inspection specification with visible event versions and the current set of tags.",
    "Before write-up closes, remaining is max(0, expected minus distinct findings) on the initial pass. A failed validation does not create another full reserve.",
    """
    spec|Approved baseline and demand templates.
    started|Actual opening minute. A plan to start is insufficient evidence.
    writeup|Explicit accepted completion of the write-up. Reopening or failed validation may clear this.
    validated|Most recent still-valid pass minute, after write-up and all findings are addressed.
    closed|Physical baseline completion after successful validation.
    closed_recorded|When the baseline completion became known for accounting.
    failed|Count of failed validations.
    tags|All distinct actual findings and their reconstructed state, including ended ones.
    """,
)
define(
    "inspections.Activity",
    "CI_ACTIVITIES",
    DERIVED,
    CI,
    "Compiled inspection duty",
    "One generated activity key attached to a baseline.",
    "Resolve to the parent SOI so appointment IDs cannot be mistaken for new jobs.",
    "Only eligible real duties can appear as appointments. The estimated portion stays in the outlook.",
    """
    baseline|Unique baseline operation key.
    phase|Inspection duty phase distinguishing opening, forecast allowance and validation.
    """,
)
define(
    "inspections.InspectionGraph",
    "CI_NETWORKS",
    DERIVED,
    CI,
    "Compiled inspection network",
    "One resource-constrained inspection graph per cutoff.",
    "Join revision to Plan and Frozen. Retain original job facts for independent verification.",
    "Never dispatch estimated SOIs. Do not close the baseline until the verified validation and completion sequence permits it.",
    """
    revision|Digest binding the cutoff, specifications and visible facts.
    balances|Reconstructed inspection state by baseline.
    activities|Generated duty keys mapped back to baseline and phase.
    estimates|Keys representing forecast-only unissued findings.
    deferred|Operations withheld from real dispatch pending inspection evidence.
    originals|Unexpanded baseline job facts used to audit the translated graph.
    """,
)
define(
    "model.PenaltyClock",
    "PENALTY_CLOCKS",
    SETTING,
    COST,
    "Penalty start clock",
    "One clock definition per applicable aircraft term.",
    "Join through Rule.clock to the aircraft goal history. Store policy version and approval outside the public app.",
    "The code can fall back to the current date if no original was supplied. A migration must prove the initial history or use unconfirmed. Reject ambiguous or missing local minutes.",
    """
    basis|original_744, current_744, fixed or unconfirmed. The default keeps the original scheduled date.|contract baseline original commitment
    day_offset|Signed site calendar days from the chosen date. The example default is one day.|grace period days
    minute_of_day|Local minute after midnight on that calendar day. Convert to a physical instant once.|penalty start time
    anchor|Explicit site date for a fixed clock. A missing required anchor withholds a price.|fixed contractual date
    """,
)
define(
    "model.Rule",
    "PENALTY_TERMS",
    SETTING,
    COST,
    "Aircraft penalty terms",
    "One active rule per aircraft with ordered marginal price tiers.",
    "Use Case.rules keyed by aircraft. Require a controlled version for each curve, unit, clock and stop milestone.",
    "Check threshold ordering and rate units. Independently integrate elapsed minutes in each tier. Compare plans only with identical economic scope and pricing coverage.",
    """
    curve|Pairs of lateness offset in minutes and synthetic marginal units per elapsed minute. The first offset is zero. Rates may change between tiers.|penalty damages escalation rate schedule
    milestone|release uses the last required finish. handoff adds the configured lag. Confirm the actual contractual stop condition.|delivery handover completion
    lag|Additional elapsed minutes to the handoff milestone.|acceptance handover delay
    clock|Versioned rule selecting the date and site time at which lateness begins.|economic baseline
    """,
)
define(
    "model.Plan",
    "FLEET_PLANS",
    OUTPUT,
    COST,
    "Verified plan or forecast",
    "One candidate at one cutoff. Treat as accepted only after verification and publication.",
    "Match every eligible job to either work or blocked. Join finish and penalties by aircraft, preserving nulls.",
    "The total is unknown if any cost is unknown. Always report the priced set, blocked reasons and finish coverage alongside any known subtotal.",
    """
    work|List of Booking records with proposed start and crew.
    blocked|Unassigned job key to explicit blocking reason.
    finish|Aircraft to forecast milestone minute. Null if required work has no known completion.
    penalties|Aircraft to modeled cost. Null for unknown finish, missing terms or an unresolvable clock.
    crew_choices|Assignment rationale, including preference exceptions and evidence where available.
    inspection_revision|Inspection graph version binding this result to the snapshot.
    """,
)

define(
    "shift_cycle.Completion",
    "SOI_COMPLETIONS",
    SOURCE,
    OPS,
    "Actual completion evidence",
    "One accepted completion per closed operation in the snapshot.",
    "Match both job and aircraft against the original assignment. Map source timestamps to physical minutes under a signed-off precision policy.",
    "Require finished ≤ observed ≤ closing cutoff. An unmapped aircraft can supply an external timing anchor only. A missing row cannot earn completion.",
    """
    job|Normalized operation key, stable through assignment and completion.|shop order task completion
    aircraft|Owning aircraft. Null for an external time anchor without a proven mapping.|unit serial
    finished|Physical completion instant, independent of data entry time.|actual finish close date
    observed|When the completion was available to the snapshot.|posted update timestamp
    """,
)
define(
    "shift_cycle.Cut",
    "SHIFT_SNAPSHOTS",
    DERIVED,
    OPS,
    "Open and completed census",
    "One versioned source snapshot at a physical cutoff.",
    "Hash at, open_work and done together. Join adjacent cuts to close a frozen shift.",
    "A key cannot be simultaneously open and done. Detect duplicates and late reports explicitly.",
    """
    at|Physical cutoff minute. Use the actual site instant for eligibility.
    open_work|Pairs of normalized job key and owning aircraft still open at cutoff.
    done|Explicit observed Completion records, including mapped external facts where needed.
    """,
)
define(
    "shift_cycle.Assignment",
    "SHIFT_ASSIGNMENTS",
    OUTPUT,
    OPS,
    "Frozen dispatch line",
    "One firm operation per assigned job in the accepted shift.",
    "Join through the frozen plan ID and job. Keep crew, organization, time and original display identifiers as accepted.",
    "Do not rewrite history from a new roster. Effort equals elapsed duration multiplied by crew size. Preserve the exact protected flag.",
    """
    job|Internal job key for assignment and closure matching.
    aircraft|Aircraft receiving the work.
    team|Team accountable at opening.
    crew|Roster keys assigned in role order.
    start|Physical planned start minute.
    end|Physical planned finish minute, inside the frozen interval.
    protected|True when the exact booking is locked.
    line_number|Source line locator as text when supplied.
    bemsids|Authorized employee keys aligned with crew order. Restrict and mask by audience.
    superintendent|Superintendent position accountable at the snapshot.
    mbu|Management business unit for the frozen reporting hierarchy.
    source_soi|Original task label if distinct from the internal key. Defaults to job on display.
    """,
)
define(
    "shift_cycle.Appointment",
    "CI_APPOINTMENTS",
    OUTPUT,
    OPS,
    "Real inspection appointment",
    "One unscored inspection duty on a real baseline.",
    "Attach the assignment to the existing SOI and phase. Include appointments in board row counts.",
    "Keep separate from scored baseline completion and from unissued forecast estimates.",
    """
    phase|Opening or validation phase for this duty.
    soi|Baseline identifier shown to the inspection team.
    assignment|Firm crew, time and organization for the duty.
    """,
)
define(
    "shift_cycle.Frozen",
    "FROZEN_SHIFT_PLANS",
    OUTPUT,
    OPS,
    "Immutable next-shift baseline",
    "One accepted shift plan, identified by the fingerprint of its canonical payload.",
    "Store the plan separately from the forecast. Join subsequent observations by plan ID and job. Use the next physical cut to evaluate this plan.",
    "Reject replacement at a frozen cutoff, duplicate assignments and assignments outside the interval. Do not infer credit from a disappearing job.",
    """
    source|Opening Cut and its census.
    until|Required closing cutoff. Comparison uses the interval after opening through and including closing.
    assignments|Ordered accepted assignments scored for performance.
    materials|Fingerprint of the material facts used when freezing this shift.
    labor|Optional reference to the labor evidence version.
    inspection_revision|Inspection graph version at publication.
    appointments|Real customer inspection duties held outside the scored assignment list.
    """,
)
define(
    "performance_ledger",
    "TEAM_PERFORMANCE",
    DERIVED,
    OPS,
    "Performance score components",
    "One frozen team at one closed shift, rolled up by pooling minutes.",
    "Join the opening assignments to closing Completion records. Use the frozen team, superintendent position and MBU for rollups.",
    "Unresolved evidence withholds the score. The example has zero E, X and S without approved adjustments. Never average displayed team scores.",
    """
    team string|Responsible team at the opening cutoff.
    superintendent string|Superintendent position at opening.
    mbu string|Opening business unit.
    at instant|Opening site instant for deriving the shift and credited day.
    B integer|Frozen planned obligation in standard person-minutes.
    E integer?|Verified relief from the original obligation in person-minutes.
    P integer?|Earned planned minutes supported by matched completion evidence.
    X integer?|Eligible extra minutes under an approved policy.
    S integer?|Minutes of approved deliberate sequence exceptions.
    planned integer|Count of scored opening assignments.
    earned integer|Number with confirmed completion in the shift.
    unresolved integer|Number lacking both a matching completion and reliable still-open evidence.
    score decimal?|Synthetic score from 0 to 100. Missing inputs or zero net obligation yield no score.
    """,
    source="shift_cycle.py · compare / grade",
)
define(
    "shift_identity",
    "SHIFT_CALENDAR",
    DERIVED,
    OPS,
    "Reporting calendar",
    "One credit label per offset-aware physical instant and site.",
    "Derive shift_calendar.credit for presentation and period filters. Use shift_calendar.window to map the label back to physical boundaries.",
    "Sunday 22:00 credits Monday third shift. A Monday goal is still pre-gate on Sunday. Test seven- and nine-hour overnight intervals.",
    """
    shift_number integer|1 at 06:00, 2 at 14:00, 3 at 22:00 local in this calendar. Times before 06:00 remain third shift.
    credit_date date|Reporting day. Add one local day from 22:00 through midnight. This date never advances the 744 gate.
    """,
    source="shift_calendar.py · credit",
)
define(
    "frozen_shifts",
    "SHIFT_PLAN_ARCHIVE",
    LOCAL,
    OPS,
    "Local baseline archive",
    "One SQLite row per accepted opening cutoff. Created on Archive.record.",
    "plan_id connects review_sources and accepted plans. payload contains the Frozen data, including the source snapshot.",
    "Restore and recompute fingerprints. An accepted cutoff must not be overwritten by a rerun. This demo archive is local.",
    """
    cutoff|Primary opening instant in epoch minutes.
    plan_id|Unique fingerprint of the accepted canonical shift payload.
    payload|Serialized Frozen JSON including source, assignments and version references.
    """,
    source="shift_cycle.py · Archive.record",
)
define(
    "events",
    "FEEDBACK_EVENTS",
    LOCAL,
    FEED,
    "Feedback and review history",
    "One append-only ticket event. This local table is distinct from aircraft scope events.",
    "ticket groups the thread. revision links review_sources. Join proposals and review_facts by ticket. Relationships are enforced in code.",
    "Check transitions against worklog.TRANSITIONS. Accepted feedback must go through the authoritative engineering change process before rescheduling.",
    """
    id|Local event primary key and optimistic version for a review.
    revision|Workspace revision of the ticket event.
    ticket|Thread identifier assigned at the opening report.
    job|Internal task key referenced by the report.
    kind|Precedence, Duration, Material, Inspection or Access. Determines the support route.
    related|Other operation involved in a precedence issue, otherwise empty.
    actor|Synthetic author or reviewer. Replace browser-supplied identity with a verified principal in private deployments.
    state|Reported, In review, Needs detail, Accepted, Declined or Closed.
    note|Free-text evidence or decision rationale. Treat as untrusted restricted content.
    created|Timestamp the local event was written or the fixed replay timestamp.
    """,
    source="worklog.py · Log",
)
define(
    "proposals",
    "CHANGE_PROPOSALS",
    LOCAL,
    FEED,
    "Proposed routing or duration change",
    "At most one structured proposal per feedback ticket.",
    "Join ticket to events.ticket and review_facts.ticket.",
    "Validate against the captured predecessor and descendant set. A proposal cannot edit a frozen schedule.",
    """
    ticket|Primary key of the linked review thread.
    relation|Review, Add predecessor or Remove predecessor for an engineering request.
    observed|Observed duration in minutes. Optional for duration reports, range 1 through 10080.
    """,
    source="worklog.py · Log",
)
define(
    "review_sources",
    "REVIEW_PLAN_LINKS",
    LOCAL,
    FEED,
    "Review-to-plan reference",
    "One recorded mapping per workspace revision.",
    "Join events.revision to revision, then plan_id to frozen_shifts.plan_id.",
    "Use the original plan when investigating old tickets. Logical links require explicit integrity tests.",
    """
    revision|Primary workspace data revision.
    plan_id|Accepted shift identifier at the time of capture.
    """,
    source="worklog.py · Log",
)
define(
    "review_facts",
    "REVIEW_EVIDENCE",
    LOCAL,
    FEED,
    "Evidence at time of report",
    "One preserved job context per reported ticket.",
    "Join events.ticket to ticket. Interpret JSON using the review_context contract.",
    "Retain evidence after the job leaves the open census. Apply access control, redaction and an approved retention period.",
    """
    ticket|Primary feedback thread key.
    evidence|Canonical JSON of the job context captured at opening.
    """,
    source="worklog.py · Log",
)
define(
    "review_context",
    "REVIEW_JOB_CONTEXT",
    DERIVED,
    FEED,
    "Fields inside review_facts.evidence",
    "One embedded JSON object per feedback ticket.",
    "Use the ticket revision, plan ID and original job key to interpret these historical values.",
    "Treat local priority and rate as evidence of the historical display. Do not reuse them as finance-approved penalty terms.",
    """
    soi string|Displayed task identifier.
    title string|Task description at report time.
    aircraft string|Aircraft owning the reported operation.
    line_number string|Line locator for the reported work.
    team string|Team accountable on that snapshot.
    superintendent string|Position attached to the team in that revision.
    mbu string|Business unit associated with the frozen assignment.
    rate number?|Displayed synthetic economic rate at report time.
    rank integer?|Displayed priority order, if known.
    minutes integer|Standard job duration used to compare the observed duration.
    parents list|Direct dependencies when the report opened.
    downstream list|Affected downstream operations when the report opened.
    related_work object?|Related SOI, aircraft, line, team, position and MBU when a precedence report was created. Earlier threads can lack this capture.
    """,
    source="worklog.py · Log._capture",
)
define(
    "blocker_events",
    "BLOCKER_EVENT_LOG",
    LOCAL,
    FEED,
    "Blocking conditions and relief decisions",
    "One append-only event in a local synthetic fleet review. A hosted tab only replays its own temporary events.",
    "Key by timeline, study and serial. Interpret payload as blocker_event. Join a response to the serial of its original report in the same timeline and study.",
    "Require gap-free order, independent technical confirmations and a final decision after close. Never change actual completions, priorities or assignments.",
    """
    timeline|Separate ECD and arrivals-only studies. Do not join claims between them.
    study|Policy version, frozen scheduler, method and synthetic source binding for the journal.
    serial|One-based event sequence within the experiment.
    recorded_utc|Physical journal insertion time in UTC. The cutoff under review is in the payload.
    payload|Canonical JSON for a reported cause, follow-up observation, acknowledgment, technical review, decision or reversal.
    """,
    source="fleet_claims.py · serve",
)
define(
    "blocker_event",
    "BLOCKER_REVIEWS",
    DERIVED,
    FEED,
    "Blocker review event fields",
    "One event per simulated author and decision at a chosen review horizon.",
    "Bind report plan and job to an opening assignment. Action responses identify one report by serial. Validate the adjacent closing snapshot independently.",
    "Record a real authenticated principal and independent entitlement in private adapters. Never accept a client-provided owner, score, field correction or number of excused minutes.",
    """
    at string|Evidence horizon of this event. The service stamps it. Earlier views cannot see future actions.
    action string|Report, observe, acknowledge, confirm, decline, approve, deny or reverse. An observation adds evidence to a report. An acknowledgment does not certify causality.
    by string|Synthetic desk or role. In private use resolve the actor from authenticated identity.
    note string|One short synthetic observation or review rationale. Keep private references inside authorized systems.
    opening string?|Opening scene on the initial report, linked to the accepted shift.
    plan string?|Original frozen dispatch identifier on the report.
    job string?|Impacted job instance. Its team and standard effort are derived from the opening roster.
    cause string?|Missing precedence goes to both engineering groups. Missing parts and search time go to Fulfillment. These cases and other feedback cannot excuse work.
    reference string?|Exact predecessor job key or evidence ID. Feedback can have a blank reference. Keep an unresolved task for engineering review.
    person string?|Synthetic BEMSID of an assigned mechanic on a report or observation. It must match the original assignment. Authenticate separately.
    observed_minute integer?|Physical minute of the opening shift when disruption was seen, 0 through 479 here. Keep actual recorded time separately.
    release string?|Unknown, partial or withheld for a predecessor. Partial release stays in this log only. Scheduling keeps the full SOI finish requirement.
    id integer?|Report serial for each later observation or response in the same study. Count the report once.
    """,
    source="fleet_claims.py · Review",
)
define(
    "handoffs",
    "CREW_HANDOFFS",
    LOCAL,
    OPS,
    "Crew acknowledgment history",
    "One local assignment acknowledgment or completion report.",
    "Use revision and job for the assignment, id for handoff_time. Actor must belong to the assigned crew.",
    "Only valid state changes with the expected version. A reported completion is provisional until the authoritative source confirms it.",
    """
    id|Local append-only key and optimistic version.
    revision|Workspace revision of the accepted assignment.
    job|Task on the current shift board.
    actor|Reporting crew member. Validate against authenticated identity in a real service.
    state|Acknowledged or Completion reported. A repeated acknowledgment can retract a report.
    created|Timestamp when the event entered this local journal.
    """,
    source="worklog.py · Log",
)
define(
    "handoff_time",
    "HANDOFF_TIMES",
    LOCAL,
    OPS,
    "Intrashift reporting clock",
    "One elapsed-time entry per handoff event.",
    "Join event to handoffs.id, then apply the plan cutoff and physical span.",
    "Reject replay time travel and reports outside the accepted shift.",
    """
    event|Primary key of the associated acknowledgment or report.
    elapsed|Whole minutes from the start of the shift, starting at zero and excluding the end.
    """,
    source="worklog.py · Log",
)

define(
    "fixture_job",
    "DEMO_JOBS",
    FIXTURE,
    WORK,
    "Compact replay job tuple",
    "One ordered seven-element row inside an aircraft payload. The order is significant only in this fixture.",
    "workload.normalize expands the tuple into normalized Job records. Replace the expansion with governed operation and requirement data.",
    "Never derive real precedence from extraction order. Source duration, teams, qualifications, tooling and seats separately.",
    """
    k string|Unique internal job key.
    rework boolean|Marks the generated corrective jobs.
    qa boolean|Selects a 45-minute QA example with alternative certificates. Otherwise the example uses 90 minutes.
    linked boolean|When true, creates an FS edge to the previous generated row.
    tool boolean|Requires the synthetic shared kit.
    part boolean|Requires the synthetic stock token.
    extra boolean|Adds a second work seat on non-QA examples.
    """,
    source="workload.py · normalize",
)
define(
    "fixture_history",
    "DEMO_SCOPE_EVENTS",
    FIXTURE,
    SCOPE,
    "Packed scope event tuple",
    "One four-element event within an aircraft payload.",
    "The enclosing manifest supplies the aircraft key. refresh.Store converts integer timestamps to UTC for fgi_scope.evaluate.",
    "This fixture carries no independent recorded_at field. A private adapter must enforce as-known revision semantics before replay.",
    """
    at minute|Synthetic event time in epoch minutes.
    sequence integer|Globally unique tie ordering at that time.
    kind string|Scope event name.
    value string|Event payload such as an operation key, hold token or scheduled date.
    """,
    source="fleet_source.py · capture / refresh.py · Store",
)
define(
    "fixture_manifest",
    "DEMO_SNAPSHOTS",
    FIXTURE,
    RUN,
    "Synthetic snapshot directory",
    "One set of content-addressed files across consecutive replay scenes.",
    "Read receipts.json for integrity, scene for a cutoff and manifest, then a payload per aircraft. The word receipts here denotes file verification only.",
    "Do not import synthetic truth files as an enterprise source. Prove scope with a separate governed reconciliation extract.",
    """
    suite string|Synthetic fixture family.
    size integer|Reference job-volume parameter.
    assumptions digest|Content fingerprint of assumptions.json.
    inputs map|Scene to digests of the input manifest and synthetic expected truth.
    cut minute|First item of the scene tuple, indicating the physical cutoff.
    manifest map|Second item of the scene tuple, aircraft key to payload digest.
    jobs list|First aircraft payload item containing compact job rows.
    events list|Second aircraft payload item containing packed scope events.
    opened map|Only in truth files. Expected open-set fingerprint by aircraft.
    completed digest|Only in truth files. Expected completion-set fingerprint.
    first map|Only in truth files. First scheduled dates used by the independent check.
    """,
    source="fleet_source.py · capture",
)
define(
    "assumptions.json",
    "DEMO_ASSUMPTIONS",
    FIXTURE,
    RUN,
    "Physical replay supplements",
    "One synthetic set of fixture parameters per suite.",
    "Translate to explicit governed facts. Never import random seeds or staffing shortcuts as business truth.",
    "Document and sign off every term, restriction, roster, tool and inspection method independently.",
    """
    terms map|Per-aircraft price curve, clock fields and lag used to generate Rule values.
    material list|Original synthetic part-impact events for the physical control.
    approvals list|Positional fleet_crew.Approval rows supplying synthetic task assessment evidence.
    scarce pair|Synthetic staffing restriction parameters.
    tool_count integer|Shared demonstration kit supply.
    family_offset integer|Synthetic offset used to generate task families.
    specialist_tasks map|Per-aircraft specialist-task selection used by the fixture.
    pattern integer|Generator seed selecting a workload variant.
    inspection_events list|Fixture inspection event sequence.
    structure object?|Optional generated observations, required joint work and station restrictions.
    """,
    source="fleet_source.py · supplements",
)
define(
    "forward.json",
    "DEMO_FORECAST_INPUTS",
    FIXTURE,
    RUN,
    "Forward replay supplements",
    "One versioned extension to the physical control fixture.",
    "forward_source.read verifies the digest and combines this file with the original physical case.",
    "Skipping the synthetic marker is unsafe. Build a separate authorized provider for real calendars and material history.",
    """
    synthetic boolean|Required guard for this fixture reader.
    material list|As-known source history for future part dates and real arrival facts in the example.
    holds list|Named hold release estimates.
    policy object|Date-only and overdue assumptions.
    future_roster string|Required synthetic rotation version. Never extrapolate actual staffing by copying this example.
    """,
    source="forward_source.py · supplement",
)
define(
    "fleet_source.Eastern",
    "DEMO_SHIFT_CALENDAR",
    FIXTURE,
    RUN,
    "Demonstration calendar generator",
    "One synthetic reference calendar for the replay week.",
    "Generate roster key and physical cutoff from a scenario index. Use approved actual calendar records for a private adapter.",
    "A constant 480-minute step is specific to these fixtures. Use site-local interval boundaries across daylight-saving changes.",
    """
    value|Regular duration used for the replay index, in physical minutes.
    first|First physical replay cutoff.
    rotations|Number of distinct rotating demonstration crews.
    mechanics|Synthetic mechanic roster count per rotation.
    inspectors|Synthetic inspection roster count per rotation.
    """,
)
define(
    "refresh.Entry",
    "AIRCRAFT_CACHE",
    DERIVED,
    RUN,
    "Verified aircraft cache",
    "One cached aircraft payload and derived scope state.",
    "Bind the entry seal to its raw digest, derived row, completion anchors, local day and time horizon.",
    "Invalidate on altered bytes, broken seals, backward cuts, day rollover or newly visible events. Scope reuse does not permit reusing a stale whole-fleet solve.",
    """
    raw|Original serialized synthetic aircraft payload.
    row|Derived Result at the cache horizon.
    anchors|Completion start and end pairs. The demo infers starts from duration. Source actual starts in a real system.
    day|Site-local ordinal day of the calculation.
    through|Last processed physical cutoff minute.
    """,
)
define(
    "fleet_intake.Input",
    "VERIFIED_INPUTS",
    DERIVED,
    RUN,
    "Accepted physical input",
    "One verified synthetic acquisition.",
    "Inputs flow from the replay store through intake checks and normalization.",
    "Replace the fixture truth source with an independent reconciliation. Never weaken this reader to claim real-data readiness.",
    """
    case|Assembled physical Case.
    evidence|Task-specific approvals and family mapping.
    report|Pull metrics, source identity, scope and normalization evidence.
    """,
)
define(
    "forward_source.Cut",
    "FORECAST_SNAPSHOTS",
    DERIVED,
    RUN,
    "Forward input package",
    "One accepted forward scenario input.",
    "Links the physical and expected cases, task evidence and material policy to the same normalized revision.",
    "Ensure a changed ECD, hold, staffing record or policy changes the derived input identity.",
    """
    view|Physical and expected projection.
    evidence|Approved experience data for this cut.
    report|Pull evidence including material decisions, release assumptions and fingerprints.
    settings|Physical synthetic supplements used to construct the workload.
    """,
)
define(
    "fleet_cycle.Previous",
    "PRIOR_SHIFT_INPUTS",
    DERIVED,
    OPS,
    "Prior shift comparison inputs",
    "One retained set of prior run references.",
    "Compare the frozen plan to the adjacent actual snapshot. Compare projected assignments separately for churn.",
    "A changed forecast or reassignment alone is never performance credit.",
    """
    frozen|Previously accepted plan used for closing the shift.
    projected|Prior through-completion work projected into the following dispatch window.
    inspections|Prior inspection commitment details used for the comparison.
    """,
)
define(
    "fleet_cycle.Budget",
    "RUN_TIME_LIMITS",
    SETTING,
    RUN,
    "Normal-cycle budget",
    "One wall-clock policy for the complete workflow.",
    "Start at the earlier of first pull and cutoff. Derive the search deadline from this same origin.",
    "Limit is 900 seconds including ordinary fallback. The 120- and 45-second reserves are part of the budget.",
    """
    limit_s|Maximum ordinary elapsed seconds until a complete verified usable lead board.
    verify_s|Seconds reserved for final verification.
    publication_s|Seconds reserved for publication and read-back checks.
    """,
)
define(
    "run_measurement",
    "SHIFT_RUN_TIMES",
    OUTPUT,
    RUN,
    "Per-shift measured milestones",
    "One measured method, refresh mode and physical cutoff, tied to a specific plan.",
    "Bind to input fingerprint, plan_id and forecast revision. Read stages cumulatively from one origin, then difference adjacent values.",
    "A partial display cannot pass. Initial build and exceptional recovery are separate. The elapsed board time includes ordinary fallback.",
    """
    scene string|Named synthetic cutoff in the replay.
    cutoff instant|Physical planning instant. The reporting label is derived separately.
    credit object|Credited date and shift number.
    method string|Scheduling method actually measured.
    plan_id string|Verified frozen plan identifier.
    forecast string|Separate forecast revision.
    inputs object|Mode, fallback flag, normalized digest, open count, fetched and reused partitions.
    ordinary boolean|True for a normal cycle subject to the 15-minute gate.
    pre_pull_s seconds|Elapsed before the pull if cutoff is earlier. Already included in pull_s.
    pull_s seconds|Pull, validate and reconstruct inputs. No live database latency is measured in this replay.
    incumbent_s seconds|Time when a first verified candidate was available, inside the solver stage.
    solve_s seconds|Schedule search and candidate checks complete.
    crew_s seconds|Qualified crew selection and preference application complete.
    witness_s seconds|Final checks including alternate-start witnesses complete.
    staged_s seconds|Complete lead board prepared and checked.
    desktop_s seconds|All required desktop cells read and verified.
    board_s seconds|Phone read-back and board publication complete. This is the gated result.
    forecast_s seconds|Cumulative readiness of the independently checked forecast from the same origin.
    verified boolean|Independent schedule and publication evidence accepted.
    preferences_preserved boolean|Crew preference pass retained protected work and modeled economic results.
    fallback_verified string?|Normalized digest of the verified fallback, required when fallback occurred.
    within_900s boolean?|Original unrounded gate result for ordinary runs. Null for separately reported runs.
    next_shift integer|Scored dispatch records on the accepted shift.
    appointments integer|Unscored inspection duties on the board.
    display_rows integer|Complete displayed row count, equal to next_shift plus appointments.
    """,
    source="fleet_cycle.py / forward_delivery.py / run_times.py",
)
define(
    "live_run_span",
    "RUN_STAGE_TIMES",
    PROPOSED,
    RUN,
    "Private end-to-end telemetry",
    "One interval per run, stage, attempt and contributing data source or display probe.",
    "Correlate across acquisition, worker, storage, serving layer and client by an opaque run ID. Store failures too.",
    "Use monotonic elapsed durations within a process and synchronized UTC for correlation. Do not sum parallel spans or omit queue and retry time.",
    """
    run_id string|Durable identity created before first pull. Retain the same identity during ordinary fallback.
    cutoff instant|Designated physical site cutoff serialized as an unambiguous instant.
    first_pull instant|Earliest acquisition start across source systems, including prefetch.
    source_alias string?|Governed opaque source or probe name, without hostnames, queries or user data.
    stage string|Queue, connect, query, transfer, normalize, solve, verify, publish, desktop, phone or forecast.
    attempt integer|Retry number, including any full rebuild.
    started_at instant|UTC span opening.
    ended_at instant?|UTC span completion. An open span cannot prove readiness.
    duration_ms number?|Measured local monotonic duration in milliseconds.
    row_count integer?|Expected or verified count with a documented grain.
    status enum|Started, passed, failed, timed out or withheld with a redacted reason.
    plan_id string?|Accepted plan fingerprint, absent before publication.
    forecast_id string?|Separate verified forecast identifier when available.
    """,
    source="Integration proposal · extend run_times.py",
)

define(
    "forward_solver.Attempt",
    "FORECAST_ATTEMPTS",
    DERIVED,
    RUN,
    "Forward calendar attempt",
    "One solve attempt with the slots available so far.",
    "Keep all attempts in order, including a failed attempt or horizon extension.",
    "When the calendar ends, request later authorized staffing and station windows. Never invent an availability interval.",
    """
    slots|Number of slots in the attempted case.
    last_end|End minute of the last available slot, if any.
    status|Search status returned for the attempted calendar.
    remaining|Blocked job count after the attempt.
    retryable|Count of blocked operations that a later calendar might unlock.
    """,
)
define(
    "forward_solver.Outcome",
    "FORECAST_RESULTS",
    OUTPUT,
    RUN,
    "Forward solver decision",
    "One result for the requested cutoff after all calendar attempts.",
    "Use checked.firm for physical work and checked.forecast for the outlook. Store attempts and conclusion with the job census.",
    "Check publishable and independent verification separately from coverage of prices. The three raw monotonic timestamps are local to one process.",
    """
    economic|Selected economic search result before the assignment preference pass.
    checked|Independently reconciled physical and forecast plans after preference checks.
    attempts|History of calendar attempts, including remaining hard blockers.
    conclusion|COMPLETE, UNRESOLVED_HARD_INPUTS, NO_PLACEMENT_WITH_AVAILABLE_CALENDARS, SEARCH_LIMIT or REJECTED_TRIAL.
    opportunities|Verified development opportunities with a feasible alternative start.
    incumbent_at|Monotonic time when a first verified candidate became available.
    solved_at|Monotonic time when the economic search ended.
    crew_at|Monotonic time after staffing preferences.
    """,
)
define(
    "fleet_search.Solution",
    "SELECTED_SCHEDULES",
    OUTPUT,
    COST,
    "Selected economic schedule",
    "One search result per supplied case and method.",
    "Persist the full method, policy, trial history and input fingerprint alongside the plan.",
    "Use the label best verified plan found unless the status proves optimality. An unverified candidate cannot replace the incumbent.",
    """
    plan|Verified economic schedule before any subsequent assignment preferences.
    selected|Winning candidate label inside the selected method.
    trials|Results of candidate evaluations, including failures.
    first_incumbent_s|Seconds from search start to first retained candidate within this search.
    seconds|Elapsed search seconds for this invocation.
    status|Solver completion status. Only OPTIMAL supports an optimality claim.
    lower_bound|Valid economic lower bound if established for this solve.
    """,
)
define(
    "fleet_search.Trial",
    "SCHEDULE_TRIALS",
    DERIVED,
    COST,
    "Economic comparison record",
    "One attempted candidate within a search.",
    "Attach to its immutable reference case and the incumbent used for comparison.",
    "Log incomplete trials. Compare known costs only when the priced aircraft match and no coverage has been lost.",
    """
    name|Candidate strategy label.
    seconds|Time consumed by the trial.
    decision|Decision to keep, discard or reject the candidate.
    total|Whole-fleet cost when all aircraft can be priced.
    subtotal|Sum for the known priced subset, where available.
    covered|Aircraft keys in the priced subset.
    blocked|Unscheduled job count when a trial yielded a schedule.
    delta|Structured comparison to the incumbent, with coverage differences.
    details|Method-specific diagnostic evidence.
    """,
)
define(
    "fleet_search.SearchPolicy",
    "SEARCH_POLICY",
    SETTING,
    COST,
    "Bounded economic search controls",
    "One versioned computational policy, independent of enterprise business facts.",
    "Run identical budgets across methods and capture every setting in the study. These values belong to engineering configuration.",
    "Changes require matched development and held-out tests. None of these controls authorizes relaxation of an input constraint.",
    """
    rank_window|Size of the candidate ordering window.
    perturbations|Number of extra trial variations allowed.
    exact_jobs|Small-instance threshold for exact search.
    exact_nodes|Node budget for exact exploration.
    exchange|Enables bottleneck exchange attempts.
    flow|Enables the flow ordering variant.
    guides|Candidate ranking strategies available to the search.
    control_order|Whether to include the control ordering experiment.
    beams|Configured beam search variants.
    beam_width|Maximum retained alternatives per beam step.
    capacity_nodes|Node budget for capacity-based ordering.
    capacity_offsets|Starting offsets for capacity-based alternatives.
    close_cells|Size cutoff for compact closeout searches.
    close_width|Closeout neighborhood width.
    close_passes|Number of bounded closeout passes.
    close_group|Group size for closeout moves.
    close_after|Number of later positions considered in the neighborhood.
    close_radius|Maximum local displacement radius.
    close_nodes|Node budget for one closeout exploration.
    close_seconds|Per-search closeout time cap in seconds, also constrained by the cycle deadline.
    """,
)
define(
    "fleet_bound.Bound",
    "PENALTY_LOWER_BOUNDS",
    DERIVED,
    COST,
    "Economic lower-bound evidence",
    "One bound computed for a verified schedule and its priced aircraft.",
    "Compare with cost only for the same covered set. Use the bound to quantify uncertainty when an optimum is unknown.",
    "A lower bound remains separate from the cost of any executable plan.",
    """
    aircraft|Keys included in the bound calculation.
    total|Fleet bound only when the entire fleet is priced.
    covered|Bound on the covered subset.
    accrued|Unavoidable modeled charge through cutoff on this subset.
    earliest_only|Relaxed bound using individual earliest release times.
    """,
)
define(
    "fleet_plan.Recommendation",
    "CONTROL_PLANS",
    OUTPUT,
    COST,
    "Arrivals-only control result",
    "One recommendation from the physical comparison method.",
    "Use for matched control studies. Use the forward Outcome to include ECDs.",
    "Do not substitute the control for the forward model without showing its different coverage and inputs.",
    """
    method|Measured physical-control strategy.
    economic|Economic solution before staffing preferences.
    staffed|Verified solution with assignment preferences applied.
    verified_opportunities|Count of demonstrated training alternatives.
    bound|Supporting lower-bound evidence.
    """,
)


define(
    "interventions.Signal",
    "SUPPORT_OBSERVATIONS",
    SOURCE,
    OPS,
    "Intrashift support observation",
    "One synthetic observation on a committed SOI. Persist the actual opening plan and source revision alongside it privately.",
    "Bind site, line, job, plan and feed event ID before resolving the canonical job. Retain all corrections with their original times.",
    "Both clocks must be visible. A request or clearance cannot change a booking, prove completion, release a successor or establish score relief.",
    """
    job|Committed job key in the opening dispatch list. Match the exact line and SOI.|shop order operation line task
    kind|Material, tool, inspection, missing link, crew, pace, posting or clearance event. Preserve a separate completion feed.|station help call hold exception andon
    effective|Instant the condition was observed, in epoch minutes.|observed time problem start
    recorded|Earliest time this observation was available to FGI. Never backdate a later correction.|posting recorded ingestion
    estimate|Optional predicted SOI finish in epoch minutes for a pace signal. Missing estimates remain unknown.|estimated finish remaining time
    """,
)
define(
    "interventions.Policy",
    "INTERVENTION_RULES",
    SETTING,
    OPS,
    "Support response targets",
    "One approved rule set per site and effective interval. Demonstration values are synthetic.",
    "Record the revision with the intrashift observation time. Retain thresholds used when a lead saw the queue.",
    "Use positive minutes. Confirm with support owners before measuring response performance.",
    """
    response_minutes|Follow-up target from the active report posting or planned start for an ETRAC. A nearer planned finish shortens the target.
    refresh_minutes|Maximum age of a usable observation. Older signals need a fresh status check.
    """,
)
define(
    "decision_study.Trial",
    "FORECAST_SCENARIOS",
    SETTING,
    COST,
    "Synthetic forecast test definition",
    "One forecast readiness test per opening and scenario name.",
    "Pin to accepted plan, verified forecast, availability and effective economic rules. Derive gates from the opening only.",
    "Fix all current commitments. Weight only the joint paths, whose positive integer percentages must sum to 100. Do not infer frequencies from this exercise.",
    """
    name|Unique scenario key within the published opening.
    kind|One job, handoff, material test or joint path. Single tests are independent comparisons.
    label|Short explanation of the assumed change.
    gates|Map of affected job keys to earliest hypothetical ready instants in UTC epoch minutes.
    weight|Joint path weight in percent. Zero excludes a standalone test from the distribution.
    impact|Exact synthetic material impact identifier for a supplier or expedite case. Empty otherwise.
    parent|Committed predecessor of the affected forecast handoff. Empty for other tests.
    """,
)
define(
    "decision_witness",
    "SCENARIO_RESULTS",
    OUTPUT,
    COST,
    "Checked fleet comparison",
    "One bounded search result per scenario, input fingerprint and opening forecast.",
    "Verify against the exact base schedule. Reconstruct all changed bookings before checking constraints and repricing the full fleet.",
    "Reject unverified weighted paths. Withhold full costs on incomplete coverage. Never sum independent effects or move protected work.",
    """
    name string|Scenario definition for the selected study revision.
    verified bool|True after independent checks of the resulting schedule, costs and current commitments.
    reason string?|Explanation when the bounded search did not produce a verified comparison.
    changes array|Changed booking tuples with normalized job, UTC start minute and qualified crew. The public study uses synthetic crews.
    exchanges integer?|Number of moved bookings outside the original jobs and their descendants.
    finishes map?|Forecast finish per eligible aircraft after this single hypothetical change.
    prices map?|Modeled penalty by aircraft under the configured finish clock. Unknown terms stay null.
    cost object?|Unknown aircraft before and after, matched change, whole-fleet change and forecast total when permitted.
    """,
    source="decision_study.py · evaluate",
)
define(
    "service_watermark",
    "SOURCE_WATERMARKS",
    PROPOSED,
    RUN,
    "Complete-through source evidence",
    "One named source group per candidate publication. The rehearsal uses four synthetic groups.",
    "Key by source, site, cut and extraction version. The manifest binds the source label to a revision and complete-through instant.",
    "Obtain independently issued marks and verify sequence gaps and correction windows. The latest row timestamp alone cannot prove completeness.",
    """
    source string|Authoritative input group for scope and constraints, availability, roster and assumptions, or penalty terms.
    revision string|Immutable as-known version or fingerprint. Pin a schema and extraction policy with it.
    through timestamp|Latest instant for which the source owner attests coverage, with zone. Must cover the physical cutoff.
    """,
    source="service_lab/manifest.py · checkpoints",
)
define(
    "publications",
    "PLAN_PUBLICATIONS",
    LOCAL,
    RUN,
    "Private rehearsal publication journal",
    "One append-only accepted publication or withdrawal on the synthetic service timeline.",
    "Use epoch for concurrency and plan for the frozen work. Bind source marks, plan, forecast, scope and board fingerprints in the document.",
    "Reject stale generations. Never silently dispatch a historical plan after withdrawal or shift expiry.",
    """
    epoch|Monotone generation. Require the previous generation when publishing.
    kind|Publish exposes a verified result. Withdraw blocks active use.
    plan|Immutable accepted dispatch plan identifier.
    scene|Synthetic input cutoff label. Use physical site and cutoff keys privately.
    at|Server publication or withdrawal instant in epoch minutes on the fixture clock.
    document|Canonical manifest bytes including validity, revisions, stage timings and original board identity.
    fingerprint|Digest over exact document bytes. Verify against independent approved artifacts.
    """,
    source="service_lab/ledger.py · publications",
)
define(
    "reason_events",
    "REASON_HISTORY",
    LOCAL,
    FEED,
    "Private rehearsal team reason journal",
    "One validated report, added observation, technical decision, ownership acknowledgement, relief decision or reversal.",
    "Join publication by epoch, group by case ID in fact, link by frozen plan and SOI. Scope the idempotency key to the authenticated actor.",
    "Append the authoritative event, outbox reference and audit row in one transaction. Restrict raw notes and personnel to authorized roles.",
    """
    serial|Monotone journal version. The first report serial identifies its case.
    actor|Trusted principal derived on the server. No caller-selected role or person.
    request_id|Caller retry key unique within the authenticated principal.
    command_hash|Digest of the original request. A different payload cannot reuse the key.
    epoch|Active publication when the event was accepted. The cited opening can be earlier.
    occurred|Service recording time in epoch minutes. Keep claimed observation time separate.
    team|Team owning the frozen assignment, resolved from opening evidence.
    fact|Canonical validated event with derived role, source references and permitted text.
    fingerprint|Integrity digest for the persisted fact bytes.
    """,
    source="service_lab/ledger.py · reason_events",
)
define(
    "outbox",
    "CHANGE_EVENTS",
    LOCAL,
    RUN,
    "Private rehearsal consumer feed",
    "One durable reference committed with a publication, withdrawal or accepted team event.",
    "Consume by exclusive cursor under the same principal and scope. Maintain a private consumer checkpoint after durable processing.",
    "Expect retries. Deduplicate by stream and cursor. Keep notes, credentials and worker identifiers out of event payloads.",
    """
    cursor|Ordered stream identifier. Gaps are possible after authorization filtering.
    epoch|Publication generation that produced this reference.
    occurred|Recording time on the service clock, in UTC epoch minutes.
    topic|Publication change or type of accepted review action.
    team|Owning team when relevant. Global publication notifications have no team.
    serial|Optional reference to reason history. It confers no read permission.
    """,
    source="service_lab/ledger.py · outbox",
)
define(
    "access_log",
    "SERVICE_AUDIT",
    LOCAL,
    RUN,
    "Private rehearsal access trail",
    "One service operation, publication decision or denied request.",
    "Join publication generation, optional reason serial and the server trace. Retain independently and restrict access in the approved environment.",
    "Never log tokens, prompts, report text or raw headers. Forward to a protected audit sink and test loss of the sink before use.",
    """
    n|Stable local sequence for paged audit retrieval.
    request_id|Unique server trace returned for successful service calls, separate from the client retry key.
    recorded_utc|Actual host time when the service wrote the audit record.
    at|Simulated observation time in epoch minutes. Keep distinct from host time.
    actor|Server-resolved subject, worker identity or unbound on an unknown user.
    role|Grant used for this operation, independent of the view selector.
    channel|HTTP, MCP, ACP or publication worker.
    operation|Allowlisted operation or generic transport denial.
    status|Numeric success, refusal, conflict or service error code.
    epoch|Publication generation at the decision. Zero before first publication.
    serial|Accepted reason event serial when relevant.
    """,
    source="service_lab/ledger.py · access_log",
)
