"""Operate the command center in a browser with the clock outside Eastern time."""

import json
import os
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from playwright.sync_api import expect

from check_fleet_inspections import main


def exercise(browser, engine, width, url, timeline):
    phone = width <= 680
    ctx = browser.new_context(
        viewport={"width": width, "height": 884},
        has_touch=phone,
        is_mobile=phone and engine != "firefox",
        timezone_id="Asia/Tokyo",
    )
    ctx.set_default_timeout(35000)
    page = ctx.new_page()
    loc = page.locator
    issues = []
    paths = []

    def request(req):
        part = urlsplit(req.url)
        if "/api/v1/" in part.path:
            if not part.path.startswith(urlsplit(url).path + "/api/v1/"):
                issues.append(("mount", part.path))
            paths.append((req.method, part.path))
            if req.method == "POST":
                # The tab journal and preview reconstruct a read using a body.
                data = req.post_data_json
                if "event" in data or part.path.endswith("/decisions"):
                    issues.append(("write", part.path))

    page.on("request", request)
    page.on("pageerror", lambda e: issues.append(str(e)))
    page.on(
        "response",
        lambda r: issues.append((r.status, r.url))
        if r.status >= 400 and not r.url.endswith("favicon.ico")
        else None,
    )

    def click(key):
        obj = loc(key).first
        if phone:
            obj.tap()
        else:
            obj.click()

    def see(selector, match):
        expect(loc(selector).first).to_contain_text(match, timeout=35000)

    def command(tab):
        click("#cmdNav [data-cmd-panel=" + tab + "]")
        done(tab)

    def check_help(chapter):
        before = page.url
        click("#top [aria-label='Fleet guide']")
        link = loc(".rsGuide .rsFilm")
        expect(link).to_have_attribute("href", "./walkthrough.html#" + chapter)
        expect(link).to_have_attribute("target", "_blank")
        expect(link).to_contain_text("Watch this chapter")
        click("#drawer [data-action=close]")
        expect(loc("#drawer")).to_be_hidden()
        assert page.url == before

    def done(tab):
        expect(loc("#cmdNav [data-cmd-panel=" + tab + "]")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(loc("#cmdBody .cmBottom")).to_be_attached(timeout=35000)
        assert (parse_qs(urlsplit(page.url).query).get("panel") or ["overview"])[
            0
        ] == tab

    def capture(stage, *, top=False):
        if top:
            page.evaluate("window.scrollTo(0,0)")
        wide = page.evaluate("""()=>[document.documentElement,...document.querySelectorAll(
          'main,#cmdCenter,#cmdControls,#cmdNav,#cmdBody,.cmCard,.cmKpi,.cmRiskLine,.cmItem,.cmFacets,.cmKpis,.cmPages,.cmLine,.cmFilters,.cmSelects,.cmActionDetail,.cmHistory,.cmPaths')].filter(n=>n.clientWidth && n.scrollWidth>n.clientWidth+1).map(n=>[n.className,n.clientWidth,n.scrollWidth])""")
        assert not wide and not issues, (width, stage, wide, issues)
        if os.getenv("SCREENSHOTS") and engine == "chromium":
            dest = Path(os.environ["SCREENSHOTS"])
            dest.mkdir(exist_ok=True, parents=True)
            page.screenshot(path=dest / f"{stage}-{width}.png")

    try:
        page.goto(url + "/?cut=busy#outlook")
        expect(loc("#cmdLaunch")).to_be_visible(timeout=35000)
        click("#cmdLaunch [data-action='econ:command']")
        done("overview")
        see(".cmKpis", "5 act now")
        see(".cmKpis", "4.8")
        see(".cmKpis", "7,983,336")
        see(".cmKpis", "8,432,797")
        see("#cmdBody", "390 frozen SOIs")
        see(".cmExposure", "+12,900 fleet units")
        expect(loc("#cmdAt")).to_have_value("360")
        capture("overview", top=True)
        check_help("command")
        # One click from the priority list opens the corresponding assignment.
        key = loc(".cmRow").first.get_attribute("data-trial")
        click(".cmRow")
        done("interventions")
        expect(loc(".cmItem")).to_have_count(1)
        expect(loc(".cmItem")).to_have_attribute("data-key", key)
        see(".cmItem", "SIM-")
        see(".cmItem", "Fulfillment")
        see(".cmItem", "Verified slack")
        capture("detail")
        check_help("actions")
        click(".cmItem .cmSOI")
        see("#drawer", key)
        page.keyboard.press("Escape")
        click(".cmItem [data-action^='econ:report-']")
        expect(loc("#brJob")).to_have_value(key, timeout=35000)
        expect(loc("#brCause")).to_have_value("material")
        see("#brRoute", "Fulfillment")
        see("#brSuggestion", "Review this category")
        loc("#brCause").select_option("missing")
        expect(loc("#brSuggestion")).to_be_hidden()
        see("#brRoute", "Manufacturing engineering")
        see("#brRoute", "Industrial engineering")
        loc("#brJob").select_option("A00-0180")
        expect(loc("#brCause")).to_have_value("other")
        expect(loc("#brSuggestion")).to_be_hidden()
        expect(loc("#brNote")).to_have_value("")
        page.keyboard.press("Escape")
        page.goto(
            url
            + "/?view=command&cut=busy&panel=interventions&trial="
            + key
            + "#outlook"
        )
        done("interventions")
        click(".cmItem [data-action^='econ:joblog-']")
        expect(loc("#brRange")).to_have_value("shift", timeout=35000)
        expect(loc("#brFind")).to_have_value(key)
        expect(loc("#brOpening")).to_have_value("busy")
        page.goto(
            url
            + "/?view=command&cut=busy&panel=interventions&at=close&trial="
            + key
            + "#outlook"
        )
        done("interventions")
        click(".cmItem [data-action^='econ:miss-']")
        expect(loc("#brNeedle")).to_have_value(key, timeout=35000)
        expect(loc("#evCut")).to_have_value("late")
        expect(loc("#brOpening")).to_have_value("busy")
        see("#brMisses", key)
        page.goto(url + "/?view=command&cut=busy&panel=interventions&at=465#outlook")
        done("interventions")
        see("[data-cmd-filter=act]", "1")
        see("[data-cmd-filter=check]", "389")
        click("#evAsk")
        click('[data-action="query:Interventions at minute 465"]')
        see("#conversation", "1 act now")
        see("#conversation", "Open command center")
        assert "at=465" in loc(
            '#conversation a[href*="view=command"]'
        ).first.get_attribute("href")
        page.keyboard.press("Escape")
        click("[data-cmd-filter=check]")
        see(".cmPages", "389")
        click(".cmPages button:last-child")
        see(".cmPages", "21–40")
        loc("#cmdQuery").fill("SIM-P401")
        loc("#cmdQuery").press("Enter")
        # The frozen board assigns this person in all three work windows.
        see(".cmPages", "1–3 of 3")
        assert loc(".cmItem").evaluate_all(
            "rows=>rows.map(r=>r.dataset.key).sort()"
        ) == ["A00-0180", "A14-0300", "A14-1740"]
        assert all(
            "SIM-P401" in text for text in loc(".cmAssignment").all_inner_texts()
        )
        assert "SIM-P401" not in page.url
        loc("#cmdAt").select_option("480")
        see("#cmdBody", "Closed")
        command("overview")
        see(".cmKpis", "382")
        see(".cmKpis", "Open at close")
        loc("#cmdAt").select_option("0")
        see(".cmKpis", "0 act now")
        loc("#cmdAt").select_option("360")
        see(".cmKpis", "5 act now")
        command("impact")
        see(".cmScenario", "81,600")
        see(".cmScenario", "3-week cap")
        see(".cmScenario", "Jan 23")
        see(".cmScenario", "Feb 12")
        see(".cmScenario", "SIM-VALVE")
        capture("impact", top=True)
        check_help("impact")
        click(".cmItem [data-action^='econ:linked-']")
        see("#fpLinked", "SIM-LONG")
        page.keyboard.press("Escape")
        click("[data-cmd-filter=expedite]")
        see(".cmScenario", "No change")
        expect(loc(".cmScenario")).to_have_count(2)
        click("[data-cmd-filter=handoff]")
        see(".cmPages", "160")
        click(".cmScenario [data-cmd-panel=interventions]")
        done("interventions")
        expect(loc(".cmItem")).to_have_count(1)
        command("risk")
        see(".cmRiskTop", "32%")
        see(".cmRiskRow", "A29")
        see(".cmRiskRow", "5d 16h")
        click(".cmAssumptions summary")
        expect(loc(".cmAssumptions .cmPaths > div")).to_have_count(9)
        click(".cmAssumptions summary")
        loc("#cmdPlane").select_option("A29")
        expect(loc(".cmRiskRow")).to_have_count(1)
        capture("risk", top=True)
        check_help("confidence")
        page.reload()
        done("risk")
        expect(loc("#cmdPlane")).to_have_value("A29")
        expect(loc(".cmRiskRow")).to_have_count(1)
        loc("#evScope").select_option("team:qa")
        see(".cmMeta", "9 frozen SOIs")
        expect(loc("#cmdPlane")).to_have_value("")
        assert "tail=" not in page.url
        command("interventions")
        expect(loc(".cmItem")).to_have_count(9)
        command("overview")
        see(".cmKpis", "7,983,336")
        loc("#evScope").select_option("superintendent:Position 1")
        see(".cmKpis", "No closed shift in scope")
        loc("#evScope").select_option("mbu:Assembly")
        see(".cmMeta", "381 frozen SOIs")
        loc("#evScope").select_option("fgi:")
        see(".cmMeta", "390 frozen SOIs")
        loc("#evCut").select_option("late")
        see(".cmWarn", "A26")
        see(".cmKpis", "Unknown")
        command("risk")
        see(".cmRiskTop", "Unknown")
        loc("#evCut").select_option("recovery")
        see(".cmMeta", "frozen SOIs")
        expect(loc('#cmdAt option[value="480"]')).to_have_count(0)
        loc("#evCut").select_option("quiet")
        see(".evHeading", "Jan 1, 22:00 ET")
        see(".evHeading", "Credited Jan 2")
        see(".cmRiskTop", "P90")
        expect(loc(".cmRiskRow")).to_have_count(28)
        loc("#cmdAt").select_option("120")
        done("risk")
        command("overview")
        click('.cmAction [data-action="econ:tracker"]')
        expect(loc("#evMoment")).to_have_value("120", timeout=35000)
        click('[data-action="econ:cmd-interventions"]:visible')
        done("interventions")
        expect(loc("#cmdAt")).to_have_value("120")
        capture("overnight", top=True)
        if not url.startswith("https"):
            # Simulate a proxy returning the right cutoff with a mismatched plan.
            def wrong(route):
                fetched = route.fetch()
                body = fetched.json()
                body["plan_id"] = "0" * 64
                route.fulfill(response=fetched, body=json.dumps(body))

            page.route("**/outlook/decisions?*", wrong, times=1)
            click("#cmdNav [data-cmd-panel=overview]")
            see("#cmdBody [role=alert]", "evidence changed")
            expect(loc(".cmKpis")).to_have_count(0)
            click("#cmdRetry")
            done("overview")
            see(".cmMeta", "401 frozen SOIs")
        assert not issues, issues
        assert any(path.endswith("/outlook/decisions") for _, path in paths)
        print(
            "PASS",
            engine,
            width,
            "command, observations, scope, trace, impact, risk, coverage, no writes",
            flush=True,
        )
    except Exception:
        print(
            "Page",
            page.url,
            "errors",
            issues,
            "detail",
            loc("main").inner_text()[:620],
            flush=True,
        )
        raise
    finally:
        ctx.close()


if __name__ == "__main__":
    main(exercise, __doc__)
