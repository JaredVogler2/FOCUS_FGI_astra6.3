"""Check the measured Quality view and the independent customer-only document."""

import argparse
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from check_hosted import Rewritten


def exercise(browser, engine, width, url, timeline):
    phone = width < 681
    ctx = browser.new_context(
        viewport={"width": width, "height": 875},
        has_touch=phone,
        is_mobile=phone and engine != "firefox",
        timezone_id="Asia/Tokyo",
    )
    ctx.set_default_timeout(30000)
    page, outside = ctx.new_page(), ctx.new_page()
    loc = page.locator
    issues, requests = [], []
    for p in (page, outside):
        p.on("pageerror", lambda exc: issues.append(str(exc)))
        p.on(
            "response",
            lambda r: issues.append((r.status, r.url))
            if r.status >= 400 and not r.url.endswith("favicon.ico")
            else None,
        )
    outside.on("request", lambda r: requests.append(urlsplit(r.url).path))

    def capture(p, stage):
        wide = p.evaluate(
            """()=>[document.documentElement,...document.querySelectorAll('main,.evViews,.fq,.fqFilters,.fqWindow,.fqStats,.fqCard,summary')].filter(n=>n.clientWidth && n.scrollWidth>n.clientWidth+1).map(n=>[n.className,n.clientWidth,n.scrollWidth])"""
        )
        assert not wide and not issues, (wide, issues)
        if os.getenv("SCREENSHOTS") and engine == "chromium":
            root = Path(os.environ["SCREENSHOTS"])
            root.mkdir(parents=True, exist_ok=True)
            p.screenshot(path=root / f"{timeline}-{stage}-{width}.png")

    def snapshot(cut, phase):
        loc("#evCut").select_option(cut)
        expect(loc("#fqPanel .fqStage").first).to_have_text(phase, timeout=35000)
        expect(loc("#fqScope")).to_have_value("team:qa")

    try:
        page.goto(url + "/?cut=busy&view=inspections&scope=team%3Aqa#" + timeline)
        expect(loc(".fqCard")).to_have_count(18, timeout=35000)
        expect(loc(".fqCard").first).to_contain_text(
            "12 issued · 12 open · 18 reserved"
        )
        expect(loc(".fqHeader")).to_contain_text("Jan 2, 06:00 ET")
        expect(loc("#fqScope")).to_have_value("team:qa")
        loc("#evAsk").click()
        loc('[data-action="query:Customer inspections"]').click()
        expect(loc("#conversation")).to_contain_text(
            "18 baseline inspections", timeout=30000
        )
        expect(loc('#conversation [data-action="econ:inspections"]')).to_be_visible()
        loc("#ask input").fill("Revalidation for A06 CHECK-01")
        loc("#ask input").press("Enter")
        expect(loc("#conversation")).to_contain_text(
            "12 issued, 12 open, 18 reserved", timeout=30000
        )
        expect(loc("#conversation")).to_contain_text("not yet eligible")
        loc('#conversation [data-action="econ:inspections"]').last.click()
        expect(loc("#drawer")).not_to_be_visible()
        expect(loc("#fqScope")).to_have_value("team:qa")
        loc("#fqPlane").select_option("A06")
        expect(loc(".fqCard")).to_have_count(9)
        loc("#fqMode").select_option("issues")
        expect(loc(".fqCard")).to_have_count(1)
        loc("#fqSearch").fill("A06-CI-00")
        expect(loc(".fqCard")).to_have_count(1)
        loc(".fqCard summary").first.click()
        expect(loc(".fqCard li")).to_have_count(12)
        loc(".fqCard").first.scroll_into_view_if_needed()
        capture(page, "quality")
        loc(".fqCard li button").first.click()
        expect(loc("#drawer")).to_contain_text("A06-CI-", timeout=20000)
        loc('#drawer [aria-label="Close panel"]').click()
        target = loc("#fqShare").get_attribute("href")
        assert target == "./visits.html?cut=busy&timeline=" + timeline
        outside.goto(url + target[1:])
        expect(outside.locator(".fqCard")).to_have_count(18, timeout=30000)
        expect(outside.locator("#visitCut")).to_contain_text("Jan 2, 06:00 ET")
        outside.locator("#visitPlane").select_option("A06")
        outside.locator("#visitMode").select_option("recorded")
        expect(outside.locator(".fqCard")).to_have_count(1)
        expect(outside.locator(".fqCard")).to_contain_text("Recorded")
        outside.locator("#visitPlane").select_option("")
        outside.locator("#visitMode").select_option("firm")
        outside.locator("#visitPrev").click()
        expect(outside.locator("#visitCut")).to_contain_text(
            "Jan 1, 22:00 ET", timeout=35000
        )
        expect(outside.locator(".fqCard").first).to_contain_text("On shift board")
        capture(outside, "visits")
        markup = outside.locator("body").inner_text()
        assert all(
            s not in markup
            for s in ("SIM-", "A06-CI-", "BEMSID", "CHECK-", "penalty", "crew")
        )
        allowed = {
            "visits.html",
            "visits.js",
            "fleet-inspections.css",
            "favicon.ico",
            "api/v1/" + timeline + "/visits",
        }
        base = urlsplit(url).path
        assert all(r.removeprefix(base).lstrip("/") in allowed for r in requests), (
            requests
        )
        loc("#fqSearch").fill("")
        loc("#fqMode").select_option("all")
        snapshot("late", "Write-up open")
        expect(loc(".fqCard").first).to_contain_text("12 issued · 7 open · 18 reserved")
        snapshot("removal", "Address findings")
        expect(loc(".fqCard").first).to_contain_text("12 issued · 7 open · 0 reserved")
        expect(loc(".fqCard").first).to_contain_text("18 unused estimates released")
        snapshot("fallback", "Ready to revalidate")
        snapshot("recovery", "Ready to close")
        expect(loc(".fqCard").first.locator(".fqStatus.recorded")).to_have_count(2)
        loc("#fqScope").select_option("mbu:Assembly")
        expect(loc("#fqPanel")).not_to_have_attribute(
            "aria-busy", "true", timeout=30000
        )
        expect(loc(".fqCard").first).to_contain_text("Ready to close")
        capture(page, "released")
        print(
            "PASS",
            timeline,
            engine,
            width,
            "initial tags, release gate, windows, scope, customer isolation",
            flush=True,
        )
    finally:
        ctx.close()


