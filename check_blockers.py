"""Rehearse team logging, non-excusable feedback and reviewed relief on a known delay."""

import argparse
from contextlib import ExitStack
import csv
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


def example(m, timeline="outlook"):
    result = fleet_claims.evaluate(
        m,
        dict(timeline=timeline, scene="busy", plan_id=m.row("busy")["plan_id"]),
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


def exercise(browser, engine, width, url, duty, prior, signal, timeline="outlook"):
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

    def report_csv():
        with page.expect_download() as download:
            tap("#brPacket")
        assert download.value.suggested_filename.startswith("synthetic-review-queue-")
        with download.value.path().open(encoding="utf-8", newline="") as saved:
            return list(csv.DictReader(saved))

    def close():
        tap('#drawer [aria-label="Close panel"]')
        expect(loc("#drawer")).not_to_be_visible()

    try:
        page.goto(url + "/?cut=busy&view=blockers#" + timeline)
        expect(loc("#brOpening")).to_have_value("quiet", timeout=30000)
        expect(loc("#brSync")).to_contain_text("Only this tab")
        expect(loc("#brCases")).to_contain_text("No reports")
        expect(loc("#brPacket")).to_be_disabled()
        tap("#brSwitch")
        expect(loc("#brOpening")).to_have_value("busy")
        expect(loc("#brSwitch")).to_contain_text("See last close")
        expect(loc("#brGoNeeds")).to_have_count(0)
        inspect("active")
        tap("#brReport")
        expect(loc("#brNew")).to_contain_text("Open")
        close()
        tap("#brSwitch")
        expect(loc("#brOpening")).to_have_value("quiet")
        expect(loc("#brDiscover [data-index]").first).to_be_visible()
        tap("#brGoNeeds")
        expect(loc("#brBucket")).to_have_value("needed")
        expect(loc("#brMisses")).to_contain_text("Needs a reason")
        tap("#brGoSignal")
        expect(loc("#brBucket")).to_have_value("signal")
        expect(loc("#brMisses")).to_contain_text("Signal only")
        tap("#brDiscover [data-index]")
        expect(loc("#brCause")).to_have_value("delay")
        close()
        expect(loc("#brTeam")).to_contain_text("No matching entries")
        expect(loc("#brLedger")).to_contain_text("without a report")
        loc("#brBucket").select_option("signal")
        loc("#brNeedle").fill(signal["job"])
        expect(loc("#brMisses")).to_contain_text(signal["delayed"][0]["job"])
        tap("#brMissing")
        loc("#brSearch").fill(duty["bemsids"][0])
        expect(loc("#brJob option[value='" + duty["job"] + "']")).to_have_count(1)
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
        tap("#brGoQueue")
        expect(loc("#brQueueMode")).to_have_value("waiting")
        loc("#brDesk").select_option(first)
        expect(loc("#brActionCount")).to_have_text("0 pending")
        expect(loc("#brPacket")).to_be_disabled()
        loc("#brDesk").select_option(second)
        expect(loc("#brActionCount")).to_have_text("1 pending")
        (missing,) = report_csv()
        assert missing["Desk filter"] == second and missing["Waiting for"] == second
        assert (
            missing["Job key"] == duty["job"]
            and missing["Predecessor SOI or reference"] == prior["job"]
        )
        assert (
            missing["Feedback only"] == "Yes"
            and missing["Verified relief minutes"] == "0"
        )
        assert missing["Upstream acknowledgment"] == "Acknowledged"
        assert missing["Release observation"] == "Partial release"
        assert missing["Routed to"] == " | ".join((first, second))
        assert missing["Note"] == "A newly observed gap <synthetic>"
        inspect("waiting")
        loc("#brQueueMode").select_option("all")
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
        tap("#brGoTeam")
        expect(loc("#brRange")).to_have_value("shift")
        loc("#brFind").fill("nothing-here")
        expect(loc("#brTeam")).to_contain_text("No matching entries")
        tap("#brRefresh")
        expect(loc("#brView")).not_to_have_attribute("aria-busy", "true")
        expect(loc("#brFind")).to_have_value("nothing-here")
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
        assert data["synthetic"] and data["cutoff"] and data["revision"]
        assert data["timeline"] == timeline
        assert data["score"]["adjusted"]["E"] == signal["minutes"]
        assert data["score"]["raw"]["P"] == data["score"]["adjusted"]["P"]
        delay, gap = data["cases"]
        assert delay["relieved"] == signal["minutes"]
        assert gap["source"]["team"] == prior["team"] and gap["relieved"] == 0
        assert gap["observed_at"].endswith("T03:37+00:00")
        assert len(data["misses"]) == data["automatically_captured"]["missed"]
        assert all(x["capture"] for x in data["misses"])
        # A second observer saw an operation release after midnight. Keep the
        # original review and require an explicit reversal for prior relief.
        tap('#brCases [data-case="5"]')
        tap(".brUpdate summary")
        loc("#brBy").select_option("Shift lead")
        loc("#brRelease").select_option("partial")
        loc("#brWhen").fill("06:00")
        loc("#brNote").fill("+Step released before midnight")
        tap("#brObserve button")
        expect(loc("#brObserve .error")).to_contain_text("during shift 3")
        expect(loc("#brWindow")).to_contain_text("Jan 1 22:00 to Jan 2 06:00 ET")
        loc("#brWhen").fill("00:30")
        expect(loc("#brObserve .error")).to_be_empty()
        loc("#brNote").fill("+Step released after midnight")
        inspect("observation")
        tap("#brObserve button")
        expect(loc(".brThread")).to_contain_text("Added observation", timeout=25000)
        expect(loc(".brRoute")).to_contain_text("Recheck")
        close()
        expect(loc("#brTeam .brIssue")).to_have_count(3)
        loc("#brFind").fill("released after")
        expect(loc("#brTeam .brIssue")).to_have_count(1)
        expect(loc("#brTeam")).to_contain_text("Shift lead")
        expect(loc("#brTeam")).to_contain_text("Review #5")
        loc("#brFind").fill("")
        loc("#brDesk").select_option(fleet_claims.INDEPENDENT)
        loc("#brQueueMode").select_option("waiting")
        expect(loc("#brCases")).to_contain_text("Recheck approval")
        (conflict,) = report_csv()
        assert conflict["Team observations"] == "2"
        assert conflict["Latest observed UTC"].endswith("T05:30+00:00")
        assert conflict["Latest note"] == "'+Step released after midnight"
        assert conflict["Approval needs recheck"] == "Yes"
        assert conflict["Verified relief minutes"] == str(signal["minutes"])
        loc("#brDesk").select_option("")
        loc("#brQueueMode").select_option("all")
        loc("#brScope").select_option("team:" + prior["team"])
        expect(loc('#brCases [data-case="1"]')).to_have_count(0)
        loc("#brScope").select_option("fgi:")
        expect(loc("#brCases")).to_contain_text("Recheck approval")
        tap('[data-action="econ:results"]:visible')
        expect(loc(".brCompare")).to_contain_text(
            str(signal["minutes"]) + " min", timeout=25000
        )
        expect(loc(".brCompare")).to_contain_text("Recheck approved relief")
        inspect("result")
        missing = sum(1 for x in data["misses"] if not x["reports"])
        assert missing > 0
        expect(loc(".brHandoff summary")).to_contain_text(
            f"{missing:,} without a team report"
        )
        tap(".brHandoff summary")
        expect(loc(".brHandoff li")).to_have_count(1)
        expect(loc(".brHandoff")).to_contain_text("Shift 3")
        inspect("followup")
        tap(".brHandoff button")
        expect(loc("#brOpening")).to_have_value(data["opening"])
        expect(loc("#brBucket")).to_have_value("automatic")
        expect(loc("#brBucket option:checked")).to_contain_text(f"{missing:,}")
        expect(loc("#brBucket")).to_be_in_viewport()
        expect(loc("#brLedger")).to_be_focused()
        inspect("no-report")
        tap('[data-action="econ:results"]:visible')
        expect(loc(".brCompare")).to_contain_text("Recheck approved relief")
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
            loc("#brNote").fill("=Team reported " + kind)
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
        loc("#brQueueMode").select_option("waiting")
        expect(loc("#brCases .brIssue")).to_have_count(0)
        loc("#brQueueMode").select_option("done")
        packet = report_csv()
        assert len(packet) == 2 and {r["Reason"] for r in packet} == {
            "Missing part or kit",
            "Time spent searching",
        }
        assert all(
            r["Routed to"] == "Fulfillment"
            and not r["Waiting for"]
            and r["Note"].startswith("'=Team reported")
            and r["Verified relief minutes"] == "0"
            for r in packet
        )
        expect(loc(".brMetrics>div").nth(2)).to_contain_text("0 min")
        inspect("fulfillment")
        if width == 390:
            for serial in range(4):
                tap("#brReport")
                loc("#brCause").select_option("material")
                loc("#brRef").fill(f"000{serial}")
                loc("#brNote").fill("Synthetic part reference")
                tap("#brNew button")
                expect(loc(".brThread")).to_contain_text(
                    "Synthetic part reference", timeout=20000
                )
                close()
            loc("#brDesk").select_option("Fulfillment")
            expect(loc("#brCases [data-case]")).to_have_count(5)
            expect(loc("#brActionCount")).to_have_text("4 pending")
            tap('#brCases [data-step="1"]')
            expect(loc("#brCases [data-case]")).to_have_count(1)
            packet = report_csv()
            assert len(packet) == 6 and len({row["Report"] for row in packet}) == 6
            assert [row["Predecessor SOI or reference"] for row in packet[:4]] == [
                f"'000{i}" for i in range(4)
            ]
            loc("#brQueueMode").select_option("waiting")
            waiting = report_csv()
            assert len(waiting) == 4 and all(
                r["Waiting for"] == "Fulfillment" for r in waiting
            )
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


def shared(browser, engine, parent, timeline="outlook"):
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
        url = (
            f"http://127.0.0.1:{server.server_port}/?cut=quiet&view=tracker#{timeline}"
        )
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
        lead.locator("#brNew .brRetry").click()
        expect(lead.locator("#brNew .brRetry")).to_contain_text("Nothing was sent")
        expect(lead.locator("#brNote")).to_have_value(
            "Synthetic observation by Shift lead"
        )
        expect(lead.locator("#brCause")).to_have_value("search")
        expect(lead.locator("#brTeam")).to_contain_text(
            "Synthetic observation by Assigned mechanic"
        )
        expect(lead.locator("#brTeam .brIssue")).to_have_count(1)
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
        mechanic.locator("#brTeam .brIssue").first.click()
        mechanic.locator(".brUpdate summary").click()
        mechanic.locator("#brPerson").select_option(index=1)
        mechanic.locator("#brWhen").fill("01:18")
        mechanic.locator("#brRelease").select_option("partial")
        mechanic.locator("#brNote").fill("Another observation from the crew")
        reporter = mechanic.locator("#brPerson").input_value()
        manager.locator(".brUpdate summary").click()
        manager.locator("#brBy").select_option("Manager")
        manager.locator("#brNote").fill("Manager saw another step")
        manager.locator("#brObserve button").click()
        expect(manager.locator(".brEvent").last).to_contain_text(
            "Manager saw another step"
        )
        mechanic.locator("#brObserve button").click()
        expect(mechanic.locator("#brObserve .error")).to_contain_text("Refresh")
        mechanic.locator("#brObserve .brRetry").click()
        expect(mechanic.locator("#brObserve .brRetry")).to_contain_text(
            "Nothing was sent"
        )
        expect(mechanic.locator(".brEvent").last).to_contain_text(
            "Manager saw another step"
        )
        expect(mechanic.locator("#brPerson")).to_have_value(reporter)
        expect(mechanic.locator("#brWhen")).to_have_value("01:18")
        expect(mechanic.locator("#brRelease")).to_have_value("partial")
        expect(mechanic.locator("#brNote")).to_have_value(
            "Another observation from the crew"
        )
        mechanic.locator("#brObserve button").click()
        expect(mechanic.locator(".brEvent").last).to_contain_text(
            "Another observation", timeout=25000
        )
        for reader in (lead, manager):
            reader.locator('#drawer [aria-label="Close panel"]').click()
            reader.locator("#brRefresh").click()
            expect(reader.locator("#brTeam .brIssue")).to_have_count(5, timeout=25000)
            expect(reader.locator("#brTeam .brIssue").first).to_contain_text(
                "Another observation"
            )
            expect(reader.locator("#brCases .brIssue")).to_have_count(3)
        mechanic.goto(url)
        mechanic.locator("#evMoment").select_option("480")
        mechanic.locator('[data-action="econ:close-reasons"]').click(timeout=25000)
        expect(mechanic.locator("#brTeam .brIssue")).to_have_count(5, timeout=25000)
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
    options.add_argument(
        "--url", help="URL of a synthetic hosted review with tab-only storage"
    )
    parser.add_argument(
        "--control",
        action="store_true",
        help="Use the 50,000-job arrivals-only control",
    )
    parser.add_argument(
        "--shared",
        action="store_true",
        help="Test a local SQLite server with three independent browsers",
    )
    args = parser.parse_args()
    if args.pilot and args.control:
        parser.error("The 9,000-job browser pilot only supplies the ECD timeline")
    if args.url and args.shared:
        parser.error("Use --shared for the local SQLite exercise only")
    with ExitStack() as stack:
        if args.pilot:
            from experiments.outlook_pilot import pilot

            stack.enter_context(
                patch.object(forward_release, "replay", return_value=pilot(args.pilot))
            )
        if args.control:
            from fleet_release import replay

            timeline = "economics"
            model = replay()
        else:
            timeline = "outlook"
            model = forward_release.replay()
        duty, prior, signal = example(model, timeline)
        if args.url:
            url = args.url.rstrip("/")
        else:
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
            proxy = os.getenv("HTTPS_PROXY") if url.startswith("https://") else None
            with getattr(pw, engine).launch(
                executable_path=exe, proxy={"server": proxy} if proxy else None
            ) as browser:
                if args.shared:
                    shared(browser, engine, None, timeline)
                for width in map(
                    int, os.getenv("WIDTHS", "320,390,768,1440").split(",")
                ):
                    exercise(browser, engine, width, url, duty, prior, signal, timeline)


if __name__ == "__main__":
    main()
