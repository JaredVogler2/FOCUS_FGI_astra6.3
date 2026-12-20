"""Extra cold batch from synthetic generation through both end-user workspace layouts.

This deliberately overcharges the batch by running ALL 21 benchmark paths before
starting the normal workspace. Use check_readiness.py for the ordinary cycle SLA.
"""

import argparse
import csv
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter

from playwright.sync_api import expect, sync_playwright

from audit_delivery import check
from audit_report import audit
from check_readiness import DISPLAY, exercise
from workload import SCENES, digest, encode
from workspace import serve


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_roles(page, url, frozen):
    """Inspect the original named plan across every page and its unfiltered export."""
    page.goto(url)
    loc = page.locator
    expect(loc("#overviewPulse")).to_contain_text("31/33")
    loc('.overviewActions a[href="#dispatch"]').click()
    expect(loc("h1")).to_have_text("Lead dispatch")
    original = {a["soi"]: a for a in frozen["assignments"]}
    screen = []
    while True:
        rows = loc("tr[data-job]")
        expect(rows.first).to_be_visible()
        for r in rows.all():
            k = r.get_attribute("data-job")
            a = original[k]
            expect(r).to_contain_text(k)
            expect(r).to_contain_text(a["crew"][0])
            expect(r.locator("td [data-tip]").first).to_have_attribute(
                "data-tip", ", ".join(a["crew"])
            )
            expect(r).to_contain_text(a["start"][11:16])
            expect(r).to_contain_text(a["end"][11:16])
            screen.append(k)
        more = loc('[data-action="next"]')
        if more.is_disabled():
            break
        require(len(screen) < len(original), "Dispatch pagination loop")
        more.click()
    require(
        sorted(screen) == sorted(original) and len(screen) == 52, "Partial role display"
    )
    with page.expect_download() as capture:
        loc('[data-action="export"]').click()
    with capture.value.path().open(encoding="utf-8") as f:
        exported = list(csv.DictReader(f))
    require(
        [r["SOI"] for r in exported] == screen, "Export does not match visible dispatch"
    )
    for r in exported:
        a = original[r["SOI"]]
        require(
            r["Frozen plan ID"] == frozen["id"]
            and r["BEMSID"] == "; ".join(a["bemsids"])
            and r["Crew"] == "; ".join(a["crew"])
            and r["UTC start"] == a["start"]
            and r["UTC finish"] == a["end"],
            "Wrong exported assignment",
        )
    page.goto(url + "#tracker")
    expect(loc("#tracking")).to_contain_text("180 minutes outstanding")
    page.goto(url + "#supply")
    expect(loc("#supplyBoard")).to_contain_text("PN-8108")
    page.goto(url + "?work=impact#priorities")
    expect(loc(".priorityCard").first).to_contain_text("+1,155 units")
    page.goto(url + "?shift=following&period=day&date=2031-03-18#performance")
    expect(loc(".closed")).to_contain_text("109 of 125")
    expect(loc(".gauge strong")).to_have_text("86.7")
    return {
        "plan_id": frozen["id"],
        "rows": len(screen),
        "export": digest(encode(exported)),
    }


def check_readout(page, scene, report):
    """Check the selected trial and each displayed cumulative time in the workspace."""
    ordinary = [r for r in report["rows"] if r["ordinary"]]
    expect(page.locator("#cycleHealth")).to_contain_text("15/15 within 15 min")
    for index, key in enumerate(("board_s", "forecast_s")):
        label = page.locator(".clockStats strong").nth(index).inner_text()
        require(
            label.endswith(" s")
            and abs(float(label[:-2]) - max(r[key] for r in ordinary)) <= 0.00501,
            "Displayed maximum does not match the trial",
        )
    expect(page.locator(".clockStats strong").last).to_have_text("2")
    require(
        page.locator("#readiness .tablewrap").evaluate(
            "n => n.scrollWidth <= n.clientWidth + 1"
        ),
        "Clipped timing panel",
    )
    stages = ("pull_s", "file_s", "desktop_s", "board_s", "forecast_s")
    rows = page.locator("#readiness tbody tr")
    expect(rows).to_have_count(3)
    for i, mode in enumerate(("full", "delta", "reuse")):
        r = next(x for x in report["rows"] if (x["scene"], x["mode"]) == (scene, mode))
        cells = rows.nth(i).locator("td").all_text_contents()
        require(("Fallback included" in cells[0]) == r["fallback"], "Fallback missing")
        for label, key in zip(cells[1:], stages, strict=True):
            require(
                label.endswith(" s") and abs(float(label[:-2]) - r[key]) <= 0.000501,
                "Displayed stage does not match the measured path",
            )


