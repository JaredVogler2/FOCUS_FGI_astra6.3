"""Append-only local coordination log. Does not update the frozen source facts."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

ROUTES = {
    "Precedence": "Manufacturing engineering",
    "Duration": "Industrial engineering",
    "Material": "Supply chain",
    "Search": "Fulfillment",
    "Inspection": "Quality",
    "Access": "Production support",
}
# Preserve the primary routing label for existing clients. Queue membership
# uses the complete set. One event and one discussion appear in both queues.
RECIPIENTS = {name: [owner] for name, owner in ROUTES.items()}
RECIPIENTS["Precedence"].append(ROUTES["Duration"])
RECIPIENTS["Material"].append("Fulfillment")

TRANSITIONS = {
    "Reported": {"In review"},
    "In review": {"Accepted", "Declined", "Needs detail"},
    "Needs detail": {"Reported"},
    "Accepted": {"Closed"},
    "Declined": {"Closed"},
}


class Conflict(ValueError):
    pass


class Log:
    def __init__(self, path, data, *, recorded_at=None):
        self.recorded_at = recorded_at
        self.path = path
        self.data = data
        self.jobs = {j["id"]: j for j in data["jobs"]}
        cut = data["frozen"]
        self.windows = {
            r["plan_id"]: dict(
                cutoff=r["at"],
                credit_date=r["credit_date"],
                shift_number=r["shift_number"],
            )
            for r in data["trend"]
        }
        self.windows[cut["id"]] = dict(
            cutoff=cut["start"],
            credit_date=cut["credit_date"],
            shift_number=cut["shift_number"],
        )
        with closing(sqlite3.connect(path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS events
              (id INTEGER PRIMARY KEY, revision TEXT, ticket INTEGER, job TEXT, kind TEXT,
               related TEXT, actor TEXT, state TEXT, note TEXT, created TEXT)""")
            db.execute("""CREATE TABLE IF NOT EXISTS handoffs
              (id INTEGER PRIMARY KEY, revision TEXT, job TEXT, actor TEXT, state TEXT, created TEXT)""")
            db.execute("""CREATE TABLE IF NOT EXISTS proposals
              (ticket INTEGER PRIMARY KEY, relation TEXT, observed INTEGER)""")
            db.execute("""CREATE TABLE IF NOT EXISTS handoff_time
              (event INTEGER PRIMARY KEY, elapsed INTEGER NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS review_sources
              (revision TEXT PRIMARY KEY, plan_id TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS review_facts
              (ticket INTEGER PRIMARY KEY, evidence TEXT NOT NULL)""")
            db.execute(
                "INSERT OR IGNORE INTO review_sources VALUES (?,?)",
                (data["revision"], cut["id"]),
            )
            if db.execute(
                "SELECT plan_id FROM review_sources WHERE revision=?",
                (data["revision"],),
            ).fetchone() != (cut["id"],):
                raise Conflict("Review source does not match this plan.")
            # A pre-existing journal can be upgraded only by its own original revision.
            for ticket, job in db.execute(
                """SELECT e.ticket,e.job FROM events e
                LEFT JOIN review_facts f ON f.ticket=e.ticket
                WHERE e.revision=? AND e.id=e.ticket AND f.ticket IS NULL""",
                (data["revision"],),
            ):
                self._capture(db, ticket, job)
            db.commit()

    def _capture(self, db, ticket, job, related=None):
        # Save the proposed change's context before the SOI leaves the open census.
        keys = (
            "soi",
            "title",
            "aircraft",
            "line_number",
            "team",
            "superintendent",
            "mbu",
            "rate",
            "rank",
            "minutes",
            "parents",
            "downstream",
        )
        facts = {k: self.jobs[job][k] for k in keys}
        if related:
            facts["related_work"] = {
                k: self.jobs[related][k]
                for k in (
                    "soi",
                    "aircraft",
                    "line_number",
                    "team",
                    "superintendent",
                    "mbu",
                )
            }
        db.execute(
            "INSERT INTO review_facts VALUES (?,?)",
            (ticket, json.dumps(facts, sort_keys=True)),
        )

    def events(self, after=0):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            placeholders = ",".join("?" for _ in self.windows)
            return [
                dict(e) | self.windows[e["plan_id"]]
                for e in db.execute(
                    f"""SELECT e.*,s.plan_id FROM events e JOIN review_sources s
                        ON s.revision=e.revision WHERE e.id>? AND s.plan_id IN
                        ({placeholders}) ORDER BY e.id""",
                    (after, *self.windows),
                )
            ]

    def tickets(self):
        items = {}
        for e in self.events():
            t = items.setdefault(
                e["ticket"],
                dict(
                    id=e["ticket"],
                    job=e["job"],
                    kind=e["kind"],
                    related=e["related"],
                    owner=ROUTES.get(e["kind"], "Shift lead"),
                    recipients=list(RECIPIENTS[e["kind"]]),
                    carried=e["plan_id"] != self.data["frozen"]["id"],
                    origin=dict(
                        plan_id=e["plan_id"],
                        revision=e["revision"],
                        **self.windows[e["plan_id"]],
                    ),
                    history=[],
                ),
            )
            t["history"].append(e)
            t.update(state=e["state"], version=e["id"])
        with closing(sqlite3.connect(self.path)) as db:
            for number, t in items.items():
                row = db.execute(
                    """SELECT f.evidence,p.relation,p.observed FROM review_facts f
                        LEFT JOIN proposals p ON p.ticket=f.ticket WHERE f.ticket=?""",
                    (number,),
                ).fetchone()
                if not row:
                    raise Conflict("Original review evidence unavailable.")
                evidence, relation, observed = row
                t["evidence"] = json.loads(evidence)
                if t["evidence"]["soi"] != t["job"]:
                    raise Conflict("Original review SOI changed.")
                t["relation"] = relation
                t["observed"] = observed
                if observed is not None:
                    t["variance"] = observed - t["evidence"]["minutes"]
        return list(reversed(items.values()))

    def append(self, p):
        rev = self.data["revision"]
        if p.get("revision") != rev:
            raise Conflict("Reload this schedule before submitting.")

        def field(k, limit):
            s = p.get(k)
            if not isinstance(s, str) or not 1 <= len(s.strip()) <= limit:
                raise ValueError(f"Supply {k} (1–{limit} characters).")
            return s.strip()

        actor = field("actor", 60)
        note = field("note", 800)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.row_factory = sqlite3.Row
            if "ticket" in p:
                ticket = p["ticket"]
                if type(ticket) is not int or not 0 < ticket < 2**63:
                    raise ValueError("Invalid ticket")
                prev = db.execute(
                    """SELECT e.*,s.plan_id FROM events e
                       LEFT JOIN review_sources s ON s.revision=e.revision
                       WHERE ticket=? ORDER BY id DESC LIMIT 1""",
                    (ticket,),
                ).fetchone()
                if (
                    not prev
                    or prev["plan_id"] not in self.windows
                    or type(p.get("version")) is not int
                    or prev["id"] != p["version"]
                ):
                    raise Conflict("Review changed. Reload before replying.")
                state = field("state", 24)
                if state not in TRANSITIONS.get(prev["state"], set()):
                    raise ValueError("Invalid review step")
                job, kind, related = prev["job"], prev["kind"], prev["related"]
            else:
                job = field("job", 64)
                kind = field("kind", 32)
                if job not in self.jobs or kind not in ROUTES:
                    raise ValueError("Unknown job or issue")
                related = field("related", 64) if kind == "Precedence" else ""
                if related and (related == job or related not in self.jobs):
                    raise ValueError("Select another operation.")
                ticket = db.execute(
                    "SELECT coalesce(max(id),0)+1 FROM events"
                ).fetchone()[0]
                state = "Reported"
                relation = None
                observed = None
                if kind == "Precedence":
                    relation = p.get("relation", "Review")
                    if relation not in (
                        "Review",
                        "Add predecessor",
                        "Remove predecessor",
                    ):
                        raise ValueError("Unknown relation change.")
                    target = self.jobs[job]
                    if (
                        relation == "Remove predecessor"
                        and related not in target["parents"]
                    ):
                        raise ValueError(
                            "The selected operation is not a direct predecessor."
                        )
                    if relation == "Add predecessor":
                        if related in target["parents"]:
                            raise ValueError("This predecessor already exists.")
                        if related in target["downstream"]:
                            raise ValueError(
                                "This creates a cycle. Choose Review to report the conflict."
                            )
                if kind == "Duration" and p.get("observed") is not None:
                    observed = p["observed"]
                    if type(observed) is not int or not 1 <= observed <= 10080:
                        raise ValueError("Use 1–10080 observed minutes.")
                if relation or observed:
                    db.execute(
                        "INSERT INTO proposals VALUES(?,?,?)",
                        (ticket, relation, observed),
                    )
                self._capture(db, ticket, job, related)
            cur = db.execute(
                "INSERT INTO events VALUES(NULL,?,?,?,?,?,?,?,?,?)",
                (
                    rev,
                    ticket,
                    job,
                    kind,
                    related,
                    actor,
                    state,
                    note,
                    self.recorded_at or datetime.now(timezone.utc).isoformat(),
                ),
            )
            return dict(ticket=ticket, version=cur.lastrowid, state=state)

    def handoffs(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [
                dict(r)
                for r in db.execute(
                    "SELECT h.*,coalesce(t.elapsed,0) AS elapsed FROM handoffs h LEFT JOIN handoff_time t ON h.id=t.event WHERE h.revision=? ORDER BY h.id",
                    (self.data["revision"],),
                )
            ]

    def handoff(self, p):
        rev = self.data["revision"]
        if rev != p.get("revision"):
            raise Conflict("Revision changed.")
        elapsed = p.get("elapsed", 360)
        if type(elapsed) is not int or not 0 <= elapsed < self.data["span"]:
            raise ValueError("Outside frozen shift")
        j = self.jobs.get(p.get("job")) if isinstance(p.get("job"), str) else None
        if not j or j["status"] != "This shift":
            raise ValueError("Only this shift's assignments can be acknowledged.")
        actor = p.get("actor")
        state = p.get("state")
        if actor not in j["crew"]:
            raise ValueError("Choose an assigned crew member.")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            prev = db.execute(
                "SELECT id,state FROM handoffs WHERE revision=? AND job=? ORDER BY id DESC LIMIT 1",
                (rev, j["id"]),
            ).fetchone()
            last_time = db.execute(
                "SELECT max(t.elapsed) FROM handoffs h JOIN handoff_time t ON t.event=h.id WHERE h.revision=?",
                (rev,),
            ).fetchone()[0]
            if last_time is not None and elapsed < last_time:
                raise Conflict(
                    "Move the replay forward to the latest report before posting."
                )
            if p.get("version") != (prev[0] if prev else 0):
                raise Conflict("Handoff changed. Reload before updating.")
            if (
                state
                != {
                    None: "Acknowledged",
                    "Acknowledged": "Completion reported",
                    "Completion reported": "Acknowledged",
                }[prev[1] if prev else None]
            ):
                raise ValueError("Acknowledge the assignment first.")
            if state == "Completion reported":
                completed = self.data["completed"]
                for parent in j["parents"]:
                    if parent in completed:
                        continue
                    last = db.execute(
                        "SELECT state FROM handoffs WHERE revision=? AND job=? ORDER BY id DESC LIMIT 1",
                        (rev, parent),
                    ).fetchone()
                    if not last or last[0] != "Completion reported":
                        raise Conflict("Predecessor report missing: " + parent)
            if prev and prev[1] == "Completion reported":
                for child in j["children"]:
                    last = db.execute(
                        "SELECT state FROM handoffs WHERE revision=? AND job=? ORDER BY id DESC LIMIT 1",
                        (rev, child),
                    ).fetchone()
                    if last and last[0] == "Completion reported":
                        raise Conflict("Retract dependent reports first: " + child)
            cur = db.execute(
                "INSERT INTO handoffs VALUES(NULL,?,?,?,?,?)",
                (
                    rev,
                    j["id"],
                    actor,
                    state,
                    self.recorded_at or datetime.now(timezone.utc).isoformat(),
                ),
            )
            db.execute("INSERT INTO handoff_time VALUES(?,?)", (cur.lastrowid, elapsed))
            return dict(version=cur.lastrowid, state=state)
