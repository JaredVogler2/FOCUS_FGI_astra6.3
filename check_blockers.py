"""Rehearse team logging, non-excusable feedback and reviewed relief on a known delay."""

import argparse
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright
import forward_release
import fleet_claims
from check_hosted import Rewritten


def example(m):
    result = fleet_claims.evaluate(
        m,
        dict(timeline="outlook", scene="busy", plan_id=m.row("busy")["plan_id"]),
        [],
        hosted=True,
    )
    open_work = [d for d in result["duties"] if d["outcome"] == "Still open"]
    for duty in open_work:
        for prior in open_work:
            if prior["aircraft"] != duty["aircraft"] and prior["team"] != duty["team"]:
                signal = next(d for d in open_work if d["delayed"])
                return duty, prior, signal
    raise AssertionError("No cross-team example")


def exercise(browser, engine, width, url, duty, prior, signal):
    phone = width < 680
    page = browser.new_page(
        viewport={"width": width, "height": 850},
        is_mobile=phone and engine != "firefox",
        has_touch=phone,
        timezone_id="Asia/Tokyo",
    )
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on(
        "response",
        lambda r: errors.append((r.url, r.status))
        if r.status >= 400 and not r.url.endswith("favicon.ico")
        else None,
    )
    page.set_default_timeout(30000)
    loc = page.locator

    def tap(selector):
        ctl = loc(selector).first
        ctl.tap() if phone else ctl.click()

    def inspect(label):
        wide = page.evaluate(
            """()=>[document.documentElement,...document.querySelectorAll('main, .brCard, .brMetrics, .brIssue, #drawer[open],.brForm')].filter(x=>x.clientWidth>0&&x.scrollWidth>x.clientWidth+1).map(x=>[x.className,x.clientWidth,x.scrollWidth])"""
        )
        assert not wide and not errors, (wide, errors)
        if os.getenv("SCREENSHOTS") and engine == "chromium":
            root = Path(os.environ["SCREENSHOTS"])
            root.mkdir(parents=True, exist_ok=True)
            page.screenshot(
                path=root / f"reviews-{label}-{width}.png", full_page=label == "queue"
            )

    def review(by, action):
        loc("#brDeskRole").select_option(by)
        loc("#brDecision").select_option(action)
        if loc("#brCheck").is_visible():
            loc("#brCheck").select_option("withheld")
        loc("#brRationale").fill("Synthetic review " + by)
        count = loc(".brEvent").count()
        tap("#brRespond button")
        expect(loc(".brEvent")).to_have_count(count + 1, timeout=25000)

    def close():
        tap('#drawer [aria-label="Close panel"]')
        expect(loc("#drawer")).not_to_be_visible()

    try:
        page.goto(url + "/?cut=busy&view=blockers#outlook")
        expect(loc("#brOpening")).to_have_value("quiet", timeout=30000)
        expect(loc("#brCases")).to_contain_text("No reports")
        expect(loc("#brDiscover [data-index]").first).to_be_visible()
        tap("#brDiscover [data-index]")
        expect(loc("#brCause")).to_have_value("delay")
        close()
        expect(loc("#brTeam")).to_contain_text("No matching entries")
        expect(loc("#brLedger")).to_contain_text("without a report")
        loc("#brBucket").select_option("signal")
        loc("#brNeedle").fill(signal["job"])
        expect(loc("#brMisses")).to_contain_text(signal["delayed"][0]["job"])
        tap("#brMissing")
        loc("#brSearch").fill(duty["job"])
        loc("#brJob").select_option(duty["job"])
        loc("#brRef").fill(prior["job"])
        loc("#brPerson").select_option(duty["bemsids"][0])
        loc("#brRelease").select_option("partial")
        loc("#brWhen").fill("22:37")
        expect(loc("#brRoute")).to_contain_text("feedback only")
        loc("#brNote").fill("A newly observed gap <synthetic>")
        for desk in fleet_claims.ROUTES["missing"]:
            expect(loc("#brRoute")).to_contain_text(desk)
        inspect("form")
        tap("#brNew button")
        expect(loc(".brThread")).to_contain_text(prior["job"], timeout=20000)
        expect(loc(".brThread")).to_contain_text("A newly observed gap <synthetic>")
        review(fleet_claims.OWNER, "acknowledge")
        first, second = fleet_claims.ROUTES["missing"]
        review(first, "confirm")
        expect(loc("#brDeskRole option")).to_have_count(1)
        expect(loc("#brDeskRole")).to_have_value(second)
        inspect("desk")
        close()
        for group in (first, second, "team/" + prior["team"]):
            loc("#brDesk").select_option(group)
            expect(loc("#brCases .brIssue")).to_have_count(1)
        tap("#brCases .brIssue")
        review(second, "confirm")
        expect(loc(".brRoute")).to_contain_text("Feedback only")
        expect(loc("#brRespond")).to_have_count(0)
        close()
        expect(loc(".brMetrics>div").nth(2)).to_contain_text("0 min")
        expect(loc("#brTeam")).to_contain_text("A newly observed gap <synthetic>")
        expect(loc("#brTeam")).to_contain_text("Partial release")
        expect(loc("#brTeam")).to_contain_text(duty["bemsids"][0])
        loc("#brFind").fill("nothing-here")
        expect(loc("#brTeam")).to_contain_text("No matching entries")
        loc("#brFind").fill("")
        tap("#brDiscover [data-index]")
        expect(loc("#brJob")).to_have_value(signal["job"])
        loc("#brNote").fill("Recorded prerequisite unavailable throughout")
        tap("#brNew button")
        expect(loc(".brThread")).to_contain_text("Recorded prerequisite", timeout=20000)
        review(first, "confirm")
        review(second, "confirm")
        expect(loc("#brDeskRole option")).to_have_text(
            [fleet_claims.OWNER, fleet_claims.INDEPENDENT]
        )
        review(fleet_claims.INDEPENDENT, "approve")
        expect(loc(".brRoute")).to_contain_text("Approved")
        close()
        page.reload()
        expect(loc("#brCases")).to_contain_text("Approved", timeout=20000)
        expect(loc(".brMetrics")).to_contain_text(str(signal["minutes"]) + " min")
        tap(".brMath summary")
        expect(loc(".brMath")).to_contain_text("100 ×")
        inspect("queue")
        with page.expect_download() as pending:
            tap("#brDownload")
        data = json.loads(pending.value.path().read_bytes())
        delay, gap = data["cases"]
        assert delay["relieved"] == signal["minutes"]
        assert gap["source"]["team"] == prior["team"] and gap["relieved"] == 0
        assert gap["observed_at"].endswith("T03:37+00:00")
        assert len(data["misses"]) == data["automatically_captured"]["missed"]
        assert all(x["capture"] for x in data["misses"])
        loc("#brScope").select_option("team:" + prior["team"])
        expect(loc('#brCases [data-case="1"]')).to_have_count(0)
        loc("#brScope").select_option("fgi:")
        expect(loc("#brCases")).to_contain_text("Approved")
        tap('[data-action="econ:results"]:visible')
        expect(loc(".brCompare")).to_contain_text(
            str(signal["minutes"]) + " min", timeout=25000
        )
        inspect("result")
        tap(".brCompare button")
        tap('#brCases [data-case="5"]')
        review(fleet_claims.INDEPENDENT, "reverse")
        close()
        expect(loc("#brCases")).to_contain_text("Reversed")
        expect(loc(".brMetrics>div").nth(2)).to_contain_text("0 min")
        for kind, role in (("material", "Shift lead"), ("search", "Manager")):
            tap("#brReport")
            loc("#brCause").select_option(kind)
            loc("#brBy").select_option(role)
            expect(loc("#brPerson")).to_have_count(0)
            expect(loc("#brRoute")).to_contain_text("Fulfillment")
            loc("#brNote").fill("Team reported " + kind)
            tap("#brNew button")
            expect(loc(".brThread")).to_contain_text(
                "Team reported " + kind, timeout=20000
            )
            review("Fulfillment", "confirm")
            expect(loc(".brRoute")).to_contain_text("Feedback only")
            close()
        loc("#brDesk").select_option("Fulfillment")
        expect(loc("#brCases .brIssue")).to_have_count(2)
        expect(loc("#brTeam")).to_contain_text("Team reported search")
        expect(loc(".brMetrics>div").nth(2)).to_contain_text("0 min")
        inspect("fulfillment")
        loc("#evCut").select_option("quiet")
        expect(loc("#brCases")).to_contain_text("No reports", timeout=25000)
        inspect("past")
        print(
            "PASS",
            engine,
            width,
            "all misses, partial release, feedback only, upstream team, delay review, score, export, reversal, Fulfillment, as-of",
            flush=True,
        )
    except Exception:
        print(
            "FAIL", engine, width, errors, loc(".error").all_text_contents(), flush=True
        )
        raise
    finally:
        page.close()


