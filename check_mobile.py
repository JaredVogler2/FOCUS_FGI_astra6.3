"""Optional phone-browser checks on isolated synthetic cutoffs and a temporary journal."""

import csv
import re
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from workspace import serve


def mobile(browser, url, engine, width):
    page = browser.new_page(
        viewport={"width": width, "height": 740},
        device_scale_factor=2,
        is_mobile=engine != "firefox",
        has_touch=True,
        # A user's phone time zone cannot change the credited site day.
        timezone_id="America/Los_Angeles",
    )
    page.set_default_timeout(6500)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    loc = page.locator

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
            page.url
        )
        assert page.evaluate("innerWidth") == width
        assert page.evaluate(
            """() => [...document.querySelectorAll('dialog[open], .panel, .priorityCard')]
                .every(n=>n.scrollWidth<=n.clientWidth+1)"""
        ), page.url

    def tap(selector):
        loc(selector).first.tap()

    def select(key, value):
        loc(f'[data-manage="{key}"]').select_option(value)

    def view(name):
        tap(f'#dock a[href="#{name}"]')
        expect(loc('#dock [aria-current="page"]')).to_have_attribute("href", "#" + name)

    def close():
        tap('#drawer [data-action="close"]')
        expect(loc("#drawer")).to_be_hidden()

    page.goto(url)
    expect(loc("h1")).to_have_text("Shift overview")
    expect(loc("#overviewPulse")).to_contain_text("31/33")
    select("organization", "mbu|Assembly")
    expect(loc("#overviewPulse")).to_contain_text("MBU · Assembly")
    expect(loc("#overviewBody .value").nth(1)).to_have_text("30")
    expect(loc("#overviewBody .value").nth(2)).to_have_text("10")
    expect(loc("#overviewBody .value").nth(3)).to_have_text("3")
    fits()
    tap('.overviewActions a[href="#dispatch"]')
    expect(loc('[data-manage="organization"]')).to_have_value("mbu|Assembly")
    expect(loc(".toolbar .count").first).to_have_text("30")
    fits()
    view("overview")
    select("organization", "fgi|")
    expect(loc("#overviewPulse")).to_contain_text("31/33")
    fits()
    view("priorities")
    expect(loc(".priorityCard")).to_have_count(12)
    select("priorityStatus", "If missed")
    expect(loc(".priorityCard").first).to_contain_text("WO-4126")
    expect(loc('[data-action="miss:WO-4120"]')).to_have_count(0)
    tap('[data-action="miss:WO-4126"]')
    expect(loc("#missRead")).to_contain_text("AC-202 · +1,155 units")
    expect(loc("#missRead")).to_contain_text("+165 minutes")
    expect(loc("#missRead")).to_contain_text("Fleet penalty change")
    expect(loc("#missRead")).to_contain_text("Unknown")
    fits()
    close()
    select("priorityStatus", "Open priorities")
    select("organization", "superintendent|Position A")
    select("priorityStatus", "Needs attention")
    loc("#prioritySearch").fill("SIM-M004")
    expect(loc("#priorities")).to_contain_text("WO-4186")
    fits()
    tap('[data-action="intervene:WO-4186"]')
    expect(loc("#route")).to_contain_text("Supply chain")
    expect(loc("#report textarea")).to_have_value(re.compile(".*PN-8613.*"))
    fits()
    close()
    view("tracker")
    expect(loc('[data-manage="organization"]')).to_have_value(
        "superintendent|Position A"
    )
    expect(loc("#tracking .paceTeam")).to_have_count(1)
    expect(loc("#tracking .paceTeam")).to_contain_text("Structures")
    loc('[data-select="Tracker crew"]').select_option("Drew Park")
    expect(loc('#tracking tr[data-job="WO-4186"]')).to_be_visible()
    fits()
    select("organization", "fgi|")
    expect(loc("#tracking .paceTeam")).to_have_count(4)
    expect(loc("#tracking")).to_contain_text("180 minutes outstanding")
    tap("#dock [data-action=menu]")
    tap('#nav a[href="#mechanics"]')
    loc("#mechanicSearch").fill("SIM-M004")
    expect(loc("#mechanicRows tr:has(td)")).to_have_count(1)
    tap('[data-action="worker:SIM-M004"]')
    expect(loc("#drawer")).to_contain_text("Drew Park")
    fits()
    tap('#drawer [data-action="labor:SIM-M004|WO-4120"]')
    expect(loc("#drawer")).to_contain_text("6 touches")
    expect(loc("#drawer tbody tr")).to_have_count(6)
    fits()
    close()
    loc("#mechanicSearch").fill("SIM-M028")
    expect(loc("#mechanicRows")).to_contain_text("No matching records")
    select("rosterShift", "all")
    tap('[data-action="worker:SIM-M028"]')
    expect(loc("#drawer")).to_contain_text("2nd · Off shift")
    tap('#drawer [data-action="labor:SIM-M028|WO-4120"]')
    expect(loc("#drawer")).to_contain_text("9 touches")
    expect(loc("#drawer tbody tr")).to_have_count(9)
    fits()
    close()
    view("performance")
    expect(loc(".closed")).to_contain_text("25 of 28")
    tap('[data-action="period:day"]')
    expect(loc(".incomplete")).to_contain_text("1 of 3 shifts closed")
    tap('[data-action="period:shift"]')
    loc(".shiftpick").select_option("second")
    expect(loc(".closed")).to_contain_text("45 of 52")
    select("organization", "team|Systems")
    expect(loc(".gauge strong")).to_have_text("80.0")
    tap(".closed button")
    expect(loc("#drawer")).to_contain_text("Systems")
    assert all("Systems" in s for s in loc(".deltaRow").all_inner_texts())
    fits()
    close()
    loc(".shiftpick").select_option("night")
    expect(loc(".closed")).to_contain_text("10 of 11")
    expect(loc('[data-manage="organization"]')).to_have_value("team|Systems")
    expect(loc(".closed")).to_contain_text("Team · Systems")
    select("organization", "fgi|")
    expect(loc(".closed")).to_contain_text("39 of 45")
    view("tracker")
    expect(loc(".title")).to_contain_text("Mar 19 · 3rd shift")
    expect(loc(".title")).to_contain_text("Starts Mar 18 (prior day)")
    expect(loc("#when")).to_have_text("04:00 UTC")
    fits()
    tap('.title a[href*="shift=following"]')
    expect(loc(".closed")).to_contain_text("21 of 28")
    expect(loc(".closed")).to_contain_text("Physical start Mar 18 · 22:00")
    expect(loc(".closed")).to_contain_text("Mar 19 · 3rd shift")
    expect(loc(".gauge strong")).to_have_text("77.4")
    tap('[data-action="period:day"]')
    loc('[data-manage="date"]').fill("2031-03-18")
    expect(loc(".closed")).to_contain_text("109 of 125")
    expect(loc(".gauge strong")).to_have_text("86.7")
    expect(loc("#selectedCloses tbody tr")).to_have_count(3)
    assert "date=2031-03-18" in page.url
    page.reload()
    expect(loc(".closed")).to_contain_text("109 of 125")
    expect(loc("#selectedCloses tbody tr")).to_have_count(3)
    fits()
    with page.expect_download() as dl:
        tap("[data-action=periodexport]")
    with dl.value.path().open() as f:
        rows = list(csv.DictReader(f))
    assert [(r["Credit date"], r["Shift"]) for r in rows] == [
        ("2031-03-18", "3"),
        ("2031-03-18", "1"),
        ("2031-03-18", "2"),
    ]
    assert all(r["Shifts closed"] == r["Shifts in selection"] == "3" for r in rows)
    assert rows[0]["Actual opening UTC"].startswith("2031-03-17T22:00")
    assert sum(int(r["Earned min"]) for r in rows) == 9405
    assert len({r["Plan ID"] for r in rows}) == 3
    select("organization", "mbu|Assembly")
    select("group", "superintendent")
    expect(loc("#performanceResults")).to_contain_text("Position A")
    expect(loc("#performanceResults")).to_contain_text("Position B")
    expect(loc("#performanceResults")).not_to_contain_text("Position C")
    select("organization", "superintendent|Position C")
    select("group", "team")
    expect(loc("#performanceResults")).to_contain_text("Interiors")
    expect(loc("#performanceResults")).to_contain_text("Quality")
    expect(loc("#performanceResults")).not_to_contain_text("Systems")
    fits()
    select("organization", "fgi|")
    select("duty", "3")
    expect(loc(".closed")).to_contain_text("25 of 28")
    tap('[data-action="period:range"]')
    loc('[data-manage="start"]').fill("2031-03-17")
    loc('[data-manage="end"]').fill("2031-03-18")
    expect(loc("#selectedCloses tbody tr")).to_have_count(2)
    select("duty", "all")
    expect(loc("#selectedCloses tbody tr")).to_have_count(6)
    fits()
    tap('[data-action="period:day"]')
    loc('[data-manage="date"]').fill("2031-03-20")
    expect(loc("#performanceResults")).to_contain_text("No closed shift")
    expect(loc(".gauge")).to_have_count(0)
    for day, expected, score in [
        ("2031-03-17", "Sunday 22:00 → Monday credit", "75.0"),
        ("2031-03-13", "Wednesday 22:00 → Thursday credit", "78.6"),
    ]:
        page.goto(url + "?period=day&date=" + day + "&duty=3#performance")
        expect(loc(".closed")).to_contain_text(expected)
        expect(loc("#selectedCloses tbody tr")).to_have_count(1)
        expect(loc("#selectedCloses")).to_contain_text(expected)
        expect(loc(".gauge strong")).to_have_text(score)
        fits()
    page.goto(url + "?shift=night&elapsed=0#tracker")
    expect(loc("#when")).to_have_text("22:00 UTC")
    expect(loc(".title")).to_contain_text("Tuesday 22:00 → Wednesday credit")
    expect(loc("#tracking")).to_contain_text("Confirmed")
    page.reload()
    expect(loc("#scrub")).to_have_value("0")
    fits()
    page.goto(url + "?work=impact&elapsed=0#priorities")
    expect(loc('[data-manage="priorityStatus"]')).to_have_value("If missed")
    tap('[data-action="miss:WO-4100"]')
    expect(loc("#drawer")).to_contain_text("protected commitment")
    fits()
    close()
    tap('[data-action="miss:WO-4120"]')
    expect(loc("#drawer")).to_contain_text("+3,360 units")
    fits()
    close()
    page.goto(url + "#reference")
    expect(loc("#cycleHealth")).to_contain_text("15/15 within 15 min")
    expect(loc("#readiness")).to_contain_text("Initial build")
    tap(".clockHelp summary")
    expect(loc(".clockHelp p")).to_be_visible()
    fits()
    loc('[data-select="Replay cut"]').select_option("fallback")
    expect(loc("#readiness tbody small")).to_have_count(2)
    expect(loc("#readiness")).to_contain_text("Ordinary cycle")
    expect(loc('#readiness td[data-stage="Phone"]')).to_have_count(3)
    assert loc("#readiness td[data-stage]").evaluate_all(
        """cells=>cells.every(cell=>{
            const range=document.createRange();
            range.selectNodeContents(cell);
            const value=range.getBoundingClientRect();
            const box=cell.getBoundingClientRect();
            const before=getComputedStyle(cell,"::before");
            // Firefox returns the attr() token while WebKit and Chromium resolve it.
            const text=before.content==="attr(data-stage)"
                ? cell.getAttribute("data-stage") : before.content.replace(/^"|"$/g,"");
            const expected=cell.closest("table").tHead.rows[0].cells[cell.cellIndex].textContent;
            return cell.scrollWidth<=cell.clientWidth+1 && range.getClientRects().length===1
                && text===expected && text===cell.dataset.stage && text.length>0
                && before.display==="block" && before.visibility==="visible"
                && Number(before.opacity)===1 && parseFloat(before.fontSize)>=12
                && value.top>=box.top+parseFloat(before.lineHeight)-1
                && value.left>=box.left-1 && value.right<=box.right+1
                && value.bottom<=box.bottom+1 && value.height>0;
        })"""
    ), "Missing stage label or truncated or split value"
    assert loc("#readiness .tablewrap").evaluate(
        "n => n.scrollWidth <= n.clientWidth + 1"
    )
    fits()
    loc('[data-select="Evidence sample"]').select_option("12-hour control")
    expect(loc("#cycleHealth")).to_contain_text("Display unmeasured")
    expect(loc(".clockStats")).to_have_count(0)
    fits()
    assert not errors, errors
    page.close()
    print(
        f"PASS {engine} {width}px • touch navigation, urgency, crew, third shift, date and organization filters, export",
        flush=True,
    )


if __name__ == "__main__":
    with (
        TemporaryDirectory() as tmp,
        serve("127.0.0.1", 0, Path(tmp) / "test.db") as server,
        sync_playwright() as pw,
    ):
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            for name in os.getenv("ENGINES", "chromium").split(","):
                args = (
                    {"executable_path": os.getenv("CHROMIUM", "/usr/bin/chromium")}
                    if name == "chromium"
                    else {}
                )
                if os.getenv(name.upper()):
                    args["executable_path"] = os.getenv(name.upper())
                browser = getattr(pw, name).launch(**args)
                for w in (390, 320):
                    mobile(browser, f"http://127.0.0.1:{server.server_port}/", name, w)
                browser.close()
        finally:
            server.shutdown()
