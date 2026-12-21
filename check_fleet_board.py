"""Exercise the complete standalone lead view on a verified synthetic shift."""

import csv
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright
from benchmark import capture_reference
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from threading import Thread
from check_readiness import browser_probe, LeadBoard

from fleet_board import render
from fleet_crew import CrewPolicy, prefer
from fleet_intake import read
from fleet_search import optimize
from fleet_source import CAL, ZONE, capture
from refresh import Store
from verify import verify_board


@contextmanager
def local_board(path):
    with ThreadingHTTPServer(("127.0.0.1", 0), LeadBoard) as server:
        server.board = path
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/lead"
        finally:
            server.shutdown()


def fixture(home):
    root = home / "source"
    checksum = capture(root, 9000, "development")
    sample = read(root, Store(CAL, zone=ZONE), "quiet", checksum)
    c = sample.case
    solution = optimize(c)
    p = prefer(
        c,
        solution.plan,
        sample.evidence,
        CrewPolicy(150, frozenset({"work", "specialist"})),
    )
    frozen = capture_reference(
        c, p, 480, sample.report["source"], sample.report["assumptions"]
    )
    data = render(c, p, frozen)
    path = home / "lead.html"
    path.write_bytes(data)
    return path, frozen, verify_board(c, p, data, three_shift=True)


def exercise(browser, name, width, path, frozen, expected):
    page = browser.new_page(
        viewport={"width": width, "height": 850}, has_touch=width < 1000
    )
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(path)
    page.wait_for_selector("tbody tr[data-index]")
    if os.getenv("SCREENSHOTS") and name == "chromium":
        page.screenshot(path=f"{os.environ['SCREENSHOTS']}/lead-{width}.png")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert page.locator("tbody tr:visible").count() == len(expected)
    page.locator("#help").click()
    assert "22:00" in page.locator("dialog").inner_text()
    page.locator("dialog button").click()
    person = frozen.assignments[0].bemsids[0]
    page.locator("#search").fill(person)
    assert 0 < page.locator("tbody tr:visible").count() < len(expected)
    page.locator("tbody tr:visible").first.click()
    assert person in page.locator("dialog").inner_text()
    page.locator("dialog button").click()
    page.locator("#reset").click()
    page.locator("#scope").select_option(label="Protected")
    assert page.locator("tbody tr:visible").count() == sum(
        b.protected for b in frozen.assignments
    )
    page.locator("#scope").select_option(label="Inspection duties")
    assert page.locator("tbody tr:visible").count() == len(frozen.appointments)
    page.locator("#reset").click()
    a = expected[0][2]
    page.locator("#aircraft").select_option(a)
    assert page.locator("tbody tr:visible").count() == sum(x[2] == a for x in expected)
    page.locator("#reset").click()
    page.locator("#clock").click()
    assert "EST" in page.locator("tbody tr").first.locator("td").first.inner_text()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    with page.expect_download() as download:
        page.locator("#save").click()
    with open(download.value.path(), newline="") as src:
        rows = list(csv.reader(src))
    assert len(rows) == len(expected) + 1 and all(x[-1] == frozen.id for x in rows[1:])
    assert [x[:9] for x in rows[1:]] == expected
    assert not errors, errors
    page.close()
    print(
        f"PASS {name} {width} full {len(expected)} assignments, search, details, help, export and filters",
        flush=True,
    )


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        path, frozen, expected = fixture(Path(tmp))
        with browser_probe() as probe:
            for layout in ("desktop", "phone"):
                assert probe(path, layout) == expected
        with local_board(path) as url, sync_playwright() as pw:
            for name in os.getenv("ENGINES", "chromium").split(","):
                options = {}
                if name == "chromium" or os.getenv(name.upper()):
                    options["executable_path"] = os.getenv(
                        name.upper(), "/usr/bin/chromium"
                    )
                browser = getattr(pw, name).launch(**options)
                for width in (1440, 390, 320):
                    exercise(browser, name, width, url, frozen, expected)
                browser.close()
