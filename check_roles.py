"""Check temporary view preferences, shift context and the read-only first shift."""

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect
from check_fleet_inspections import main


ROLES = {
    "lead": ("Lead", "Check assignments"),
    "mechanic": ("Mechanic", "Find committed work"),
    "manager": ("Manager", "Review progress"),
    "supply": ("Supply chain", "Review part dates"),
    "engineering": ("Engineering", "Review missing links"),
    "quality": ("Quality", "Inspect findings"),
    "training": ("Training", "Find coverage gaps"),
    "support": ("Support desk", "Review team reports"),
    "liaison": ("Customer liaison", "Customer visits"),
}


def exercise(browser, engine, width, url, timeline):
    mobile = width <= 700
    ctx = browser.new_context(
        viewport={"width": width, "height": 844 if mobile else 900},
        has_touch=mobile,
        is_mobile=mobile and engine != "firefox",
        timezone_id="Asia/Tokyo",
    )
    ctx.set_default_timeout(35000)
    page = ctx.new_page()
    loc = page.locator
    root = url + "/"
    mount = urlsplit(root).path
    key = "focus.fgi.view.v1@" + mount
    issues, requests, writes = [], [], []
    page.on("pageerror", lambda e: issues.append(str(e)))

    def observe(req):
        path = urlsplit(req.url).path
        if path.endswith("/favicon.ico"):
            return
        assert path.startswith(mount), (mount, path)
        if "/api/v1/" in path:
            requests.append(req.url)
        if req.method != "GET":
            writes.append((path, req.post_data))

    page.on("request", observe)
    page.on(
        "response",
        lambda r: issues.append((r.status, r.url))
        if r.status >= 400 and not r.url.endswith("favicon.ico")
        else None,
    )

    def click(selector):
        item = loc(selector).first
        if mobile:
            item.tap()
        else:
            item.click()

    def view(label):
        wide = page.evaluate("""() => [document.documentElement, ...document.querySelectorAll(
            '#top, #roleHome, .rsWelcome, .rsCards, .rsPicker, .rsChoices, .rsSteps, .rsTicket, .rsQuiz, dialog[open], #rsLesson, .evViews'
        )].filter(el => el.scrollWidth > el.clientWidth + 1).map(el =>
          [el.id || el.className, el.clientWidth, el.scrollWidth])""")
        if engine == "chromium" and os.getenv("SCREENSHOTS"):
            dest = Path(os.environ["SCREENSHOTS"])
            dest.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=dest / f"{timeline}-{width}-{label}.png")
        assert not wide and not issues, (label, wide, issues)
        if mobile and loc(".evViews").count():
            assert loc(".evViews").evaluate(
                """n=>new Set(Array.from(n.children).filter(b=>b.offsetWidth)
                      .map(b=>b.offsetTop)).size<=2"""
            ), "Keep the two rows of fleet tools on phones"

    def saved():
        return page.evaluate("key => sessionStorage.getItem(key)", key)

    def choose(role):
        before = (page.url, list(requests), list(writes))
        click("#top .rsSwitch")
        expect(loc(".rsPicker")).to_contain_text("does not sign you in")
        expect(loc(".rsChoices button")).to_have_count(len(ROLES))
        click(f'#drawer [data-role-choice="{role}"]')
        expect(loc("#drawer")).to_be_hidden()
        assert saved() == (role or None)
        assert before == (page.url, requests, writes), "Role change triggered I/O"
        if role:
            expect(loc("#top .rsSwitch")).to_contain_text(ROLES[role][0])
        else:
            expect(loc("#top .rsSwitch")).to_have_attribute("aria-label", "Choose role")

    def landing():
        click("#top .rsSwitch")
        click("#drawer [data-start=home]")
        expect(loc("#roleHome")).to_be_visible(timeout=35000)

    def practice():
        before = page.url
        calls = len(requests)
        click("#roleHome .rsPractice")
        for i, (answer, evidence, route) in enumerate(
            [
                (1, "SIM-P401", "cut=busy&view=work"),
                (0, "Due unconfirmed", "cut=busy&view=tracker&at=465&queue=review"),
                (1, "Completed", "cut=busy&view=tracker&at=close"),
                (0, "2.0 / 100", "cut=late&view=results"),
            ]
        ):
            expect(loc(".rsTicket")).to_contain_text(evidence, timeout=35000)
            expect(loc(".rsSteps [aria-current]")).to_contain_text(str(i + 1) + ".")
            if i < 3:
                route += "&example=first-shift"
            expect(loc(".rsTry")).to_have_attribute("href", "./?" + route + "#outlook")
            expect(loc(".rsTry")).to_have_attribute("rel", "noopener noreferrer")
            with ctx.expect_page() as opened:
                click(".rsTry")
            example = opened.value
            try:
                if i == 0:
                    expect(example.locator("#fleetFilter [name=status]")).to_have_value(
                        "Committed", timeout=35000
                    )
                    expect(example.locator("#fleetFilter [name=q]")).to_have_value(
                        "A00-0180"
                    )
                    expect(example.locator("#evList")).to_contain_text(
                        evidence, timeout=35000
                    )
                elif i < 3:
                    expect(example.locator("#evLook")).to_have_value(
                        "A00-0180", timeout=35000
                    )
                    expect(example.locator("#evRows")).to_contain_text(evidence)
                else:
                    expect(example.locator("#frGrade")).to_have_text(
                        "2.0", timeout=35000
                    )
                    expect(example.locator("#frScope")).to_contain_text(
                        "Jan 2 · Shift 1"
                    )
                assert "example=" not in example.url
                assert example.evaluate("() => window.opener===null")
                assert example.evaluate("key=>sessionStorage.getItem(key)", key) is None
            finally:
                example.close()
            assert page.url == before and saved() == "mechanic"
            if i < 3:
                expect(loc(".rsTicket")).to_contain_text("06:15–07:45 ET")
            else:
                expect(loc(".rsTicket")).to_contain_text("35,145")
                expect(loc(".rsTicket")).to_contain_text("720")
            expect(loc("#rsNext")).to_be_disabled()
            click(f'[data-answer="{1 - answer}"]')
            expect(loc("#rsFeedback")).to_contain_text("Try again")
            expect(loc("#rsNext")).to_be_disabled()
            click(f'[data-answer="{answer}"]')
            expect(loc("#rsFeedback")).to_contain_text("Correct")
            view(f"lesson-{i}")
            if i == 1:
                click("#rsPrev")
                expect(loc(".rsTicket")).to_contain_text("Committed")
                click("#rsNext")
                expect(loc("#rsFeedback")).to_contain_text("Correct")
            click("#rsNext")
        expect(loc(".rsDone")).to_be_visible()
        click('#rsLesson [data-action="close"]')
        assert page.url == before and not writes, (before, page.url, writes)
        assert len(requests) == calls + 4, requests[calls:]

    def shortcuts():
        # These are deliberate user clicks. Choosing the role alone has no
        # read or write side effects. Only the desk's read-only POST is needed.
        page.goto(root + "?cut=busy#outlook")
        expect(loc("#roleTitle")).to_contain_text("Manager", timeout=35000)
        choose("quality")
        click("[data-shortcut=open-findings]")
        expect(loc("#fqMode")).to_have_value("issues", timeout=35000)
        expect(loc("#fqList")).to_contain_text("12 open")
        landing()
        choose("training")
        click("[data-shortcut=coverage-gaps]")
        expect(loc("#tnShow")).to_have_value("gap", timeout=35000)
        expect(loc("#tnDetail")).to_be_visible(timeout=35000)
        landing()
        choose("supply")
        click("[data-shortcut=parts]")
        expect(loc(".fpParts")).to_contain_text("SIM-VALVE", timeout=35000)
        landing()
        click("[data-shortcut=pending]")
        expect(loc("#fleetFilter [name=status]")).to_have_value("Conditional")
        expect(loc("#shiftContext")).to_contain_text("Forecast only", timeout=35000)
        landing()
        choose("engineering")
        click("[data-shortcut=critical]")
        expect(loc("#fleetFilter [name=status]")).to_have_value("critical")
        expect(loc("#evList")).to_contain_text("unprotected, committed", timeout=35000)
        landing()
        assert not writes, writes
        click("[data-shortcut=team-queue]")
        expect(loc("#brQueueMode")).to_have_value("waiting", timeout=35000)
        expect(loc("#brDesk")).to_have_value("")
        expect(loc("#brQueue")).to_be_in_viewport()
        expect(loc("#brOpening")).to_have_value("busy")
        before = loc("#brDesk").input_value()
        choose("support")
        expect(loc("#brDesk")).to_have_value(before)
        click("#brReport")
        reporter = loc("#brBy").input_value()
        click("#drawer [data-action=close]")
        choose("lead")
        click("#brReport")
        expect(loc("#brBy")).to_have_value(reporter)
        click("#drawer [data-action=close]")
        landing()
        click('#roleHome [data-shortcut="cases-busy"]')
        expect(loc("#brOpening")).to_have_value("busy", timeout=35000)
        expect(loc("#shiftContext")).to_contain_text("Open reasons")
        click("#brSwitch")
        expect(loc("#shiftContext")).to_contain_text("Closed reasons", timeout=35000)
        expect(loc("#shiftContext")).to_contain_text("Shift 3")
        assert writes and all(
            path.endswith("/api/v1/blocker-review")
            and "event" not in json.loads(body)
            and "role" not in json.loads(body)
            for path, body in writes
        ), writes
        assert page.evaluate("() => Object.keys(sessionStorage)") == [key]

    def isolation():
        # A fresh tab on this origin is independent of the current role.
        other = ctx.new_page()
        try:
            other.goto(root + "?cut=busy&role=manager#outlook")
            expect(other.locator("#roleTitle")).to_have_text(
                "What’s your role?", timeout=35000
            )
            other.evaluate("key=>sessionStorage.setItem(key, 'constructor')", key)
            other.reload()
            expect(other.locator("#roleTitle")).to_have_text(
                "What’s your role?", timeout=35000
            )
            other.add_init_script(
                """{
                for(const k of ["getItem","setItem","removeItem"]) {
                    const original=Storage.prototype[k];
                    Storage.prototype[k]=function(key,...args) {
                        if (key.startsWith("focus.fgi.view.")) throw Error("storage blocked");
                        return original.call(this,key,...args);
                    }
                }
            }"""
            )
            other.reload()
            other.locator("#roleHome [data-role-choice=mechanic]").click()
            expect(other.locator("#toast")).to_contain_text("Storage off")
            expect(other.locator("#roleTitle")).to_contain_text("Mechanic")
            other.reload()
            expect(other.locator("#roleTitle")).to_have_text(
                "What’s your role?", timeout=35000
            )
        finally:
            other.close()
        assert saved() == "lead"
        for path, ready, endpoint in [
            ("customer", "body.customer", "customer"),
            ("visits.html?cut=busy&timeline=outlook", "#visitCut", "outlook/visits"),
        ]:
            before = len(requests)
            page.goto(root + path)
            expect(loc(ready)).to_be_visible(timeout=35000)
            expect(loc(".rsSwitch,#roleHome,#rsLesson")).to_have_count(0)
            assert requests[before:] and all(
                urlsplit(uri).path == mount + "api/v1/" + endpoint
                for uri in requests[before:]
            ), requests[before:]
            assert saved() == "lead"
        page.goto(root + "?shift=day#overview")
        expect(loc("#nav .rsSwitch")).to_contain_text("Lead")
        if loc("#top .mobile").is_visible():
            click("#top .mobile")
        click("#nav .rsSwitch")
        expect(loc(".rsReturn")).to_have_attribute("href", "./?cut=busy#outlook")
        click('#drawer [data-role-choice="training"]')
        assert page.url.endswith("?shift=day#overview") and saved() == "training"
        page.goto(root + "?cut=busy#economics")
        expect(loc("#evBoard")).to_be_visible(timeout=35000)
        expect(loc("#roleHome")).to_have_count(0)
        choose("mechanic")
        assert page.url.endswith("?cut=busy#economics")
        assert not issues, issues

    def invalid_evidence():
        # Simulate a mid-walkthrough archive mismatch only in a local browser.
        page.goto(root + "?cut=busy#outlook")
        expect(loc("#roleHome")).to_be_visible(timeout=35000)

        def change_identity(route):
            reply = route.fetch()
            body = reply.json()
            body["plan_id"] = "different-opening"
            route.fulfill(response=reply, json=body)

        page.route(
            "**/outlook/tracker?scene=busy&elapsed=465", change_identity, times=1
        )
        click("#roleHome .rsPractice")
        click('[data-answer="1"]')
        click("#rsNext")
        expect(loc("#rsLesson [role=alert]")).to_contain_text(
            "could not be verified", timeout=35000
        )
        expect(loc(".rsTicket")).to_have_count(0)
        click("#rsRetry")
        expect(loc(".rsTicket")).to_contain_text("Due unconfirmed", timeout=35000)
        page.keyboard.press("Escape")
        expect(loc("#drawer")).to_be_hidden()
        assert saved() == "mechanic" and not issues

    try:
        page.goto(root)
        expect(loc("#roleHome")).to_be_visible(timeout=35000)
        assert page.url == root + "?cut=busy#outlook"
        expect(loc("#evBoard")).to_be_in_viewport()
        expect(loc("#roleTitle")).to_have_text("What’s your role?")
        expect(loc("#roleHome .rsFilm")).to_have_attribute("href", "./walkthrough.html")
        expect(loc("#shiftContext")).to_contain_text("Shift 1")
        assert not saved() and not writes
        assert not any("tracker?" in req for req in requests), requests
        view("welcome")
        loc("#top .rsSwitch").focus()
        page.keyboard.press("Enter")
        expect(loc("#drawer")).to_be_visible()
        expect(loc(".rsPicker .rsFilm")).to_have_attribute("href", "./walkthrough.html")
        view("chooser")
        page.keyboard.press("Escape")
        expect(loc("#top .rsSwitch")).to_be_focused()
        click("#roleHome [data-role-choice=lead]")
        expect(loc("#roleHome")).to_contain_text("390 committed SOIs")
        expect(loc("#roleHome")).to_contain_text("8 protected")
        assert saved() == "lead"
        view("lead")
        for role, (label, action) in ROLES.items():
            choose(role)
            expect(loc("#roleTitle")).to_contain_text(label)
            expect(loc(".rsCards > *")).to_have_count(3)
            expect(loc(".rsCards > *").first).to_contain_text(action)
            if role == "liaison":
                expect(loc(".rsCards a")).to_have_attribute(
                    "href", "./visits.html?cut=busy&timeline=outlook"
                )
            view(role)
        choose("manager")
        expect(loc("#roleHome")).to_contain_text("Last shift · 4.8 / 100 original")
        click("[data-shortcut=latest-results]")
        expect(loc("#frGrade")).to_have_text("4.8", timeout=35000)
        expect(loc("#frScope")).to_contain_text("Jan 2 · Shift 3")
        expect(loc(".brHandoff")).to_be_visible(timeout=35000)
        landing()
        click("#roleHome [data-shortcut=exposure]")
        expect(loc("#evAircraftFilter")).to_have_value("exposure")
        expect(loc("#evBody")).to_contain_text("eight hours")
        click("#roleHome [data-start=scope]")
        expect(loc("#evScope")).to_be_focused()
        loc("#evScope").select_option("team:qa")
        expect(loc("#roleHome")).to_contain_text("Team · Quality", timeout=35000)
        expect(loc("#roleHome")).not_to_contain_text("4.8 / 100")
        choose("lead")
        expect(loc("#roleHome")).to_contain_text("9 committed SOIs")
        expect(loc("#roleHome")).to_contain_text("0 protected")
        expect(loc("#fpSnapshot")).to_contain_text("390")
        view("scoped")
        click("#roleHome [data-shortcut=committed]")
        expect(loc("#fleetFilter [name=status]")).to_have_value("Committed")
        expect(loc("#evList")).to_contain_text("of 9", timeout=35000)
        choose("manager")
        expect(loc("#evScope")).to_have_value("team:qa")
        expect(loc("#fleetFilter [name=status]")).to_have_value("Committed")
        landing()
        click("#roleHome [data-shortcut=review-queue]")
        expect(loc("#evMoment")).to_have_value("360", timeout=35000)
        expect(loc("#evStatus")).to_have_value("review")
        expect(loc("#evUnit")).to_have_value("team:qa")
        loc("#evMoment").select_option("465")
        expect(loc("#shiftContext")).to_contain_text("13:45 ET", timeout=35000)
        expect(loc("#shiftContext")).to_contain_text("In progress")
        choose("quality")
        expect(loc("#evMoment")).to_have_value("465")
        expect(loc("#evUnit")).to_have_value("team:qa")
        page.reload()
        expect(loc("#evMoment")).to_have_value("465", timeout=35000)
        assert saved() == "quality"
        expect(loc("#evUnit")).to_have_value("team:qa")
        loc("#evMoment").select_option("480")
        expect(loc("#shiftContext")).to_contain_text("Shift close", timeout=35000)
        view("close")
        landing()
        await_scope = loc("#evScope")
        expect(await_scope).to_have_value("team:qa")
        await_scope.select_option("fgi:")
        expect(loc("#roleHome")).to_contain_text("All FGI")
        choose("mechanic")
        loc("#rsQuery").fill("SIM-P401")
        loc("#rsQuery").press("Enter")
        expect(loc("#evList")).to_contain_text("A00-0180", timeout=35000)
        expect(loc("#fleetFilter [name=status]")).to_have_value("Committed")
        assert "SIM-P401" not in page.url
        assert not writes, writes
        click("#top [aria-label='Fleet guide']")
        expect(loc(".rsGuide")).to_contain_text("Find an assignment")
        expect(loc(".rsGuide")).to_contain_text("Mechanic guide")
        expect(loc(".rsGuide .rsFilm")).to_have_attribute("href", "./walkthrough.html")
        view("help")
        click(".rsQR summary")
        qr = loc(".rsQR img")
        expect(qr).to_be_visible()
        qr.scroll_into_view_if_needed()
        assert qr.evaluate(
            "async img=>{await img.decode(); return img.naturalWidth===1230 && img.naturalHeight===1230}"
        )
        expect(loc(".rsQR [download]")).to_have_attribute("href", "./video-qr.png")
        expect(loc(".rsQR [target]")).to_have_attribute("href", "./shift-card.pdf")
        view("video-qr")
        click("#drawer [data-action=close]")
        click("#evAsk")
        expect(loc("#drawer .suggestions button").first).to_have_text("Valid excuses")
        click("#drawer [data-action=close]")
        landing()
        loc("#evCut").select_option("quiet")
        expect(loc("#roleHome")).to_contain_text("Mechanic", timeout=35000)
        expect(loc(".evHeading")).to_contain_text("Jan 1, 22:00 ET")
        expect(loc("#shiftContext")).to_contain_text("Jan 2 · Shift 3")
        practice()
        expect(loc("#evCut")).to_have_value("quiet")
        assert saved() == "mechanic"
        choose("")
        expect(loc("#roleTitle")).to_have_text("What’s your role?")
        page.goto(root + "?cut=late&view=results#outlook")
        expect(loc("#frScope")).to_contain_text("Jan 2 · Shift 1", timeout=35000)
        expect(loc("#shiftContext")).to_contain_text("Jan 2 · Shift 1")
        expect(loc(".evHeading")).to_contain_text("Shift 2")
        expect(loc("#frGrade")).to_have_text("2.0")
        expect(loc(".brHandoff")).to_be_visible(timeout=35000)
        choose("manager")
        expect(loc("#frGrade")).to_have_text("2.0")
        view("results")
        assert not writes, writes
        shortcuts()
        isolation()
        if urlsplit(root).hostname == "127.0.0.1":
            invalid_evidence()
        print(
            "PASS",
            engine,
            width,
            "9 roles, scope, plan, observations, results, guided shift, no writes",
            flush=True,
        )
    finally:
        ctx.close()


if __name__ == "__main__":
    main(exercise, __doc__)
