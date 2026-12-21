"""Browser acceptance for the ECD-based plan with mobile and desktop interaction."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

import forward_release
from workspace import serve


def exercise(browser, engine, width, url):
    model = forward_release.replay()
    mobile = width < 681
    # The user's browser timezone must not move a physical Eastern cutoff or
    # turn a date-only part estimate into the day before.
    page = browser.new_page(
        viewport=dict(width=width, height=844 if mobile else 1000),
        has_touch=mobile,
        is_mobile=mobile and engine != "firefox",
        timezone_id="Asia/Tokyo",
    )
    page.set_default_timeout(30000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "response",
        lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None,
    )
    loc = page.locator

    def fit():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
            width,
            page.url,
        )
        wide = page.evaluate("""()=>[...document.querySelectorAll('#top,.fpSnapshot,.evViews,.fpMetric,.fpDates,.fpSignal,.fpCard,.evPanel,.evFilters,.evDetail,dialog[open],#evList .tablewrap,#evRows .tablewrap,#evIntervention,.evTotals,.evEdge,.fpHistory,.fpHold,#fpLinked,.fpLinkedRow,#frCriteria')]
            .filter(n=>n.clientWidth && n.scrollWidth>n.clientWidth+1)
            .map(n=>[n.className,n.id,n.scrollWidth,n.clientWidth])""")
        assert not wide, (width, page.url, wide)
        assert not errors, errors

    def capture(label, anchor=None):
        if engine != "chromium" or not os.getenv("SCREENSHOTS"):
            return
        home = Path(os.environ["SCREENSHOTS"])
        home.mkdir(parents=True, exist_ok=True)
        if anchor:
            loc(anchor).evaluate("el=>el.scrollIntoView({block:'start'})")
        else:
            page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path=home / f"outlook-{label}-{width}.png")

    def click(selector):
        target = loc(selector).first
        target.tap() if mobile else target.click()

    def tab(view):
        where = (
            "#dock"
            if width <= 700 and view in ("tracker", "work", "results")
            else ".evViews"
        )
        click(f'{where} [data-action="econ:{view}"]')
        expect(loc("#ev")).to_have_attribute("data-view", view)

    def shift(scene):
        loc("#evCut").select_option(scene)
        expect(loc(".evFoot")).to_contain_text(
            model.row(scene)["plan_id"][:12], timeout=30000
        )
        expect(loc("#evCut")).to_have_value(scene)
        fit()

    busy = model.summary("busy")
    tag = '[data-impact="SIM-LONG"]'
    valve = loc(tag)
    try:
        page.goto(url + "/?shift=night&cut=busy#outlook")
        expect(loc(".evFoot")).to_contain_text(busy["plan_id"][:12], timeout=30000)
        expect(loc(".fpPrice strong")).to_contain_text(f"{busy['penalty']:,}")
        expect(loc("#fpSignal")).to_contain_text("3-week cap")
        expect(loc("#fpSignal")).to_contain_text("2031-02-12")
        expect(loc("#fpSignal")).to_contain_text("Jan 23, 06:00 ET")
        expect(loc("button.evPlane")).to_have_count(30)
        fit()
        capture("fleet")
        click("#fpSignal button")
        expect(valve).to_contain_text("3-week cap")
        expect(valve).to_contain_text("Line 0029")
        expect(valve).to_contain_text("A29-0141")
        expect(valve).to_contain_text("2031-02-12")
        expect(valve.locator(".fpChosen")).to_contain_text("Jan 23, 06:00 ET")
        expect(loc(".fpGuide")).to_contain_text("Eastern midnight")
        risk = next(p["risk"] for p in busy["availability"]["parts"] if p["capped"])
        if risk["booking_gap_minutes"]:
            expect(valve.locator(".fpGap")).to_contain_text("Delivery needed")
        if risk["minimum_aircraft_penalty_increase"]:
            expect(valve.locator(".fpGap")).to_contain_text(
                f"{risk['minimum_aircraft_penalty_increase']:,} extra units"
            )
        expect(loc(".fpHolds")).to_contain_text("open review")
        fit()
        capture("parts")
        click(".fpGuide .info")
        expect(loc("#tip")).to_contain_text("three calendar weeks")
        page.keyboard.press("Escape")
        click(tag + " .fpRelated")
        linked = loc("#fpLinked")
        n = next(
            p["successors"] + 1
            for p in busy["availability"]["parts"]
            if p["impact"] == "SIM-LONG"
        )
        expect(linked).to_contain_text(
            f"{n} of {n} waiting on this part", timeout=40000
        )
        expect(linked).to_contain_text("2031-02-12")
        expect(linked).to_contain_text("Jan 23, 06:00 ET")
        expect(linked).to_contain_text("Also waiting on A29 · open review")
        expect(linked.locator(".fpLinkedRow")).to_have_count(min(n, 50))
        fit()
        capture("linked")
        click(".fpLinkedRow .plain")
        expect(loc("#evNetwork")).to_contain_text("Conditional forecast")
        click("#evLinkedBack")
        expect(linked).to_contain_text("SIM-LONG")
        click('[aria-label="Close panel"]')
        click(tag + " footer .btn")
        expect(loc("#evNetwork")).to_contain_text("Conditional forecast", timeout=40000)
        expect(loc("#evNetwork")).to_contain_text("2031-02-12")
        expect(loc("#evNetwork")).to_contain_text("Jan 23, 06:00 ET")
        expect(loc("#evNetwork")).to_contain_text("open review")
        fit()
        click('[aria-label="Close panel"]')
        click('.fpSub [data-action="econ:pending"]')
        expect(loc("#evList tbody tr")).to_have_count(50, timeout=30000)
        expect(loc(".evPage").first).to_contain_text(
            f"of {busy['availability']['conditional_sois']:,}"
        )
        loc("#fleetFilter input").fill("SIM-VALVE")
        click("#fleetFilter [type=submit]")
        expect(loc("#evList tbody tr")).to_have_count(1)
        expect(loc("#evList tbody tr")).to_contain_text("Conditional")
        expect(loc("#evList tbody tr")).to_contain_text("Line 0029")
        loc("#fleetFilter input").fill("A13-0142")
        click("#fleetFilter [type=submit]")
        expect(loc("#evList tbody tr")).to_contain_text("A13-0142")
        click('#evList [data-action="econ:trace-A13-0142"]')
        expect(loc("#evNetwork")).to_contain_text("SIM-PART")
        expect(loc("#evNetwork")).to_contain_text("A13-0141")
        fit()
        click('[aria-label="Close panel"]')
        tab("tracker")
        expect(loc("#evClosedScore")).to_have_text("—", timeout=30000)
        loc("#evUnit").select_option("superintendent:Position 1")
        expect(loc("#evTracker .evSection")).to_contain_text(
            f"Position 1 · {busy['next_shift']} frozen SOIs"
        )
        loc("#evUnit").select_option("mbu:Assembly")
        expected_crew = forward_release.get(
            "outlook/tracker",
            dict(scene="busy", level="mbu", unit="Assembly", elapsed=465),
        )
        expect(loc("#evTracker .evSection")).to_contain_text(
            f"Assembly · {expected_crew['planned']} frozen SOIs"
        )
        loc("#evMoment").select_option("465")
        expect(loc(".fpLive")).to_contain_text("plan unchanged")
        expect(loc("#evTracker")).to_contain_text(
            f"{expected_crew['to_review']} to review"
        )
        expect(loc(".evFoot")).to_contain_text(busy["plan_id"][:12])
        click("#evReview")
        first = next(row for row in expected_crew["items"] if row["review_order"] == 1)
        expect(loc("#evIntervention button")).to_have_text(first["soi"])
        expect(loc("#evRows tbody tr").first).to_contain_text(first["soi"])
        expect(loc("#evRows tbody tr").first).to_contain_text("Review 1")
        if first["delay_480"] is not None:
            expect(loc("#evIntervention")).to_contain_text(
                f"{first['delay_480']:,} units"
            )
        click("#evIntervention summary")
        expect(loc("#evIntervention details")).to_contain_text(
            "cannot be added across jobs"
        )
        fit()
        capture("intervene", "#evRows")
        click("#evIntervention summary")
        click("#evIntervention button")
        expect(loc("#evNetwork")).to_contain_text(first["soi"])
        click('[aria-label="Close panel"]')
        loc("#evLook").fill(first["bemsids"][0])
        assert first["bemsids"][0] not in page.url
        page.reload()
        expect(loc("#evUnit")).to_have_value("mbu:Assembly", timeout=30000)
        expect(loc("#evMoment")).to_have_value("465")
        expect(loc("#evStatus")).to_have_value("review")
        expect(loc("#evLook")).to_have_value("")
        expect(loc("#evIntervention button")).to_have_text(first["soi"])
        expect(loc("#evClosedScore")).to_have_text("—")
        capture("tracker")
        fit()
        loc("#evUnit").select_option("team:qa")
        expect(loc("#evTracker .evSection")).to_contain_text("Team · Quality")
        expect(loc("#evRows tbody tr").first).to_contain_text("qa")
        loc("#evUnit").select_option("fgi:")
        expect(loc("#evTracker .evSection")).to_contain_text("All FGI")
        loc("#evMoment").select_option("479")
        expect(loc(".fpLive")).to_contain_text("plan unchanged")
        expect(loc(".fpLive")).to_contain_text("2031-01-10")
        expect(loc(".fpLive")).to_contain_text("Jan 23, 06:00 ET")
        expect(loc(".evFoot")).to_contain_text(busy["plan_id"][:12])
        fit()
        loc("#evMoment").select_option("480")
        expected = model.row("late")["closure"]
        expect(loc("#evClosedScore")).to_have_text(f"{expected['score']:.1f}")
        expect(loc(".evFoot")).to_contain_text(busy["plan_id"][:12])
        with page.context.expect_page() as pending:
            click("#evBoard")
        lead = pending.value
        lead.wait_for_selector("tbody tr[data-index]")
        expect(lead.locator("tbody tr")).to_have_count(
            busy["next_shift"] + busy["appointments"]
        )
        expect(lead.locator(".context")).to_contain_text(
            "3-week cap used Jan 23, 2031 06:00 EST"
        )
        expect(lead.locator(".context")).to_contain_text("2031-02-12")
        assert "A29-0141" not in lead.locator("tbody").first.inner_text()
        lead.locator("#clock").click()
        expect(lead.locator("tbody tr").first).to_contain_text("EST")
        assert lead.evaluate("document.documentElement.scrollWidth<=innerWidth")
        lead.close()
        click("#evAsk")
        click('[data-action="query:Which ECD was capped?"]')
        expect(loc("#conversation")).to_contain_text(
            "2031-01-23 06:00 ET", timeout=15000
        )
        expect(loc("#conversation")).to_contain_text("2031-02-12")
        click('[data-action="query:Which jobs depend on the valve?"]')
        expect(loc("#conversation")).to_contain_text(
            "linked SOIs wait on SIM-LONG", timeout=30000
        )
        expect(loc("#conversation")).to_contain_text("A29 · open review")
        expect(
            loc("#conversation [data-action='econ:trace-A29-0142']").first
        ).to_be_visible()
        click('[aria-label="Close panel"]')
        tab("parts")
        shift("late")
        expect(loc(".evWarn")).to_contain_text("Total unknown")
        expect(valve.locator(".fpChosen")).to_contain_text("Jan 10, 00:00 ET")
        expect(loc('[data-impact="SIM-IMPACT"]')).to_contain_text("Overdue ECD")
        click(tag + " summary")
        expect(valve.locator(".fpHistory")).to_contain_text("3-week cap")
        expect(valve.locator(".fpHistory")).to_contain_text("2031-02-12")
        fit()
        capture("revision")
        shift("removal")
        expect(valve).to_contain_text("In hand")
        expect(valve.locator(".fpChosen")).to_contain_text("Jan 2, 21:30 ET")
        expect(loc(".fpHolds")).to_have_count(0)
        click(tag + " .fpRelated")
        expect(loc("#fpLinked")).to_contain_text(
            f"0 of {n} waiting on this part", timeout=40000
        )
        expect(loc("#fpLinked")).to_contain_text("Arrived Jan 2, 21:30 ET")
        fit()
        click('[aria-label="Close panel"]')
        expect(loc(".evWarn")).to_have_count(0)
        if mobile:
            click('#dock [data-action="econ:results"]')
        else:
            tab("results")
        expect(loc("#frGrade")).to_be_visible(timeout=20000)
        assert all(
            "#outlook" in a or "/outlook/board" in a
            for a in loc("#frHistory a").evaluate_all("nodes=>nodes.map(n=>n.href)")
        )
        loc('#frCriteria [name="scope"]').select_option("mbu:Assembly")
        expect(loc("#frScope")).to_contain_text("Assembly")
        click(".frLinks a")
        expect(loc("#evUnit")).to_have_value("mbu:Assembly", timeout=30000)
        expect(loc("#evMoment")).to_have_value("480")
        expect(loc("#evTracker")).to_contain_text("Adjacent snapshot")
        at_close = forward_release.get(
            "outlook/tracker",
            dict(scene="late", level="mbu", unit="Assembly", elapsed=480),
        )
        expect(loc("#evClosedScore")).to_have_text(f"{at_close['score']:.1f}")
        expect(loc(".evFoot")).to_contain_text(at_close["plan_id"][:12])
        fit()
        shift("quiet")
        tab("planes")
        expect(loc(".evHeading")).to_contain_text("Jan 1, 22:00")
        expect(loc(".evHeading")).to_contain_text("Credited Jan 2")
        expect(loc("#evScope")).to_have_value("mbu:Assembly")
        expect(loc(".evScopeTitle")).to_contain_text("Assembly")
        loc("#evScope").select_option("fgi:")
        loc("#evAircraftFilter").select_option("outside")
        expect(loc("button.evPlane")).to_have_count(2)
        tab("parts")
        expect(loc(".fpParts")).to_contain_text("No part impacts")
        fit()
        print(
            "PASS",
            engine,
            width,
            "cap, correction, arrival, dependent jobs, tracker, closure and board",
            flush=True,
        )
    except Exception:
        capture("failure")
        print("ERROR", page.url, errors, flush=True)
        raise
    finally:
        page.close()


def check():
    with (
        TemporaryDirectory() as tmp,
        serve("127.0.0.1", 0, Path(tmp) / "test.db") as server,
        sync_playwright() as pw,
    ):
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            for name in os.getenv("ENGINES", "chromium").split(","):
                options = {}
                if name == "chromium" or os.getenv(name.upper()):
                    options["executable_path"] = os.getenv(
                        name.upper(), "/usr/bin/chromium"
                    )
                browser = getattr(pw, name).launch(**options)
                for width in map(
                    int, os.getenv("WIDTHS", "1440,768,390,320").split(",")
                ):
                    exercise(
                        browser, name, width, f"http://127.0.0.1:{server.server_port}"
                    )
                browser.close()
        finally:
            server.shutdown()


if __name__ == "__main__":
    check()
