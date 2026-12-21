"""Traverse fleet views without crossing a cutoff, team or study by accident."""

import os
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from playwright.sync_api import expect
from check_fleet_inspections import main


def exercise(browser, engine, width, url, timeline):
    mobile = width <= 700
    context = browser.new_context(
        viewport={"width": width, "height": 850},
        has_touch=mobile,
        is_mobile=mobile and engine != "firefox",
        timezone_id="Asia/Tokyo",
    )
    page = context.new_page()
    loc = page.locator
    errors = []
    writes = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "response",
        lambda r: errors.append((r.status, r.url))
        if r.status >= 400 and not r.url.endswith("favicon.ico")
        else None,
    )
    page.on(
        "request",
        lambda r: writes.append((r.method, r.url)) if r.method != "GET" else None,
    )
    page.set_default_timeout(35000)

    def click(s):
        target = loc(s).first
        target.tap() if mobile else target.click()

    def menu():
        if loc("#top .mobile").is_visible():
            click("#top .mobile")
            expect(loc("#evNav")).to_be_in_viewport()
            expect(loc("#top .mobile")).to_have_attribute("aria-expanded", "true")
            assert loc("#shell").evaluate("n=>n.inert")

    def tab(name):
        menu()
        item = '#evNav [data-fleet-tab="' + name + '"]'
        link = urlsplit(loc(item).get_attribute("href"))
        assert link.fragment == timeline
        query = parse_qs(link.query)
        assert query["cut"] == ["busy"] and query["scope"] == ["team:qa"]
        click(item)
        expect(loc("#ev")).to_have_attribute("data-view", name)
        expect(loc('#evNav [aria-current="page"]')).to_have_attribute(
            "data-fleet-tab", name
        )
        assert urlsplit(page.url).fragment == timeline
        assert parse_qs(urlsplit(page.url).query)["scope"] == ["team:qa"]
        assert not page.evaluate('document.body.classList.contains("menu")')

    def capture(name):
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert loc("#nav").evaluate("n=>n.scrollWidth<=n.clientWidth+1")
        if engine == "chromium" and os.getenv("SCREENSHOTS"):
            dest = Path(os.environ["SCREENSHOTS"])
            dest.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=dest / f"{timeline}-{name}-{width}.png")

    try:
        page.goto(url + "/?cut=busy&scope=team%3Aqa#" + timeline)
        expect(loc("#evScope")).to_have_value("team:qa", timeout=45000)
        expect(loc("#evNav [data-fleet-tab=parts]")).to_have_count(
            int(timeline == "outlook")
        )
        expect(loc("#fleetLead")).to_have_attribute(
            "href", loc("#evBoard").get_attribute("href")
        )
        expect(loc("#fleetVisits")).to_have_attribute(
            "href", f"./visits.html?cut=busy&timeline={timeline}"
        )
        expect(loc("#runTimesLink")).to_have_attribute(
            "href", f"./analytics?cut=busy&timeline={timeline}"
        )
        expect(loc("#schedulingStudy")).to_have_attribute(
            "href", f"./?cut=busy&study=all&scope=team%3Aqa#{timeline}"
        )
        expect(loc("#dock a")).to_have_count(0)
        if mobile:
            click('#dock [data-action="menu"]')
            expect(loc("#fleetLead")).to_be_in_viewport()
            capture("menu")
            loc("#shade").tap(position={"x": width - 12, "y": 90})
            expect(loc("#shade")).to_be_hidden()
            expect(loc("#top .mobile")).to_have_attribute("aria-expanded", "false")
            assert not loc("#shell").evaluate("n=>n.inert")
        if loc("#top .mobile").is_visible():
            loc("#top .mobile").focus()
            page.keyboard.press("Enter")
            expect(loc("#nav a").first).to_be_focused()
            page.keyboard.press("Escape")
            expect(loc("#top .mobile")).to_be_focused()
            expect(loc("#shade")).to_be_hidden()
        tab("inspections")
        expect(loc("#fqScope")).to_have_value("team:qa", timeout=35000)
        expect(loc(".fqCard")).to_have_count(18)
        expect(loc("#fqScope")).to_be_in_viewport()
        alt = "outlook" if timeline == "economics" else "economics"
        expect(loc("#switchFleet")).to_have_attribute(
            "href", f"./?cut=busy&view=inspections&scope=team%3Aqa#{alt}"
        )
        capture("quality-desk")
        if timeline == "outlook":
            # The first switch can change the query string. The return may
            # only change the hash. Verify both routes on the actual desks.
            for policy in ("economics", "outlook"):
                menu()
                click("#switchFleet")
                expect(loc("#fqShare")).to_have_attribute(
                    "href", f"./visits.html?cut=busy&timeline={policy}", timeout=45000
                )
                expect(loc("#evCut")).to_have_value("busy")
                expect(loc("#fqScope")).to_have_value("team:qa")
                expect(loc(".fqCard")).to_have_count(18)
                expect(loc("#fleetLead")).to_have_attribute(
                    "href", f"./api/v1/{policy}/board?scene=busy"
                )
                expect(loc("#evNav [data-fleet-tab=parts]")).to_have_count(
                    int(policy == "outlook")
                )
                assert urlsplit(page.url).fragment == policy
                assert parse_qs(urlsplit(page.url).query) == {
                    "cut": ["busy"],
                    "view": ["inspections"],
                    "scope": ["team:qa"],
                }
        writes.clear()
        tab("blockers")
        expect(loc("#brScope")).to_have_value("team:qa", timeout=35000)
        expect(loc("#brOpening")).to_have_value("quiet")
        # Only an explicit, read-only synthetic queue request is expected here.
        assert writes and all(
            m == "POST" and urlsplit(x).path.endswith("/api/v1/blocker-review")
            for m, x in writes
        )
        writes.clear()
        tab("results")
        expect(loc("#frScope")).to_contain_text("Quality", timeout=35000)
        expect(loc(".brHandoff")).to_be_visible(timeout=35000)
        expect(loc(".brCompare")).not_to_contain_text("unavailable")
        assert not writes, writes
        if mobile:
            click('#dock [data-action="econ:tracker"]')
        else:
            tab("tracker")
        expect(loc("#ev")).to_have_attribute("data-view", "tracker")
        expect(loc("#evMoment")).to_be_visible(timeout=35000)
        tab("work")
        expect(loc("#evScope")).to_have_value("team:qa")
        if mobile:
            click('#dock [data-action="econ:planes"]')
        else:
            tab("planes")
        expect(loc("#ev")).to_have_attribute("data-view", "planes")
        loc("#evCut").select_option("quiet")
        expect(loc("#fleetLead")).to_have_attribute(
            "href", f"./api/v1/{timeline}/board?scene=quiet", timeout=35000
        )
        expect(loc("#fleetVisits")).to_have_attribute(
            "href", f"./visits.html?cut=quiet&timeline={timeline}"
        )
        expect(loc("#evScope")).to_have_value("team:qa")
        alt = "outlook" if timeline == "economics" else "economics"
        expect(loc("#switchFleet")).to_have_attribute(
            "href", f"./?cut=quiet&scope=team%3Aqa#{alt}"
        )
        menu()
        click("#nav .navbtn")
        expect(loc("#drawer")).to_contain_text("Fleet guide")
        page.keyboard.press("Escape")
        expect(loc("#drawer")).to_be_hidden()
        menu()
        expect(loc("#roleEntry")).to_contain_text("12-aircraft")
        click("#roleEntry")
        expect(loc("#evNav")).to_have_count(0)
        expect(loc("#nav a[href='#overview']")).to_have_attribute(
            "aria-current", "page"
        )
        assert not errors, errors
        print(
            "PASS",
            timeline,
            engine,
            width,
            "menu, board, customer, team, handoff, GET scores and role separation",
            flush=True,
        )
    finally:
        context.close()


if __name__ == "__main__":
    main(exercise, __doc__)
