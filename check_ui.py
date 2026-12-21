"""Optional Playwright acceptance suite. Uses its own temporary review store."""

import csv
import json
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from workspace import serve


def capture_views(browser, url, folder):
    """Optional documentation screenshots from fresh, verified synthetic views."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, route, selector, content in (
        ("overview", "", "#overviewPulse", "31/33"),
        (
            "mobile-priorities",
            "?work=impact#priorities",
            ".priorityCard",
            "+1,155 units",
        ),
        ("mobile-tracker", "#tracker", "#tracking", "180 minutes outstanding"),
        ("ready", "#reference", "#cycleHealth", "15/15 within 15 min"),
        ("mobile-ready", "#reference", "#cycleHealth", "15/15 within 15 min"),
        (
            "mobile-performance",
            "?shift=following&period=day&date=2031-03-18#performance",
            ".gauge",
            "86.7",
        ),
    ):
        phone = name.startswith("mobile")
        page = browser.new_page(
            viewport={
                "width": 390 if phone else 1440,
                "height": 2100 if name.endswith("ready") else 860 if phone else 1000,
            },
            is_mobile=phone,
            has_touch=phone,
            device_scale_factor=2 if phone else 1,
        )
        try:
            page.goto(url + route)
            expect(page.locator(selector).first).to_contain_text(content)
            page.evaluate("document.fonts.ready")
            target = page.locator("#readiness") if name.endswith("ready") else page
            if name.endswith("ready"):
                assert target.evaluate(
                    """section => {
                        const rect=section.getBoundingClientRect();
                        const head=document.getElementById("top").getBoundingClientRect();
                        return rect.top >= head.bottom && rect.bottom <= innerHeight;
                    }"""
                ), "Readiness capture would obscure content"
            target.screenshot(
                path=folder / (name + ".png"), animations="disabled", scale="css"
            )
        finally:
            page.close()


def exercise(browser, url):
    page = browser.new_page(viewport={"width": 1440, "height": 980})
    page.set_default_timeout(3500)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    page.goto(url)
    loc = page.locator

    def click(sel):
        loc(sel).first.click()

    def go(name):
        page.goto(url + "#" + name)
        page.wait_for_function(
            "name=>document.title.startsWith(name)",
            arg={
                "dispatch": "Lead dispatch",
                "priorities": "Priority work",
                "mechanics": "Mechanic history",
                "tracker": "Shift tracker",
                "mechanic": "My work",
                "engineering": "Engineering",
                "overview": "Overview",
                "supply": "Supply chain",
                "performance": "Performance",
                "fleet": "Fleet outlook",
                "economics": "Fleet decisions",
                "support": "Support desk",
                "customer": "Customer view",
                "quality": "Quality",
                "inspections": "Inspections",
                "sources": "Data sources",
                "reference": "Scale replay",
                "jobs": "All work",
            }[name],
        )

    expect(loc("h1")).to_have_text("Shift overview")
    loc(".metric .info").first.hover()
    expect(loc("#tip")).to_contain_text("throughput")
    click('[data-action="segment:Blocked"]')
    expect(loc(".toolbar .count")).to_have_text("29")
    click('a[href="#dispatch"].primary')
    expect(loc("h1")).to_have_text("Lead dispatch")
    click("[data-action=pins]")
    expect(loc("tbody tr")).to_have_count(2)
    click(".jobtitle")
    click("#handoff button")
    expect(loc("#drawer")).to_contain_text("Acknowledged")
    click("#handoff button")
    expect(loc("#drawer")).to_contain_text("Completion reported")
    page.keyboard.press("Escape")
    with page.expect_download() as dl:
        click("[data-action=export]")
    assert len(dl.value.path().read_text().splitlines()) == 3
    go("mechanic")
    click("[data-action=report]")
    loc("#related select").select_option("WO-4111")
    loc("#report textarea").fill("Please check order <demo>")
    click("#report button")
    expect(loc("#drawer")).to_contain_text("Manufacturing engineering")
    expect(loc("#drawer")).to_contain_text("Industrial engineering")
    expect(loc("#drawer")).to_contain_text("Related SOI WO-4111")
    expect(loc(".entry p")).to_have_text("Please check order <demo>")
    page.keyboard.press("Escape")
    go("engineering")
    for discipline in ("Manufacturing engineering", "Industrial engineering", ""):
        loc('[data-select="Discipline"]').select_option(discipline)
        expect(loc('.reviewPanel [data-action="ticket:1"]')).to_have_count(1)
    click('[data-action="ticket:1"]')
    for msg, state in [
        ("Checking network", "In review"),
        ("Routing change for validation", "Accepted"),
        ("Reply recorded", "Closed"),
    ]:
        loc("#reply [name=state]").select_option(state)
        loc("#reply textarea").fill(msg)
        click("#reply button")
        expect(loc(".entry").last).to_contain_text(msg)
    page.keyboard.press("Escape")
    go("mechanic")
    expect(loc("#main")).to_contain_text("Reply recorded")
    click("[data-action=report]")
    loc("#report [name=kind]").select_option("Duration")
    loc("#observed input").fill("105")
    loc("#report textarea").fill("Review the fixture duration")
    click("#report button")
    expect(loc("#drawer")).to_contain_text("Industrial engineering")
    expect(loc("#drawer")).to_contain_text("+15 min")
    page.keyboard.press("Escape")
    go("supply")
    click('[data-action="scenario:PK-317"]')
    expect(loc("#drawer")).to_contain_text("AC-210")
    expect(loc("#drawer")).to_contain_text("AC-212")
    page.keyboard.press("Escape")
    click(".jobtitle")
    expect(loc("#drawer")).to_contain_text("PK-108")
    page.keyboard.press("Escape")
    page.keyboard.press("/")
    loc("#finder input").fill("SOI WO-4186 line 0205")
    click("#matches .node")
    expect(loc("#drawer")).to_contain_text("Shop Order Identifier (SOI)")
    expect(loc("#drawer .observation")).to_contain_text("PK-613")
    expect(loc("#drawer .observation")).to_contain_text("Blocked")
    page.keyboard.press("Escape")
    expect(loc("#supplyBoard")).not_to_contain_text("PK-613")
    click('[data-action="supply:tracker"]')
    expect(loc("#supplyBoard")).to_contain_text("PK-613")
    expect(loc("#supplyBoard")).to_contain_text("Past ECD")
    click('[data-action="impact:PK-317"]')
    expect(loc("#drawer")).to_contain_text("Mar 18 · 19:00")
    expect(loc("#drawer")).to_contain_text("Mar 19 · 01:00")
    page.keyboard.press("Escape")
    click('[data-action="supplyreport:PK-613"]')
    expect(loc("#route")).to_contain_text("Supply chain")
    expect(loc("#report textarea")).to_have_value(
        re.compile(".*PN-8613.*Line 0205.*SOI WO-4186.*")
    )
    page.keyboard.press("Escape")
    click('[data-action="supply:opening"]')
    expect(loc("#supplyBoard")).not_to_contain_text("PK-613")
    page.keyboard.press("/")
    loc("#finder input").fill("WO-4111")
    click("#matches .node")
    expect(loc("#drawer")).to_contain_text("PK-108")
    click('#drawer [data-action="ask:WO-4111"]')
    expect(loc("#conversation")).to_contain_text("PK-108")
    page.keyboard.press("Escape")
    go("performance")
    click("[data-action=score]")
    expect(loc("#drawer")).to_contain_text("Sequence deduction")
    page.keyboard.press("Escape")
    go("tracker")
    expect(loc("#tracking")).to_contain_text("PK-613")
    expect(loc("#tracking")).to_contain_text("180 minutes outstanding")
    click(".ask")
    click('[data-action="query:Shift progress"]')
    expect(loc("#conversation")).to_contain_text("31 confirmed")
    loc("#ask input").fill("Which SOI is impacted by PN-8613?")
    loc("#ask input").press("Enter")
    expect(loc("#conversation")).to_contain_text("SOI WO-4186")
    page.keyboard.press("Escape")
    click('[data-action="intervene:WO-4186"]')
    expect(loc("#route")).to_contain_text("Supply chain")
    expect(loc("#report textarea")).to_have_value(
        re.compile(".*Line 0205.*SOI WO-4186.*")
    )
    click("#report button")
    expect(loc(".entry p")).to_contain_text("PK-613")
    page.keyboard.press("Escape")
    loc("#scrub").focus()
    page.keyboard.press("Home")
    expect(loc("#tracking .metric .value").nth(1)).to_have_text("0")
    click("#play")
    expect(loc("#when")).not_to_have_text("06:00 UTC")
    click("#play")
    loc("#scrub").focus()
    page.keyboard.press("End")
    expect(loc("#tracking .metric .value").nth(1)).to_have_text("44")
    click('.title a[href*="shift=second"]')
    expect(loc(".closed")).to_contain_text("45 of 52 completed")
    click(".closed button")
    expect(loc("#drawer")).to_contain_text("3,870 / 4,500")
    loc('[data-select="Delta status"]').select_option("Still open")
    expect(loc(".deltaRow")).to_have_count(7)
    loc("#deltaSearch").fill("WO-4186")
    expect(loc(".deltaRow")).to_have_count(1)
    expect(loc(".deltaRow")).to_contain_text("Drew Park")
    with page.expect_download() as dl:
        click("[data-action=deltaexport]")
    with dl.value.path().open() as f:
        (entry,) = csv.DictReader(f)
    assert (entry["SOI"], entry["Line number"], entry["Outcome"]) == (
        "WO-4186",
        "0205",
        "Still open",
    )
    assert entry["Crew"] == "Drew Park" and len(entry["Plan ID"]) == 64
    assert entry["BEMSID"] == "SIM-M004"
    assert entry["Superintendent position"] == "Position A"
    assert entry["MBU"] == "Assembly"
    assert entry["Credit date"] == "2031-03-18" and entry["Shift"] == "1"
    page.keyboard.press("Escape")
    click('#nav a[href="#supply"]')
    expect(loc("main")).to_contain_text("Received")
    expect(loc("main")).to_contain_text("Past ECD")
    expect(loc(".reviewPanel")).to_contain_text("PK-613")
    click('#nav a[href="#engineering"]')
    loc('[data-select="Review status"]').select_option("Carried over")
    expect(loc(".reviewPanel tbody tr")).to_have_count(1)
    expect(loc(".reviewPanel")).to_contain_text("Review the fixture duration")
    click(".reviewPanel td button")
    expect(loc("#drawer")).to_contain_text("Carried over from Mar 18 · 1st shift")
    expect(loc("#drawer")).to_contain_text("+15 min")
    loc("#reply textarea").fill("Checking the standard time")
    click("#reply button")
    expect(loc(".entry").last).to_contain_text("Mar 18 · 2nd shift")
    page.keyboard.press("Escape")
    loc(".shiftpick").select_option("day")
    expect(loc(".reviewPanel")).to_contain_text("Review the fixture duration")
    expect(loc(".reviewPanel")).not_to_contain_text("Checking the standard time")
    click('#nav a[href="#supply"]')
    expect(loc("#main")).to_contain_text("0201")
    go("reference")
    expect(loc("#reference")).to_contain_text("50,000", timeout=15000)
    if os.getenv("FGI_REFERENCE"):
        report = json.loads(
            (Path(os.environ["FGI_REFERENCE"]) / "report.json").read_bytes()
        )
        three_shift = report.get("shift_minutes") == 480
        if report.get("display_check"):
            expect(loc("#readiness")).to_contain_text("Verified all 365 assignments")
            expect(loc("#readiness thead")).to_contain_text("Phone")
            expect(loc("#cycleHealth")).to_contain_text("15/15 within 15 min")
            ordinary = [r for r in report["rows"] if r["ordinary"]]
            for i, key in enumerate(("board_s", "forecast_s")):
                peak = max(r[key] for r in ordinary)
                expect(loc(".clockStats strong").nth(i)).to_have_text(f"{peak:.2f} s")
            expect(loc(".clockStats strong").last).to_have_text("2")
            for i, mode in enumerate(("full", "delta", "reuse")):
                record = next(
                    r
                    for r in report["rows"]
                    if r["scene"] == "initial" and r["mode"] == mode
                )
                for j, key in enumerate(
                    ("pull_s", "file_s", "desktop_s", "board_s", "forecast_s"), 1
                ):
                    expect(
                        loc("#readiness tbody tr").nth(i).locator("td").nth(j)
                    ).to_have_text(f"{record[key]:.3f} s")
        else:
            expect(loc("#readiness")).to_contain_text("File readiness only")
            expect(loc("#cycleHealth")).to_contain_text("Display unmeasured")
            expect(loc(".clockStats")).to_have_count(0)
        if three_shift:
            expect(loc(".evidenceClock")).to_contain_text("Jan 1 · 2nd shift")
            expect(loc(".evidenceClock")).to_contain_text("1,157 jobs per credited day")
            loc('[data-select="Replay cut"]').select_option("quiet")
            expect(loc(".evidenceClock")).to_contain_text(
                "Jan 2 · 3rd shift", timeout=15000
            )
            expect(loc(".evidenceClock")).to_contain_text(
                "Physical start Jan 1 · 22:00"
            )
            loc('[data-select="Replay cut"]').select_option("initial")
            expect(loc(".evidenceClock")).to_contain_text(
                "Jan 1 · 2nd shift", timeout=15000
            )
        loc("#replay input").fill("A00-0020")
        click("#replay button")
        expect(loc("#reference")).to_contain_text("A00-0020")
        expect(loc("#reference")).to_contain_text("P001")
        expect(loc("#reference")).to_contain_text("1 matching job")
        with page.expect_popup(timeout=15000) as other:
            click("#completeBoard")
        full = other.value
        expect(full.locator("tbody tr")).to_have_count(365 if three_shift else 425)
        if three_shift:
            expect(full.locator("body")).to_contain_text("Credited 2031-01-01")
        full.close()
        loc('[data-select="Replay cut"]').select_option("late")
        expect(loc("#reference")).to_contain_text("49,512", timeout=15000)
        click('[data-action="scaledelta:late"]')
        expect(loc("#deltaCount")).to_have_text(
            "365 of 365 assignments" if three_shift else "425 of 425 assignments",
            timeout=15000,
        )
        loc('[data-select="Delta status"]').select_option("Completed")
        expect(loc(".deltaRow")).to_have_count(8)
        expect(loc("#drawer")).to_contain_text(
            "720 / 33,210" if three_shift else "720 / 38,610"
        )
        page.keyboard.press("Escape")
        loc('[data-select="Replay cut"]').select_option("fallback")
        expect(loc("#readiness tbody small")).to_have_count(2, timeout=15000)
        expect(loc("#readiness")).to_contain_text("original timer")
    else:
        expect(loc("#readiness")).to_contain_text("Verified all 365 assignments")
        loc('[data-select="Evidence sample"]').select_option("12-hour control")
        expect(loc("#readiness")).to_contain_text("File readiness only")
        expect(loc("#cycleHealth")).to_contain_text("Display unmeasured")
        expect(loc(".clockStats")).to_have_count(0)
        expect(loc("#reference")).to_contain_text("6,040,740")
        loc('[data-select="Evidence sample"]').select_option("Three shifts")
        expect(loc("#reference")).to_contain_text("4,828,185")
        expect(loc("#cycleHealth")).to_contain_text("15/15 within 15 min")
    for w in [1440, 1024, 768, 428, 390, 360, 320]:
        page.set_viewport_size({"width": w, "height": 870})
        for view in [
            "overview",
            "dispatch",
            "tracker",
            "mechanics",
            "priorities",
            "mechanic",
            "fleet",
            "economics",
            "customer",
            "quality",
            "inspections",
            "supply",
            "support",
            "engineering",
            "performance",
            "sources",
            "reference",
            "jobs",
        ]:
            go(view)
            if view == "economics":
                expect(loc("#evBoard")).to_be_visible()
                expect(loc("button.evPlane")).to_have_count(30)
            if view == "tracker":
                expect(loc("#tracking")).to_contain_text("Confirmed")
            if view == "performance":
                expect(loc("#performanceResults .closed")).to_be_visible()
            if view == "priorities":
                expect(loc(".priorityCard").first).to_be_visible()
            if view == "reference":
                expect(loc("#readiness")).to_be_visible(timeout=15000)
                assert loc("#readiness .tablewrap").evaluate(
                    "n => n.scrollWidth <= n.clientWidth + 1"
                ), ("Readiness overflow", w)
            if view == "inspections":
                expect(loc("#ciOptions button")).to_have_count(9)
                expect(loc("#ciWritten")).to_be_visible()
            if view == "mechanics":
                expect(loc("#mechanicRows tbody tr")).to_have_count(24)
            if view == "sources":
                links = loc(".sourceGuides a, .sourceLinks a")
                expect(links).to_have_count(5)
                expect(loc("#main")).to_contain_text("local service share feedback")
                assert links.evaluate_all(
                    """nodes => nodes.every(node => {
                        const r = node.getBoundingClientRect()
                        return r.left >= 0 && r.right <= innerWidth && r.height >= 37 &&
                            node.scrollWidth <= node.clientWidth + 1
                    })"""
                ), ("Data source links", w)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                w,
                view,
            )
            expect(loc("h1")).to_be_visible()
    go("overview")
    click(".mobile")
    click('#nav a[href="#dispatch"]')
    expect(loc("h1")).to_have_text("Lead dispatch")
    requests = []
    page.on("request", lambda r: requests.append(r.url) if "/api/" in r.url else None)
    page.goto(url + "customer")
    expect(loc("h1")).to_have_text("Customer lookahead")
    assert requests == [url + "api/v1/customer"], requests
    assert "u/h" not in loc("body").inner_text()
    assert not errors, errors
    print(
        "PASS • 18 views × 7 widths, handoff, report + reply, export, search, chat, score, customer isolation"
    )


if __name__ == "__main__":
    with (
        TemporaryDirectory() as tmp,
        serve(
            "127.0.0.1", 0, Path(tmp) / "test.db", os.getenv("FGI_REFERENCE")
        ) as server,
        sync_playwright() as pw,
    ):
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            chromium = os.getenv("CHROMIUM", "/usr/bin/chromium")
            b = pw.chromium.launch(executable_path=chromium)
            if os.getenv("FGI_SCREENSHOTS"):
                capture_views(
                    b,
                    f"http://127.0.0.1:{server.server_port}/",
                    Path(os.environ["FGI_SCREENSHOTS"]),
                )
            exercise(b, f"http://127.0.0.1:{server.server_port}/")
            b.close()
        finally:
            server.shutdown()
