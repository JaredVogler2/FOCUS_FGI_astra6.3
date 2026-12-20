"""Append-only local coordination log. Does not update the frozen source facts."""

import sqlite3
from contextlib import closing
from datetime import datetime, timezone

ROUTES = {
    "Precedence": "Manufacturing engineering",
    "Duration": "Industrial engineering",
    "Material": "Supply chain",
    "Inspection": "Quality",
    "Access": "Production support",
}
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
    def __init__(self, path, data):
        self.path = path
        self.data = data
        self.jobs = {j["id"]: j for j in data["jobs"]}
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
            db.commit()

    def events(self, after=0):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [
                dict(e)
                for e in db.execute(
                    "SELECT * FROM events WHERE revision=? AND id>? ORDER BY id",
                    (self.data["revision"], after),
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
                    history=[],
                ),
            )
            t["history"].append(e)
            t.update(state=e["state"], version=e["id"])
        with closing(sqlite3.connect(self.path)) as db:
            for number, relation, observed in db.execute(
                "SELECT ticket,relation,observed FROM proposals"
            ):
                if number in items:
                    t = items[number]
                    t["relation"] = relation
                    t["observed"] = observed
                    if observed is not None:
                        t["variance"] = observed - self.jobs[t["job"]]["minutes"]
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
                if type(ticket) is not int:
                    raise ValueError("Invalid ticket")
                prev = db.execute(
                    "SELECT * FROM events WHERE revision=? AND ticket=? ORDER BY id DESC LIMIT 1",
                    (rev, ticket),
                ).fetchone()
                if not prev or prev["id"] != p.get("version"):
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
                    datetime.now(timezone.utc).isoformat(),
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
                (rev, j["id"], actor, state, datetime.now(timezone.utc).isoformat()),
            )
            db.execute("INSERT INTO handoff_time VALUES(?,?)", (cur.lastrowid, elapsed))
            return dict(version=cur.lastrowid, state=state)