def main(probe=exercise, description=__doc__):
    parser = argparse.ArgumentParser(description=description)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--url")
    options.add_argument("--connect", action="store_true")
    parser.add_argument("--control", action="store_true")
    args = parser.parse_args()
    with ExitStack() as group:
        if args.url:
            url = args.url.rstrip("/")
        else:
            if args.connect:
                import connect_review

                mount = "/content/ci"
                server = group.enter_context(connect_review.serve(port=0, prefix=mount))
            else:
                mount = ""
                server = group.enter_context(
                    ThreadingHTTPServer(("127.0.0.1", 0), Rewritten)
                )
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            group.callback(thread.join)
            group.callback(server.shutdown)
            url = f"http://127.0.0.1:{server.server_port}{mount}"
        pw = group.enter_context(sync_playwright())
        for engine in os.getenv("ENGINES", "chromium").split(","):
            executable = os.getenv(
                engine.upper(), "/usr/bin/chromium" if engine == "chromium" else None
            )
            proxy = os.getenv("HTTPS_PROXY") if url.startswith("https://") else None
            with getattr(pw, engine).launch(
                executable_path=executable, proxy={"server": proxy} if proxy else None
            ) as browser:
                for width in map(
                    int, os.getenv("WIDTHS", "320,390,768,1440").split(",")
                ):
                    probe(
                        browser,
                        engine,
                        width,
                        url,
                        "economics" if args.control else "outlook",
                    )


if __name__ == "__main__":
    main()
