"""Synthetic single-host contention exercise. Measures saved reads, not a solve.

Use two independently started processes with their own model caches and
database connections. Measure the WSGI request including serialization, audit
and client decoding. No network, TLS, credentials or browser rendering here.
"""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from math import ceil
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from etrac import minute
from fleet_intake import require
from forward_release import replay
from service_lab.access import Grant
from service_lab.http import Application
from service_lab.ledger import Ledger
from service_lab.manifest import checkpoints
from service_lab.service import Service
from service_lab.worker import promote

PROCESSES = 2
THREADS = 4
ROUNDS = 4
REQUESTS = [
    ("manager", "status"),
    ("manager", "outlook/dispatch"),
    ("mechanic", "outlook/dispatch"),
    ("consumer", "outlook/decisions?panel=overview"),
    ("lead", "outlook/decisions?panel=interventions"),
    ("consumer", "outlook/decisions?panel=impact"),
    ("consumer", "outlook/decisions?panel=risk"),
    ("lead", "reasons"),
]
GRANTS = {
    "lead": Grant("lead", "work"),
    "manager": Grant("manager"),
    "mechanic": Grant("mechanic", "work", "SIM-P461"),
    "consumer": Grant("consumer"),
}


def client(app, plan, user, route):
    start = perf_counter()
    status = []
    path, _, query = route.partition("?")
    env = {
        "PATH_INFO": "/api/v1/" + path,
        "QUERY_STRING": query,
        "REMOTE_USER": user,
        "REQUEST_METHOD": "GET",
        "wsgi.input": BytesIO(b""),
    }
    raw = b"".join(app(env, lambda s, h: status.append(int(s[:3]))))
    data = json.loads(raw)
    elapsed = perf_counter() - start
    require(
        status == [200]
        and data["plan_id"] == plan
        and data["publication"] == 1
        and data["status"] == "current",
        "Publication mismatch",
    )
    d = data["data"]
    if path == "outlook/dispatch":
        jobs = d["assignments"]
        if user == "manager":
            require(len(jobs) == 390, "Manager lost part of the board")
        else:
            require(
                jobs and all("SIM-P461" in r["bemsids"] for r in jobs),
                "Mechanic scope changed",
            )
    elif user == "consumer":
        require(
            b"bemsids" not in raw
            and b"SIM-P" not in raw
            and d["study"]["available"]
            and d["selection"]["commitments"] == 390,
            "Unverified consumer view",
        )
    elif path == "reasons":
        require(len(d["items"]) == 1 and d["version"] == 1, "Missing shared report")
    elif path == "outlook/decisions":
        require(
            d["team"] == "work"
            and d["reason_version"] == 1
            and all(j["team"] == "work" for j in d["page"]["items"]),
            "Wrong team or version",
        )
    return elapsed, data["request_id"], d


def reader(index, store_path, now, plan, barrier, results):
    try:
        start = perf_counter()
        m = replay()
        app = Application(Service(Ledger(store_path), m, GRANTS, lambda: now))
        # Both processes submit the same retry token. Only one may create a fact.
        command = dict(
            epoch=1,
            plan_id=plan,
            version=0,
            key="same-command",
            event=dict(
                action="report",
                job="A14-0001",
                note="Synthetic kit needed",
                cause="material",
            ),
        )
        barrier.wait(timeout=45)
        reply = app.service.request(
            "mechanic", "submit", command, write_authorized=True
        )
        references = {}
        for pair in REQUESTS:
            references[pair] = client(app, plan, *pair)[2]
        first = perf_counter() - start
        barrier.wait(timeout=45)

        def compare(pair):
            span, trace, content = client(app, plan, *pair)
            require(content == references[pair], "Response changed under contention")
            return span, trace

        started = perf_counter()
        with ThreadPoolExecutor(max_workers=THREADS) as threads:
            samples = list(threads.map(compare, REQUESTS * ROUNDS))
        results.put((index, reply["data"], first, perf_counter() - started, samples))
    except BaseException:
        barrier.abort()
        raise


def check(store):
    m = replay()
    now = minute(m.row("busy")["cutoff"]) + 360
    plan = m.row("busy")["plan_id"]
    promote(store, m, "busy", checkpoints(m, "busy"), 0, lambda: now)
    ctx = get_context("spawn")
    sync = ctx.Barrier(PROCESSES)
    result = ctx.Queue()
    workers = [
        ctx.Process(target=reader, args=(i, store.path, now, plan, sync, result))
        for i in range(PROCESSES)
    ]
    for w in workers:
        w.start()
    try:
        for w in workers:
            w.join(timeout=90)
            require(w.exitcode == 0, "Reader failed or timed out")
        rows = [result.get(timeout=5) for _ in workers]
    finally:
        for w in workers:
            if w.is_alive():
                w.terminate()
                w.join()
        result.close()
    require(
        sorted(x[1]["replayed"] for x in rows) == [False, True],
        "Expected one idempotent retry",
    )
    traces = [trace for row in rows for _, trace in row[4]]
    duration = sorted(dt for row in rows for dt, _ in row[4])
    count = PROCESSES * len(REQUESTS) * ROUNDS
    require(len(traces) == len(set(traces)) == count, "Duplicate trace")
    with store.session() as db:
        audits = {
            row["request_id"]
            for row in db.execute("SELECT * FROM access_log WHERE status=200")
        }
        require(
            audits.issuperset(traces)
            and store.version(db) == 1
            and db.execute("SELECT count(*) FROM outbox").fetchone()[0] == 2,
            "Uncommitted or duplicated evidence",
        )
    print(
        json.dumps(
            dict(
                synthetic=True,
                platform="local WSGI, no network or solve",
                processes=PROCESSES,
                threads_per_process=THREADS,
                requests=count,
                assignments=390,
                open=m.row("busy")["inputs"]["open"],
                publication=1,
                plan=plan,
                first_round_s=sorted(round(x[2], 3) for x in rows),
                measured_window_s=round(max(x[3] for x in rows), 3),
                unique_reports=1,
                warm_ms={
                    str(p): round(duration[ceil(p / 100 * count) - 1] * 1000, 2)
                    for p in (50, 95, 100)
                },
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        store = Ledger(Path(directory) / "rehearsal.db")
        store.initialize()
        check(store)
