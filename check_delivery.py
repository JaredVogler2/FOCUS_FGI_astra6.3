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

from audit_delivery import check, inspection_rows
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


def check_inspection_dispatch(page, url):
    """A new tag changes the observed workload but cannot change the original crew or CSV."""
    page.goto(url + "?shift=second&elapsed=0#inspections")
    expected = inspection_rows()
    expect(page.locator("#ciWritten")).to_have_text("12 written · 30 expected")
    screen = page.locator("#ciResults tbody tr")
    expect(screen).to_have_count(len(expected))
    for index, entry in enumerate(expected):
        for text in (
            entry[2],
            entry[3],
            entry[4],
            entry[5],
            entry[6][11:16],
            entry[7][11:16],
            *entry[8].split(" / "),
            *entry[9].split(" / "),
        ):
            expect(screen.nth(index)).to_contain_text(text)
    with page.expect_download() as download:
        page.locator('[data-action="ci:export"]').click()
    with download.value.path().open(encoding="utf-8", newline="") as f:
        records = list(csv.reader(f))[1:]
    require(records == expected, "An inspection crew, time or duty was missing")
    page.locator("#ciMinute").fill("90")
    expect(page.locator('[data-amount="released"]')).to_have_text("18")
    expect(page.locator(".ciSource")).to_contain_text(expected[0][0][:10])
    expect(screen).to_have_count(len(expected))
    return digest(encode(records))


def check_readout(page, scene, report):
    """Check the selected trial and each displayed cumulative time in the workspace."""
    ordinary = [r for r in report["rows"] if r["ordinary"]]
    expect(page.locator("#cycleHealth")).to_contain_text("15/15 within 15 min")
    for index, key in enumerate(("board_s", "forecast_s")):
        label = page.locator("#readiness .clockStats strong").nth(index).inner_text()
        require(
            label.endswith(" s")
            and abs(float(label[:-2]) - max(r[key] for r in ordinary)) <= 0.00501,
            "Displayed maximum does not match the trial",
        )
    expect(page.locator("#readiness .clockStats strong").last).to_have_text("2")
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
        inspections = report.get("scenario") == "inspection-reserve"
        result = dict(width=width, dispatch=role, boards=[])
        if inspections:
            result["inspection_export"] = check_inspection_dispatch(page, url)
        result["role_s"] = since()
        page.goto(url + ("?sample=inspections" if inspections else "") + "#reference")
        for scene in SCENES:
            r = next(
                x for x in report["rows"] if x["scene"] == scene and x["mode"] == "full"
            )
            if scene != "initial":
                page.locator('[data-select="Replay cut"]').select_option(scene)
            link = page.locator("#completeBoard")
            expect(link).to_have_attribute(
                "href",
                "/api/v1/reference/board?scene="
                + scene
                + ("&sample=inspections" if inspections else ""),
                timeout=30000,
            )
            expect(link).to_be_visible()
            check_readout(page, scene, report)
            count = r["next_shift"]
            proof_fields = {}
            if inspections:
                ci = r["inspections"]
                count += ci["appointments"]
                proof_fields["plan_id"] = ci["plan_id"]
                expect(page.locator("#reference")).to_contain_text(
                    "Verified plan " + ci["plan_id"][:8]
                )
                expect(page.locator("#reference")).to_contain_text(
                    f"{ci['forecast_only']:,}"
                )
                expect(page.locator("#reference details summary").last).to_contain_text(
                    f"{ci['appointments']} scheduled"
                )
            with page.expect_popup() as popup:
                link.click()
            lead = popup.value
            try:
                lead.wait_for_load_state("load", timeout=30000)
                cells = lead.evaluate(DISPLAY)
                require(
                    cells["width"] == width
                    and len(cells["body"]) == count == r["rendered"]["verified_rows"]
                    and r["next_shift"] == 365,
                    "Truncated lead board",
                )
                proof = digest(encode(cells["body"]))
                require(
                    proof == r["rendered"]["cells"],
                    "Delivered cells differ from verified board",
                )
                result["boards"].append(
                    dict(
                        scene=scene,
                        rows=count,
                        cells=proof,
                        elapsed_s=since(),
                        **proof_fields,
                    )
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
    inspections = report.get("scenario") == "inspection-reserve"
    if inspections:
        from check_inspection_scale import audit as verify_ci

        worst = verify_ci(report)
        # Check all captured files again before either client sees a cut. A
        # second offline independent reconstruction follows the timed batch.
        for row in report["rows"]:
            for key, filename in [
                ("board", "lead.html"),
                ("forecast", "forecast.json"),
            ]:
                require(
                    digest((home / row["scene"] / row["mode"] / filename).read_bytes())
                    == row[key],
                    "CI file changed before delivery",
                )
            require(
                digest((home / "source" / row["scene"]).read_bytes()) == row["source"],
                "CI source changed",
            )
    else:
        worst = audit(report, home)
    result = dict(
        worst_ordinary_s=worst,
        paths=21,
        report=digest((home / "report.json").read_bytes()),
        benchmark_done_s=since(),
    )
    with (
        TemporaryDirectory() as tmp,
        serve(
            "127.0.0.1",
            0,
            Path(tmp) / "fresh.db",
            None if inspections else home,
            inspection_reference=home if inspections else None,
        ) as server,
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


def run(home, inspections=False):
    if home.exists():
        raise ValueError(
            "Choose a fresh output directory to preserve previous evidence"
        )
    start = perf_counter()

    def since():
        return round(perf_counter() - start, 4)

    if inspections:
        from check_inspection_scale import run as measure_inspections

        measure_inspections(home)
    else:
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
    parser.add_argument(
        "--inspections",
        action="store_true",
        help="Add conditional CI workload and verify the inspection screen and export.",
    )
    args = parser.parse_args()
    run(args.out, args.inspections)
