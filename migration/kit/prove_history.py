"""Run the staging SQL against synthetic SQLite tables, without connecting to a service."""

from pathlib import Path
from contextlib import closing
import sqlite3


def query(name):
    return (Path(__file__).parent / "sql" / (name + ".sql")).read_text(encoding="utf-8")


def require(value, label):
    if not value:
        raise ValueError(label)
    return label


def prove():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE staged_events (
                source_id TEXT, event_id TEXT, version INTEGER, entity_key TEXT,
                kind TEXT, event_value TEXT, effective_at INTEGER, recorded_at INTEGER,
                observed_at INTEGER, revision_action TEXT, sequence_id INTEGER
            );
            CREATE TABLE staged_jobs (job_key TEXT, line_number TEXT, soi TEXT);
            CREATE TABLE staged_impacts (impact_id TEXT, line_number TEXT, soi TEXT,
                                         recorded_at INTEGER, actual_arrival INTEGER);
            INSERT INTO staged_jobs VALUES ('A-S', '0001', 'S'), ('B-S', '0002', 'S');
            INSERT INTO staged_impacts VALUES ('I1', '0001', 'S', 15, NULL), ('I2', '0001', 'S', 16, 15);
            INSERT INTO staged_events VALUES
              ('demo','a',1,'A','open_job','A-S',1,1,1,'upsert',1),
              ('demo','b',1,'A','add_constraint','stop',2,2,2,'upsert',2),
              ('demo','c',1,'A','remove_constraint','stop',4,4,4,'upsert',3),
              ('demo','d',1,'A','complete_job','A-S',8,8,8,'upsert',4),
              ('demo','d',2,'A','complete_job','A-S',8,12,13,'retract',4),
              ('demo','e',1,'B','open_job','B-S',7,7,7,'upsert',5),
              ('demo','e',2,'B','open_job','B-S',18,10,10,'supersede',5);
        """)

        def findings(name, cut):
            return dict(db.execute(query(name), {"cut": cut}))

        def history(cut):
            if any(findings("revision-checks", cut).values()):
                raise ValueError("Rejected revision batch")
            return [r[1] for r in db.execute(query("as-known"), {"cut": cut})]

        yield require(
            history(3) == ["a", "b"] and history(6) == ["a", "b", "c"],
            "Add and remove remain distinct replay events",
        )
        yield require(
            history(9) == ["a", "b", "c", "e", "d"]
            and history(10) == ["a", "b", "c", "d"],
            "A superseding future effective date hides the old revision",
        )
        yield require(
            history(12) == ["a", "b", "c", "d"]
            and history(13) == ["a", "b", "c"]
            and history(18) == ["a", "b", "c", "e"]
            and "d" in history(9),
            "A late retraction does not rewrite an earlier snapshot",
        )
        db.execute(
            "INSERT INTO staged_events SELECT * FROM staged_events WHERE event_id='a'"
        )
        yield require(
            findings("revision-checks", 18)["duplicate_version"] == 1,
            "Duplicate source revisions rejected",
        )
        yield require(
            not any(findings("join-checks", 18).values()),
            "Two impacts on the same job pass the exact line and SOI join",
        )
        db.executescript("""
            INSERT INTO staged_jobs VALUES ('A2-S','0001','S');
            INSERT INTO staged_impacts VALUES ('I3','0999','S',10,20);
        """)
        tests = findings("join-checks", 18)
        yield require(
            (tests["ambiguous_impact"], tests["orphan_impact"], tests["future_actual"])
            == (2, 1, 1),
            "Ambiguous and missing links and a future actual arrival fail",
        )


if __name__ == "__main__":
    for result in prove():
        print("PASS", result)
