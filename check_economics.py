"""Exercise the public replay against actual frozen evidence on phones and desktops."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from fleet_release import replay
from workspace import serve


def exercise(browser, engine, width, url):
    model = replay()
    mobile = width < 681
    page = browser.new_page(
        viewport=dict(width=width, height=844 if mobile else 1000),
        has_touch=mobile,
        is_mobile=mobile and engine != "firefox",
        timezone_id="America/Los_Angeles",
    )
    errors = []
    page.set_default_timeout(12000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "response",
        lambda r: errors.append((r.url, r.status)) if r.status >= 400 else None,
    )
    loc = page.locator

    def fit():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
            page.url
        )
        clipped = page.evaluate("""()=>[...document.querySelectorAll('.evPanel,.evTile,.evHeadline,.evDelta,.evViews,dialog[open],#evList .tablewrap,.evFilters,#evRows .tablewrap,.evTotals,.evTrackNote,.evEdge')]
            .filter(n=>n.clientWidth && n.scrollWidth>n.clientWidth+1)
            .map(n=>[n.className,n.id,n.scrollWidth,n.clientWidth])""")
        assert not clipped, (width, page.url, clipped)
        assert not errors, errors

    def capture(cut):
        if engine == "chromium" and os.getenv("SCREENSHOTS"):
            root = Path(os.environ["SCREENSHOTS"])
            root.mkdir(exist_ok=True, parents=True)
            page.screenshot(path=root / f"fleet-{cut}-{width}.png")

    def click(selector):
        target = loc(selector).first
        target.tap() if mobile else target.click()

    def action(key):
        click(f'[data-action="econ:{key}"]')

    def verify(scene):
        d = model.summary(scene)
        expect(loc(".evFoot")).to_contain_text(d["plan_id"][:12])
        expect(loc(".evNumber")).to_contain_text(f"{d['subtotal']:,}")
        expect(loc("#evCut")).to_have_value(scene)
        expect(loc(".evBar")).to_have_count(6)
        for i, r in enumerate(d["comparison"]):
            expect(loc(".evBar b").nth(i)).to_have_text(f"{r['subtotal']:,}")
        assert loc(".evWarn").count() == int(d["penalty"] is None)
        expect(loc("button.evPlane")).to_have_count(30)
        fit()
        return d

    try:
        page.goto(url + "/?shift=night&cut=removal#economics")
        record = verify("removal")
        assert not loc(".shiftpick").count()
        capture("decision")
        prior = next(
            item for item in record["comparison"] if item["method"] == "search"
        )
        loc("#evReference").select_option("search")
        expect(loc(".evFoot")).to_contain_text(record["plan_id"][:12])
        expect(loc(".evNumber")).to_contain_text(f"{record['subtotal']:,}")
        expect(loc(".evNote")).to_contain_text("bounded search")
        loc("#evAircraftFilter").select_option("lower")
        fewer = [
            a
            for a in record["aircraft"]
            if a["penalty"] < a["alternatives"]["search"]["penalty"]
        ]
        expect(loc("button.evPlane")).to_have_count(len(fewer))
        assert (
            sum(a["alternatives"]["search"]["penalty"] for a in record["aircraft"])
            == prior["subtotal"]
        )
        fit()
        loc("#evReference").select_option("baseline")
        expect(loc(".evHeading")).to_contain_text("Credited Jan 3")
        loc("#evAircraftFilter").select_option("exposure")
        largest = max(r["delay_480"] for r in record["aircraft"])
        expect(loc("button.evPlane .evDelta").first).to_contain_text(f"+{largest:,}")
        expect(loc("#evBody")).to_contain_text("cannot be added")
        fit()
        limited = model.page("removal", focus="critical")
        ac = limited["items"][0]["aircraft"]
        action("inspect-" + ac)
        expect(loc("#drawer")).to_contain_text("If finish slips 8h")
        action("tight-" + ac)
        expect(loc("#evList")).to_contain_text("unprotected")
        expect(loc("#evList tbody tr").first).to_contain_text("min slack")
        expect(loc('#fleetFilter [name="air"]')).to_have_value(ac)
        fit()
        action("reset")
        loc('#fleetFilter [name="status"]').select_option("protected")
        expect(loc("#evList tbody tr")).to_have_count(record["protected"])
        expect(loc("#evList tbody tr").first).to_contain_text("Protected")
        loc('#fleetFilter [name="status"]').select_option("development")
        expect(loc("#evList")).to_contain_text("verified alternative start")
        fit()
        action("planes")
        loc("#evAircraftFilter").select_option("higher")
        positive = [a for a in record["aircraft"] if (a["change"] or 0) > 0]
        expect(loc("button.evPlane")).to_have_count(len(positive))
        assert len(positive) > 0
        action("inspect-" + positive[0]["aircraft"])
        expect(loc("dialog[open]")).to_contain_text("Penalty curve")
        fit()
        click('[aria-label="Close panel"]')
        loc("#evAircraftFilter").select_option("")
        action("inspect-A02")
        expect(loc("#drawer")).to_contain_text("2030-12-29")
        expect(loc("#drawer")).to_contain_text("2031-01-02")
        action("jobs-A02")
        expect(loc("#evList tbody tr")).to_have_count(50, timeout=15000)
        assert set(loc("#evList td:nth-child(2)").all_inner_texts()) == {"A02"}
        fit()
        action("next")
        expect(loc(".evPage").first).to_contain_text("51–100")
        action("previous")
        expect(loc(".evPage").first).to_contain_text("1–50")
        action("committed")
        expect(loc(".evPage").first).to_contain_text(f"of {record['next_shift']}")
        name = model.frozen("removal")["assignments"][0]["bemsids"][0]
        loc("#fleetFilter input").fill(name)
        click("#fleetFilter [type=submit]")
        expect(loc("#evList tbody tr").first).to_contain_text(name)
        click('#evList button[data-action^="econ:crew-"]')
        expect(loc("#drawer")).to_contain_text(name)
        expect(loc("#drawer")).to_contain_text("Training threshold")
        fit()
        click('[aria-label="Close panel"]')
        fit()
        action("tracker")
        expect(loc("#evTracker")).to_contain_text("Provisional", timeout=30000)
        expect(loc("#evClosedScore")).to_have_text("—")
        expect(loc("#evRows tbody tr")).to_have_count(40)
        expect(loc("#evTracker")).to_contain_text(
            "confirmations post at the next cutoff"
        )
        fit()
        click('#evRows [data-step="1"]')
        expect(loc("#evRows .evPage").first).to_contain_text("41–80")
        loc("#evLook").fill(name)
        expect(loc("#evRows tbody tr").first).to_contain_text(name)
        loc("#evLook").fill("")
        loc("#evStatus").select_option("protected")
        expect(loc("#evRows tbody tr")).to_have_count(record["protected"])
        click("#evReview")
        expect(loc("#evStatus")).to_have_value("review")
        click("#evReview")
        loc("#evMoment").select_option("0")
        expect(loc("#evTracker")).to_contain_text("0 to review")
        loc("#evMoment").select_option("480")
        expected = model.row("fallback")["closure"]
        expect(loc("#evClosedScore")).to_have_text(f"{expected['score']:.1f}")
        expect(loc("#evTracker")).to_contain_text("Adjacent snapshot")
        expect(loc(".evFoot")).to_contain_text(record["plan_id"][:12])
        fit()
        loc(".evViews").evaluate("el=>el.scrollIntoView({block:'start'})")
        capture("tracker")
        action("people")
        expect(loc("#evBody")).to_contain_text("150")
        expect(loc(".evTarget")).to_have_count(2)
        fit()
        action("evidence")
        expect(loc("#evBody")).to_contain_text("Previous frozen shift")
        expect(loc("#evBody")).to_contain_text("actual arrival has cleared")
        click("#evBody summary")
        expect(loc("#evBody details").first).to_contain_text("Read all desktop cells")
        expect(loc("#evBody details tbody tr")).to_have_count(8)
        fit()
        click("#evBody details:last-child summary")
        expect(loc("#evBody")).to_contain_text(record["forecast_revision"])
        fit()
        action("help")
        expect(loc("#drawer")).to_contain_text("22:00")
        click('[aria-label="Close panel"]')
        with page.context.expect_page() as pending:
            click("#evBoard")
        lead = pending.value
        lead.wait_for_selector("tbody tr[data-index]")
        expect(lead.locator("tbody tr")).to_have_count(
            record["next_shift"] + record["appointments"]
        )
        assert record["plan_id"][:12] in lead.locator(".lock").inner_text()
        lead.locator("#clock").click()
        expect(lead.locator("tbody tr").first).to_contain_text("EST")
        assert lead.evaluate("document.documentElement.scrollWidth<=innerWidth")
        lead.close()

        loc("#evCut").select_option("quiet")
        verify("quiet")
        expect(loc(".evHeading")).to_contain_text("Jan 1, 22:00")
        expect(loc(".evHeading")).to_contain_text("Credited Jan 2")
        loc("#evAircraftFilter").select_option("outside")
        expect(loc("button.evPlane")).to_have_count(2)
        expect(loc("#evBody")).to_contain_text("A28")
        expect(loc("#evBody")).to_contain_text("A29")

        loc("#evCut").select_option("busy")
        busy = verify("busy")
        expect(loc(".evWarn")).to_contain_text("Fleet total unknown")
        action("inspect-A13")
        expect(loc("#drawer")).to_contain_text("SIM-PART")
        expect(loc("#drawer")).to_contain_text("0013")
        expect(loc("#drawer")).to_contain_text("Blocked until actual arrival")
        fit()
        action("impact")
        expect(loc("#evList tbody tr")).to_have_count(1)
        expect(loc("#evList tbody tr")).to_contain_text("A13-0141")
        action("blocked")
        expect(loc(".evPage").first).to_contain_text(
            f"{sum(busy['blocked'].values()):,}"
        )
        loc("#fleetFilter input").fill("A13-0141")
        click("#fleetFilter [type=submit]")
        expect(loc("#evList tbody tr")).to_have_count(1)
        expect(loc("#evList tbody tr")).to_contain_text("Awaiting arrival")
        expect(loc("#evList tbody tr")).to_contain_text("Line 0013")
        loc("#fleetFilter input").fill("SIM-PART")
        click("#fleetFilter [type=submit]")
        expect(loc("#evList tbody tr")).to_contain_text("SIM-PART")
        expect(loc("#evList tbody tr")).to_contain_text("A13-0141")
        action("trace-A13-0141")
        expect(loc("#evNetwork")).to_contain_text("Awaiting arrival", timeout=30000)
        expect(loc("#evNetwork")).to_contain_text("A13-0142")
        expect(loc("#evNetwork")).to_contain_text("SIM-PART")
        fit()
        capture("network")
        action("trace-A13-0142")
        expect(loc("#drawer h2")).to_have_text("A13-0142")
        expect(loc("#evNetwork")).to_contain_text("A13-0141")
        click("#evTraceBack")
        expect(loc("#drawer h2")).to_have_text("A13-0141")
        click('[aria-label="Close panel"]')
        action("ask")
        click('[data-action="query:How much better?"]')
        expect(loc("#conversation")).to_contain_text("Independent lower bound")
        expect(loc("#conversation")).to_contain_text("Fleet total unknown")
        click('[data-action="query:Closed results"]')
        expect(loc("#conversation")).to_contain_text("Latest closed shift")
        loc("#ask input").fill("What is blocking A13-0141?")
        click("#ask button")
        expect(loc("#conversation")).to_contain_text("A13-0142")
        click('#conversation [data-action="econ:trace-A13-0141"]')
        expect(loc("#evNetwork")).to_contain_text("Awaiting arrival")
        click('[aria-label="Close panel"]')
        fit()
        loc("#evCut").select_option("late")
        verify("late")
        page.evaluate("scrollTo(0,0)")
        capture("unknown")
        action("gaps")
        expect(loc("button.evPlane")).to_have_count(4)
        action("ask")
        loc("#ask input").fill("Explain A26")
        click("#ask button")
        expect(loc("#conversation")).to_contain_text("clock is unconfirmed")
        fit()
        click("#conversation button")
        expect(loc("#drawer")).to_contain_text("Unconfirmed")
        click('[aria-label="Close panel"]')
        page.reload()
        verify("late")
        fit()
        from check_fleet_filters import verify_hierarchy

        verify_hierarchy(page, width, engine, model, url, "economics")
        fit()
        print(
            f"PASS {engine} {width} economic shifts, costs, search, CSP lead board and evidence",
            flush=True,
        )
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
                for width in map(int, os.getenv("WIDTHS", "1440,390,320").split(",")):
                    exercise(
                        browser, name, width, f"http://127.0.0.1:{server.server_port}"
                    )
                browser.close()
        finally:
            server.shutdown()


if __name__ == "__main__":
    check()
