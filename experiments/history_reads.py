"""Reproduce the local seven-cutoff read benchmark against a checked WSGI stage.

Start each trial in a fresh process from the staged fgi-review directory.
The 21 reference response hashes are pinned to the e4a8b8a release, in path
order. Check every complete reply. No scheduling or network calls here.
"""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from math import ceil
from pathlib import Path
from queue import Empty, SimpleQueue
from random import Random
import sys
from threading import Barrier
from time import perf_counter
from urllib.parse import urlsplit


REFERENCE = "c0a452a0172a6b3754b13307e9c9d771675d31e26fac6549b204aa520de9fa1a"
READERS = 8
REPEATS = 4


def read(app, url, release):
    path = urlsplit(url)
    env = {
        "REQUEST_METHOD": "GET",
        "SCRIPT_NAME": "/content/fgi",
        "PATH_INFO": path.path,
        "QUERY_STRING": path.query,
        "wsgi.input": BytesIO(),
        "CONTENT_TYPE": "application/json",
        "CONTENT_LENGTH": "0",
    }
    replies = []

    def start(status, headers):
        replies.append((status, dict(headers)))

    body = b"".join(app(env, start))
    [(status, headers)] = replies
    if (
        status != "200 OK"
        or headers.get("X-FGI-Release") != release
        or headers.get("X-FGI-Workspace") != "synthetic-tab"
        or int(headers["Content-Length"]) != len(body)
    ):
        raise ValueError(f"Incomplete or mismatched response for {url}")
    return body


def measure(app, release, scenes, *, fetch=read):
    paths = [
        "/api/v1/outlook/" + action
        for scene in scenes
        for action in (
            f"dispatch?scene={scene}",
            f"forecast?scene={scene}&focus=protected",
            f"tracker?scene={scene}&elapsed=465&level=mbu&unit=Assembly",
        )
    ]
    before = perf_counter()
    expected = {p: sha256(fetch(app, p, release)).hexdigest() for p in paths}
    fingerprint = sha256("".join(expected.values()).encode("ascii")).hexdigest()
    if fingerprint != REFERENCE:
        raise ValueError("History inputs or public replies differ from the reference")
    warmup = perf_counter() - before
    order = [p for p in paths for _ in range(REPEATS)]
    Random(20261221).shuffle(order)
    jobs = SimpleQueue()
    for p in order:
        jobs.put(p)
    ready = Barrier(READERS + 1, timeout=60)

    def client():
        samples = []
        ready.wait()
        while True:
            try:
                url = jobs.get_nowait()
            except Empty:
                return samples
            start = perf_counter()
            body = fetch(app, url, release)
            elapsed = perf_counter() - start
            if sha256(body).hexdigest() != expected[url]:
                raise ValueError(f"Response changed for {url}")
            samples.append((url, elapsed))

    with ThreadPoolExecutor(max_workers=READERS) as pool:
        workers = [pool.submit(client) for _ in range(READERS)]
        start = perf_counter()
        ready.wait()
        replies = [r for worker in workers for r in worker.result()]
        wall = perf_counter() - start
    if Counter(p for p, _ in replies) != Counter(order):
        raise ValueError("Missing or repeated sample")
    times = sorted(t for _, t in replies)
    return dict(
        release=release,
        reference=fingerprint,
        readers=READERS,
        responses=len(times),
        warmup_s=round(warmup, 4),
        wall_s=round(wall, 4),
        p50_ms=round(1000 * times[ceil(len(times) * 0.50) - 1], 2),
        p95_ms=round(1000 * times[ceil(len(times) * 0.95) - 1], 2),
        max_ms=round(1000 * times[-1], 2),
    )


if __name__ == "__main__":
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        raise SystemExit("Use python -I -S -B from the staged fgi-review directory")
    sys.path.insert(0, str(Path.cwd()))
    from connect_review import BUNDLE_RELEASE, app
    from workload import SCENES

    if not BUNDLE_RELEASE:
        raise SystemExit("Missing release marker")
    result = measure(app, BUNDLE_RELEASE, SCENES)
    if sys.platform.startswith("linux"):
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["peak_worker_mib"] = round(peak / 1024, 2)
    print(json.dumps(result))
