"""Verify historical run analytics, cutoff, phone navigation and raw CSV export."""

import argparse
from contextlib import ExitStack
import csv
from math import isclose
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright
import forward_release
import fleet_release
from fleet_source import SCENES
from run_times import KEYS
from workspace import serve


def exercise(browser, engine, width, url, timeline, release=None):
    model = (
        forward_release.replay() if timeline == "outlook" else fleet_release.replay()
    )
    phone = width < 681
    page = browser.new_page(
        viewport={"width": width, "height": 880 if phone else 1000},
        timezone_id="Asia/Tokyo",
        is_mobile=phone and engine != "firefox",
        has_touch=phone,
    )
    page.set_default_timeout(40000)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on(
        "response",
        lambda r: errors.append((r.status, r.url))
        if r.status >= 400 and not r.url.endswith("favicon.ico")
        else None,
    )
    loc = page.locator

    def click(selector):
        target = loc(selector).first
        target.tap() if phone else target.click()

    def fit():
        wide = page.evaluate("""()=>[document.documentElement,...document.querySelectorAll('main, #service, .panel, #columns, .run, .finish, .stage summary, .runHeading')]
                .filter(x=>x.clientWidth && x.scrollWidth>x.clientWidth+1)
                .map(x=>[x.nodeName,x.className,x.clientWidth,x.scrollWidth])""")
        assert not wide and not errors, (engine, width, wide, errors)

    def capture(label, full=False):
        if os.getenv("SCREENSHOTS") and engine == "chromium":
            target = Path(os.environ["SCREENSHOTS"])
            target.mkdir(parents=True, exist_ok=True)
            page.screenshot(
                path=target / f"analytics-{label}-{width}.png", full_page=full
            )

    def chosen(scene):
        r = model.row(scene)
        expect(loc("#boardSeconds")).to_have_text(
            f"{r['board_s']:.2f} s", timeout=20000
        )
        expect(loc("#forecastSeconds")).to_have_text(f"{r['forecast_s']:.2f} s")
        expect(loc("#flow .tag")).to_have_text(
            "Within 15 min"
            if r["ordinary"]
            else "Initial build"
            if scene == "initial"
            else "Recovery"
        )
        expect(loc("#detail .stage")).to_have_count(8)
        expect(loc("#detail .ready")).to_contain_text(f"{r['display_rows']:,} rows")
        expect(loc("#lineage")).to_contain_text(r["plan_id"])
        address = urlsplit(page.url)
        assert address.path == urlsplit(url).path + "/analytics", address
        assert parse_qs(address.query) == {"cut": [scene], "timeline": [timeline]}
        expect(loc("#back")).to_have_attribute("href", f"./?cut={scene}#{timeline}")
        fit()

    try:
        page.goto(url + "/?cut=busy#" + timeline)
        if timeline == "outlook":
            click('[data-action="econ:timing"]')
        else:
            click('[data-action="econ:evidence"]')
            timing = urlsplit(url).path + "/analytics?cut=busy&timeline=economics"
            click(f'#evBody a[href="{timing}"]')
        expect(loc("h1")).to_have_text("Run times", timeout=40000)
        chosen("busy")
        expect(loc("#service")).to_contain_text("5 of 5")
        expect(loc("#runs button")).to_have_count(7)
        expect(loc("#source")).to_contain_text(f"{model.size:,} jobs")
        capture("runs", True)
        expect(loc("#lineage")).to_contain_text(model.run_info["commit"])
        source, _, commit = (release or "").partition("/")
        if release:
            expect(loc("#build")).to_contain_text(commit[:8])
            click("#build")
            expect(loc("#deployment code")).to_have_text(commit)
            expect(loc("#deployment")).to_be_visible()
            fit()
            click("#identifiers summary")
        elif url.startswith("http://127.0.0.1:"):
            expect(loc("#build")).to_be_hidden()
            expect(loc("#deployment")).to_contain_text("unavailable")
        click("[data-phase=collection] summary")
        expect(loc("[data-phase=collection] p")).to_contain_text("aircraft files")
        click("[data-phase=solver] summary")
        expect(loc("[data-phase=solver] p")).to_contain_text("first verified candidate")
        fit()
        if phone:
            loc("#jump").select_option("quiet")
        else:
            click('[data-run="quiet"]')
        chosen("quiet")
        expect(loc(".runHeading")).to_contain_text("Jan 2 · Shift 3")
        expect(loc("#flow .caption")).to_contain_text("Jan 1, 2031, 22:00 ET")
        loc("#filter").select_option("exception")
        expect(loc("#runs button")).to_have_count(2)
        click('[data-run="initial"]')
        chosen("initial")
        loc("#filter").select_option("normal")
        expect(loc("#runs button")).to_have_count(5)
        click('[data-run="fallback"]')
        chosen("fallback")
        expect(loc(".fallback")).to_contain_text("included")
        page.reload()
        chosen("fallback")
        if phone:
            loc("#flow").evaluate("el=>el.scrollIntoView({block:'start'})")
        capture("fallback")
        loc("#filter").select_option("3")
        expect(loc("#runs button")).to_have_count(2)
        click('[data-run="removal"]')
        chosen("removal")
        with page.expect_download() as pending:
            click("#csv")
        with pending.value.path().open() as handle:
            records = list(csv.DictReader(handle))
        assert len(records) == len(SCENES)
        for key, item in zip(SCENES, records, strict=True):
            r = model.row(key)
            assert item["scene"] == key and item["plan_id"] == r["plan_id"]
            assert item["measurement_commit"] == model.run_info["commit"]
            if release or url.startswith("http://127.0.0.1:"):
                assert item["app_commit"] == commit and item["app_source"] == source
            assert item["passed"] == ("" if not r["ordinary"] else "true")
            for end, keys in [("board_s", KEYS[:-1]), ("forecast_s", KEYS)]:
                assert float(item[end]) == r[end]
                assert isclose(
                    sum(float(item[k + "_duration_s"]) for k in keys),
                    r[end],
                    abs_tol=1e-5,
                )
        click("#back")
        expect(loc("#evCut")).to_have_value("removal", timeout=30000)
        assert page.url == url + "/?cut=removal#" + timeline
        click("#evAsk")
        click('[data-action="query:Run times for this shift"]')
        expect(loc("#conversation")).to_contain_text(
            "Collection and validation", timeout=15000
        )
        expect(loc("#conversation")).to_contain_text(
            f"{model.row('removal')['board_s']:.2f} seconds"
        )
        fit()
        print(
            "PASS",
            timeline,
            engine,
            width,
            "all shift timings, fallback, filters, CSV, plan link and Ask FOCUS",
            flush=True,
        )
    except Exception:
        capture("failure", True)
        print("ERROR", engine, width, errors, flush=True)
        raise
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--timeline", choices=("outlook", "economics"), default="outlook"
    )
    parser.add_argument("--pilot", type=Path)
    host = parser.add_mutually_exclusive_group()
    host.add_argument("--url")
    host.add_argument(
        "--connect",
        action="store_true",
        help="Check the nested Connect gateway with a synthetic bundle marker",
    )
    parser.add_argument(
        "--release", help="Expected source/commit reported by this deployment"
    )
    args = parser.parse_args()
    if args.connect and args.release:
        parser.error("The Connect rehearsal provides its own synthetic build marker")
    with ExitStack() as ctx:
        if args.pilot:
            from experiments.outlook_pilot import pilot

            assert args.timeline == "outlook"
            ctx.enter_context(
                patch.object(forward_release, "replay", return_value=pilot(args.pilot))
            )
        if args.url:
            assert args.url.startswith("https://")
            url = args.url.rstrip("/")
        else:
            mount = "/content/demo-fgi" if args.connect else ""
            if mount:
                import connect_review

                args.release = "connect-bundle/" + "bd" * 20
                ctx.enter_context(
                    patch.object(connect_review, "BUNDLE_RELEASE", args.release)
                )
                server = ctx.enter_context(connect_review.serve(port=0, prefix=mount))
            else:
                tmp = ctx.enter_context(TemporaryDirectory())
                server = ctx.enter_context(
                    serve("127.0.0.1", 0, Path(tmp) / "app.sqlite")
                )
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            ctx.callback(thread.join)
            ctx.callback(server.shutdown)
            url = f"http://127.0.0.1:{server.server_port}{mount}"
        pw = ctx.enter_context(sync_playwright())
        for engine in os.getenv("ENGINES", "chromium").split(","):
            exe = os.getenv(
                engine.upper(), "/usr/bin/chromium" if engine == "chromium" else None
            )
            proxy = (
                (os.getenv("HTTPS_PROXY") or os.getenv("https_proxy"))
                if args.url
                else None
            )
            with getattr(pw, engine).launch(
                executable_path=exe, proxy={"server": proxy} if proxy else None
            ) as browser:
                for width in map(
                    int, os.getenv("WIDTHS", "320,390,768,1440").split(",")
                ):
                    exercise(browser, engine, width, url, args.timeline, args.release)


if __name__ == "__main__":
    main()