def check_client(browser, server, report, phone, since):
    width = 390 if phone else 1440
    url = f"http://127.0.0.1:{server.server_port}/"
    context = browser.new_context(
        viewport=dict(width=width, height=844 if phone else 920),
        is_mobile=phone,
        has_touch=phone,
        device_scale_factor=2 if phone else 1,
        timezone_id="America/Los_Angeles",
    )
    try:
        page = context.new_page()
        page.set_default_timeout(30000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        context.on(
            "response", lambda r: errors.append(r.status) if r.status >= 400 else None
        )
        role = check_roles(page, url, server.app.data["frozen"])
        result = dict(width=width, dispatch=role, role_s=since(), boards=[])
        page.goto(url + "#reference")
        for scene in SCENES:
            r = next(
                x for x in report["rows"] if x["scene"] == scene and x["mode"] == "full"
            )
            if scene != "initial":
                page.locator('[data-select="Replay cut"]').select_option(scene)
            link = page.locator("#completeBoard")
            expect(link).to_have_attribute(
                "href", "/api/v1/reference/board?scene=" + scene, timeout=30000
            )
            expect(link).to_be_visible()
            check_readout(page, scene, report)
            with page.expect_popup() as popup:
                link.click()
            lead = popup.value
            try:
                lead.wait_for_load_state("load", timeout=30000)
                cells = lead.evaluate(DISPLAY)
                require(
                    cells["width"] == width
                    and len(cells["body"]) == r["next_shift"] == 365,
                    "Truncated lead board",
                )
                proof = digest(encode(cells["body"]))
                require(
                    proof == r["rendered"]["cells"],
                    "Delivered cells differ from verified board",
                )
                result["boards"].append(
                    dict(scene=scene, rows=365, cells=proof, elapsed_s=since())
                )
                print("User interface", width, scene, since(), flush=True)
            finally:
                lead.close()
        require(not errors, f"Client errors: {errors}")
        return result
    finally:
        context.close()


def inspect(home, since):
    report = json.loads((home / "report.json").read_bytes())
    worst = audit(report, home)
    result = dict(
        worst_ordinary_s=worst,
        paths=21,
        report=digest((home / "report.json").read_bytes()),
        benchmark_done_s=since(),
    )
    with (
        TemporaryDirectory() as tmp,
        serve("127.0.0.1", 0, Path(tmp) / "fresh.db", home) as server,
    ):
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium")
                )
                for phone in (False, True):
                    result["phone" if phone else "desktop"] = check_client(
                        browser, server, report, phone, since
                    )
                require(
                    result["desktop"]["dispatch"] == result["phone"]["dispatch"],
                    "Client plan divergence",
                )
                result["complete_s"] = since()
                browser.close()
        finally:
            server.shutdown()
    return result


def run(home):
    if home.exists():
        raise ValueError(
            "Choose a fresh output directory to preserve previous evidence"
        )
    start = perf_counter()

    def since():
        return round(perf_counter() - start, 4)

    exercise(home, 50000)
    receipt = inspect(home, since)
    elapsed = perf_counter() - start
    receipt["charged_s"] = round(elapsed, 4)
    receipt["within_900s"] = elapsed <= 900
    (home / "delivery.json").write_text(json.dumps(receipt, indent=2) + "\n")
    require(receipt["within_900s"], "Cold batch exceeded 900 s")
    # Reconcile the saved receipts outside the measured client interaction.
    check(
        (home / "report.json").read_bytes(),
        json.loads((home / "delivery.json").read_bytes()),
        home,
    )
    print(
        "PASS all paths and both application clients", receipt["complete_s"], "seconds"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.out)
