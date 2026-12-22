"""Single-host durable reference. Transactions include the journal, audit and outbox.

Use a managed database with server-enforced grants and independent audit
retention for multiple hosts. This local SQLite file is for the rehearsal.
"""

from contextlib import closing, contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from workload import digest, encode

FORMAT = 1
DDL = """
CREATE TABLE IF NOT EXISTS publications(
    epoch INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK(kind IN ('publish','withdraw')),
    plan TEXT NOT NULL, scene TEXT NOT NULL, at INTEGER NOT NULL,
    document BLOB NOT NULL, fingerprint TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reason_events(
    serial INTEGER PRIMARY KEY, actor TEXT NOT NULL,
    request_id TEXT NOT NULL, command_hash TEXT NOT NULL,
    epoch INTEGER NOT NULL REFERENCES publications(epoch),
    occurred INTEGER NOT NULL, team TEXT NOT NULL,
    fact BLOB NOT NULL, fingerprint TEXT NOT NULL,
    UNIQUE(actor,request_id));
CREATE TABLE IF NOT EXISTS outbox(
    cursor INTEGER PRIMARY KEY,
    epoch INTEGER NOT NULL REFERENCES publications(epoch),
    occurred INTEGER NOT NULL, topic TEXT NOT NULL, team TEXT,
    serial INTEGER REFERENCES reason_events(serial));
CREATE TABLE IF NOT EXISTS access_log(
    n INTEGER PRIMARY KEY, request_id TEXT NOT NULL UNIQUE, recorded_utc TEXT NOT NULL,
    at INTEGER NOT NULL, actor TEXT NOT NULL, role TEXT NOT NULL,
    channel TEXT NOT NULL, operation TEXT NOT NULL, status INTEGER NOT NULL,
    epoch INTEGER NOT NULL, serial INTEGER);
"""
SCHEMA_TABLES = ("publications", "reason_events", "outbox", "access_log")


class Error(ValueError):
    """An externally safe status and short code, without data or exception text."""

    def __init__(self, status, code):
        self.status = status
        self.code = code
        super().__init__(code)


def ensure(condition, status=400, code="invalid_request"):
    if not condition:
        raise Error(status, code)


class Ledger:
    def __init__(self, path):
        self.path = Path(path)

    def connect(self, create=False):
        uri = self.path.absolute().as_uri() + ("?mode=rwc" if create else "?mode=rw")
        db = sqlite3.connect(uri, uri=True, timeout=6, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        if not create and db.execute("PRAGMA user_version").fetchone()[0] != FORMAT:
            db.close()
            raise Error(503, "storage_version")
        return db

    def initialize(self):
        """Explicit worker action. A missing file never becomes an empty service."""
        with closing(self.connect(create=True)) as db:
            actual = db.execute("PRAGMA user_version").fetchone()[0]
            ensure(actual in (0, FORMAT), 503, "storage_version")
            if actual == 0:
                ensure(
                    not db.execute(
                        "SELECT 1 FROM sqlite_schema WHERE type='table'"
                    ).fetchone(),
                    409,
                    "not_empty",
                )
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("BEGIN IMMEDIATE;\n" + DDL)
            for name in SCHEMA_TABLES:
                for action in ("delete", "update"):
                    db.execute(f"""CREATE TRIGGER IF NOT EXISTS {name}_{action}_guard
                         BEFORE {action} ON {name} BEGIN
                         SELECT RAISE(ABORT,'append only'); END""")
            db.execute(f"PRAGMA user_version={FORMAT}")
            db.commit()

    @contextmanager
    def session(self, *, write=False):
        with closing(self.connect()) as db, db:
            if not write:
                db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db

    @staticmethod
    def epoch(db):
        return db.execute("SELECT coalesce(max(epoch),0) FROM publications").fetchone()[
            0
        ]

    @staticmethod
    def version(db):
        return db.execute(
            "SELECT coalesce(max(serial),0) FROM reason_events"
        ).fetchone()[0]

    @staticmethod
    def current(db):
        return db.execute(
            "SELECT * FROM publications ORDER BY epoch DESC LIMIT 1"
        ).fetchone()

    @staticmethod
    def audit(
        db,
        now,
        actor,
        role,
        channel,
        operation,
        status,
        epoch,
        serial=None,
        *,
        request_id=None,
    ):
        """Never write a user prompt, a report note, a credential or a raw header."""
        key = request_id or uuid4().hex
        db.execute(
            """INSERT INTO access_log
            (request_id,recorded_utc,at,actor,role,channel,operation,status,epoch,serial)
            VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (
                key,
                datetime.now(timezone.utc).isoformat(),
                now,
                actor,
                role,
                channel,
                operation,
                status,
                epoch,
                serial,
            ),
        )
        return key

    @staticmethod
    def event(db, epoch, now, topic, team=None, serial=None):
        return db.execute(
            """INSERT INTO outbox(epoch,occurred,topic,team,serial)
                                  VALUES(?,?,?,?,?)""",
            (epoch, now, topic, team, serial),
        ).lastrowid

    def append_publication(self, db, kind, document, expected, now):
        ensure(self.epoch(db) == expected, 409, "publication_changed")
        latest = expected + 1
        raw = encode(document)
        db.execute(
            "INSERT INTO publications VALUES(?,?,?,?,?,?,?)",
            (
                latest,
                kind,
                document["identity"]["plan_id"],
                document["identity"]["scene"],
                now,
                raw,
                digest(raw),
            ),
        )
        self.event(
            db, latest, now, "plan.published" if kind == "publish" else "plan.withdrawn"
        )
        self.audit(
            db, now, "synthetic-worker", "publisher", "worker", kind, 200, latest
        )
        return latest

    @staticmethod
    def load(row):
        ensure(row is not None, 503, "no_publication")
        ensure(
            digest(row["document"]) == row["fingerprint"], 503, "unverified_publication"
        )
        doc = json.loads(row["document"])
        ensure(
            row["scene"] == doc["identity"]["scene"]
            and row["plan"] == doc["identity"]["plan_id"],
            503,
            "invalid_manifest",
        )
        return doc

    @staticmethod
    def append_reason(db, actor, key, request_hash, epoch, now, team, event):
        raw = encode(event)
        number = db.execute(
            """INSERT INTO reason_events
                    (actor,request_id,command_hash,epoch,occurred,team,fact,fingerprint)
                    VALUES(?,?,?,?,?,?,?,?)""",
            (actor, key, request_hash, epoch, now, team, raw, digest(raw)),
        ).lastrowid
        Ledger.event(db, epoch, now, "reason." + event["action"], team, number)
        return number
