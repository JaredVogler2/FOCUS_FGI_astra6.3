"""Rehearse the full synthetic report -> both engineers -> reviewer -> reversal loop."""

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
                return duty, prior
    raise AssertionError("No cross-team example")


def exercise(browser, engine, width, url, duty, prior):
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
        tap("#brMissing")
        loc("#brSearch").fill(duty["job"])
        loc("#brJob").select_option(duty["job"])
        loc("#brRef").fill(prior["job"])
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
        expect(loc("#brDeskRole")).to_have_value(fleet_claims.INDEPENDENT)
        review(fleet_claims.INDEPENDENT, "approve")
        expect(loc(".brRoute")).to_contain_text("Approved")
        close()
        page.reload()
        expect(loc("#brCases")).to_contain_text("Approved", timeout=20000)
        expect(loc(".brMetrics")).to_contain_text(str(duty["minutes"]) + " min")
        tap(".brMath summary")
        expect(loc(".brMath")).to_contain_text("100 ×")
        inspect("queue")
        with page.expect_download() as pending:
            tap("#brDownload")
        data = json.loads(pending.value.path().read_bytes())
        assert len(data["cases"]) == 1
        [c] = data["cases"]
        assert c["relieved"] == duty["minutes"] and c["source"]["team"] == prior["team"]
        loc("#brScope").select_option("team:" + prior["team"])
        expect(loc("#brCases")).to_contain_text("No reports")
        loc("#brScope").select_option("fgi:")
        expect(loc("#brCases")).to_contain_text("Approved")
        tap('[data-action="econ:results"]:visible')
        expect(loc(".brCompare")).to_contain_text(
            str(duty["minutes"]) + " min", timeout=25000
        )
        inspect("result")
        tap(".brCompare button")
        tap("#brCases .brIssue")
        review(fleet_claims.INDEPENDENT, "reverse")
        close()
        expect(loc("#brCases")).to_contain_text("Reversed")
        expect(loc(".brMetrics>div").nth(2)).to_contain_text("0 min")
        loc("#evCut").select_option("quiet")
        expect(loc("#brCases")).to_contain_text("No reports", timeout=25000)
        inspect("past")
        print(
            "PASS",
            engine,
            width,
            "dual review, upstream team, approval, score, export, scope, reversal, as-of",
            flush=True,
        )
    except Exception:
        print(
            "FAIL", engine, width, errors, loc(".error").all_text_contents(), flush=True
        )
        raise
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--pilot", type=Path)
    options.add_argument("--connect", action="store_true")
    args = parser.parse_args()
    with ExitStack() as stack:
        if args.pilot:
            from experiments.outlook_pilot import pilot

            stack.enter_context(
                patch.object(forward_release, "replay", return_value=pilot(args.pilot))
            )
        duty, prior = example(forward_release.replay())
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
                for width in map(
                    int, os.getenv("WIDTHS", "320,390,768,1440").split(",")
                ):
                    exercise(browser, engine, width, url, duty, prior)


if __name__ == "__main__":
    main()
