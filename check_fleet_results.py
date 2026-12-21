"""Check closed result identity, coverage, filters and a jump to the original board."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from fleet_release import get
from workspace import serve


def exercise(browser, engine, width, url):
    mobile = width < 681
    page = browser.new_page(
        viewport=dict(width=width, height=844 if mobile else 1000),
        has_touch=mobile,
        is_mobile=mobile and engine != "firefox",
        timezone_id="Asia/Tokyo",
    )
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "response",
        lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None,
    )
    page.on(
        "request",
        lambda r: errors.append((r.method, r.url)) if r.method != "GET" else None,
    )
    page.set_default_timeout(30000)
    loc = page.locator

    def click(selector):
        target = loc(selector).first
        target.tap() if mobile else target.click()

    def fit():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
            width,
            page.url,
        )
        wide = page.evaluate("""()=>[...document.querySelectorAll('#top,.evViews,.evPanel,#frCriteria,.frTitle,.frHeadline,.frFacts,.frLead,.frLinks,.frGuide,.frColumns,article')]
          .filter(n=>n.clientWidth && n.scrollWidth>n.clientWidth+1)
          .map(n=>[n.className,n.id,n.scrollWidth,n.clientWidth])""")
        assert not wide, (width, page.url, wide)
        assert not errors, errors

    def check(**filters):
        raw = get("economics/performance", dict(scene="recovery", **filters))
        data = raw["results"]
        expect(loc("#evResults")).not_to_have_attribute(
            "aria-busy", "true", timeout=30000
        )
        grade = "—" if data["score"] is None else f"{data['score']:.1f}"
        expect(loc("#frGrade")).to_have_text(grade)
        count = data["coverage"]
        expect(loc("#frCoverage")).to_have_text(
            f"{count['closed']} of {count['expected']} {'shift' if count['expected'] == 1 else 'shifts'} closed"
        )
        expect(loc("#frGroups article")).to_have_count(len(data["groups"]))
        expect(loc("#frHistory article")).to_have_count(count["closed"])
        expect(loc(".evFoot")).to_contain_text(raw["plan_id"][:12])
        for i, row in enumerate(t for t in reversed(data["trend"]) if t["selected"]):
            expect(loc("#frHistory article").nth(i)).to_contain_text(
                row["plan_id"][:12]
            )
        if not count["complete"]:
            expect(loc(".frPending")).to_contain_text("A final score needs")
        fit()

    def field(name, value):
        loc(f'#frCriteria [name="{name}"]').select_option(value)
        expect(loc("#evResults")).not_to_have_attribute(
            "aria-busy", "true", timeout=20000
        )
        expect(loc(f'#frCriteria [name="{name}"]')).to_have_value(value)

    def capture(label):
        if not os.getenv("SCREENSHOTS") or engine != "chromium":
            return
        home = Path(os.environ["SCREENSHOTS"])
        home.mkdir(exist_ok=True, parents=True)
        page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path=str(home / f"shift-results-{label}-{width}.png"))

    try:
        page.goto(url + "/?cut=initial&view=results#economics")
        expect(loc("#evResults")).to_contain_text("No closed shifts yet", timeout=30000)
        expect(loc("#evResults [role=alert]")).to_have_count(0)
        expect(loc("#frGrade")).to_have_count(0)
        fit()
        loc("#evCut").select_option("recovery")
        expect(loc("#frGrade")).to_be_visible(timeout=30000)
        check()
        field("period", "day")
        check(period="day")
        field("date", "2031-01-02")
        field("group", "superintendent")
        check(period="day", date="2031-01-02", group="superintendent")
        expect(loc("#frGroups")).to_contain_text("Position 3")
        capture("day")
        field("group", "mbu")
        field("scope", "team:qa")
        check(period="day", date="2031-01-02", group="mbu", level="team", unit="qa")
        field("scope", "mbu:Assembly")
        check(
            period="day", date="2031-01-02", group="mbu", level="mbu", unit="Assembly"
        )
        field("scope", "superintendent:Position 2")
        check(
            period="day",
            date="2031-01-02",
            group="mbu",
            level="superintendent",
            unit="Position 2",
        )
        field("scope", "fgi:")
        field("period", "range")
        field("start", "2031-01-02")
        check(period="range", start="2031-01-02", end="2031-01-03", group="mbu")
        field("duty", "3")
        check(
            period="range", start="2031-01-02", end="2031-01-03", duty="3", group="mbu"
        )
        expect(loc("#frHistory")).to_contain_text("Jan 1, 22:00")
        capture("overnight")
        field("end", "2031-01-01")
        check(
            period="range", start="2031-01-01", end="2031-01-01", duty="3", group="mbu"
        )
        field("period", "shift")
        field("opening", "quiet")
        check(period="shift", opening="quiet", group="mbu")
        expect(loc("#frScope")).to_contain_text("Jan 2 · Shift 3")
        click(".frGuide summary")
        expect(loc(".frGuide")).to_contain_text("Throughput")
        fit()
        click(".frGuide summary")
        capture("shift")
        field("scope", "mbu:Assembly")
        check(
            period="shift", opening="quiet", group="mbu", level="mbu", unit="Assembly"
        )
        click(".frLinks a")
        expect(loc("#evCut")).to_have_value("quiet")
        expect(loc("#evMoment")).to_have_value("480", timeout=40000)
        expect(loc("#evUnit")).to_have_value("mbu:Assembly")
        scoped_close = get(
            "economics/tracker",
            dict(scene="quiet", elapsed=480, level="mbu", unit="Assembly"),
        )
        expect(loc("#evClosedScore")).to_have_text(f"{scoped_close['score']:.1f}")
        loc("#evUnit").select_option("fgi:")
        expect(loc("#evTracker .evSection")).to_contain_text("All FGI")
        at_close = get("economics/tracker", dict(scene="quiet", elapsed=480))
        expect(loc("#evClosedScore")).to_have_text(f"{at_close['score']:.1f}")
        expect(loc(".evFoot")).to_contain_text(at_close["plan_id"][:12])
        fit()
        click('[data-action="econ:results"]')
        expect(loc('#frCriteria [name="opening"]')).to_have_value("initial")
        expect(loc("#frHistory article")).to_have_count(1)
        click('[data-action="econ:planes"]')
        expect(loc(".evHeadline")).to_be_visible()
        fit()
        print(
            "PASS",
            engine,
            width,
            "opening plan, shift, day, overnight, scope, incomplete period, reconciliation",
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
            for engine in os.getenv("ENGINES", "chromium").split(","):
                options = {}
                if engine == "chromium" or os.getenv(engine.upper()):
                    options["executable_path"] = os.getenv(
                        engine.upper(), "/usr/bin/chromium"
                    )
                browser = getattr(pw, engine).launch(**options)
                for width in map(
                    int, os.getenv("WIDTHS", "1440,768,390,320").split(",")
                ):
                    exercise(
                        browser, engine, width, f"http://127.0.0.1:{server.server_port}"
                    )
                browser.close()
        finally:
            server.shutdown()


if __name__ == "__main__":
    check()