def shared(browser, engine, parent):
    """A local shared service must survive refresh, distinct browser contexts and stale writers."""
    from tempfile import TemporaryDirectory
    import workspace

    with ExitStack() as stack:
        root = Path(stack.enter_context(TemporaryDirectory(dir=parent)))
        server = stack.enter_context(
            workspace.serve("127.0.0.1", 0, root / "exercise.db")
        )
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        stack.callback(thread.join)
        stack.callback(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}/?cut=quiet&view=tracker#outlook"
        writers = []
        errors = []
        for width in (390, 1440, 768):
            page = browser.new_page(viewport={"width": width, "height": 860})
            stack.callback(page.close)
            writers.append(page)
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto(url)
            page.locator('[data-action="econ:cases-quiet"]').click(timeout=30000)
            expect(page.locator("#brOpening")).to_have_value("quiet", timeout=25000)
            expect(page.locator("#brSync")).to_contain_text("share this log")
        mechanic, lead, manager = writers

        def draft(page, role, kind):
            page.locator("#brReport").click()
            page.locator("#brBy").select_option(role)
            page.locator("#brCause").select_option(kind)
            page.locator("#brNote").fill("Synthetic observation by " + role)

        draft(lead, "Shift lead", "search")
        draft(mechanic, "Assigned mechanic", "material")
        mechanic.locator("#brNew button").click()
        expect(mechanic.locator(".brThread")).to_contain_text(
            "Assigned mechanic", timeout=25000
        )
        lead.locator("#brNew button").click()
        expect(lead.locator("#brNew .error")).to_contain_text("Refresh", timeout=25000)
        lead.locator('#drawer [aria-label="Close panel"]').click()
        lead.locator("#brRefresh").click()
        expect(lead.locator("#brTeam")).to_contain_text(
            "Synthetic observation by Assigned mechanic"
        )
        draft(lead, "Shift lead", "search")
        lead.locator("#brNew button").click()
        expect(lead.locator(".brThread")).to_contain_text("Shift lead", timeout=25000)
        manager.locator("#brRefresh").click()
        expect(manager.locator("#brTeam .brIssue")).to_have_count(2, timeout=25000)
        draft(manager, "Manager", "missing")
        manager.locator("#brNew button").click()
        expect(manager.locator(".brThread")).to_contain_text("Manager", timeout=25000)
        mechanic.reload()
        if "view=tracker" in mechanic.url:
            mechanic.locator('[data-action="econ:cases-quiet"]').click(timeout=30000)
        expect(mechanic.locator("#brOpening")).to_be_visible(timeout=25000)
        mechanic.locator("#brOpening").select_option("quiet")
        expect(mechanic.locator("#brTeam .brIssue")).to_have_count(3, timeout=25000)
        for role in fleet_claims.REPORTERS:
            expect(mechanic.locator("#brTeam")).to_contain_text(
                "Synthetic observation by " + role
            )
        mechanic.goto(url)
        mechanic.locator("#evMoment").select_option("480")
        mechanic.locator('[data-action="econ:close-reasons"]').click(timeout=25000)
        expect(mechanic.locator("#brTeam .brIssue")).to_have_count(3, timeout=25000)
        expect(mechanic.locator("#brOpening")).to_have_value("quiet")
        expect(mechanic.locator("#evCut")).to_have_value("busy")
        expect(mechanic.locator("#brLedger")).to_contain_text("without a report")
        assert not errors, errors
        print(
            "PASS",
            engine,
            "three clients, stale version rejection, shared reports, tracker close",
            flush=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--pilot", type=Path)
    options.add_argument("--connect", action="store_true")
    parser.add_argument(
        "--shared",
        action="store_true",
        help="Test a local SQLite server with three independent browsers",
    )
    args = parser.parse_args()
    with ExitStack() as stack:
        if args.pilot:
            from experiments.outlook_pilot import pilot

            stack.enter_context(
                patch.object(forward_release, "replay", return_value=pilot(args.pilot))
            )
        duty, prior, signal = example(forward_release.replay())
        if args.connect:
            import connect_review

            mount = "/content/demo-fgi"
            server = stack.enter_context(connect_review.serve(port=0, prefix=mount))
        else:
            mount = ""
            server = stack.enter_context(
                ThreadingHTTPServer(("127.0.0.1", 0), Rewritten)
            )
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        stack.callback(thread.join)
        stack.callback(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}{mount}"
        pw = stack.enter_context(sync_playwright())
        for engine in os.getenv("ENGINES", "chromium").split(","):
            exe = os.getenv(
                engine.upper(), "/usr/bin/chromium" if engine == "chromium" else None
            )
            with getattr(pw, engine).launch(executable_path=exe) as browser:
                if args.shared:
                    shared(browser, engine, None)
                for width in map(
                    int, os.getenv("WIDTHS", "320,390,768,1440").split(",")
                ):
                    exercise(browser, engine, width, url, duty, prior, signal)


if __name__ == "__main__":
    main()
