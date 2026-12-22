"""Read the actual static guide, file bundles and API documentation on phones and desktop."""

import argparse
from contextlib import ExitStack
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

from migration.dictionary import catalog
from workspace import WEB, schema, serve


def exercise(browser, engine, width, url, full, unpacked, index="/index.html"):
    page = browser.new_page(viewport={"width": width, "height": 844})
    page.set_default_timeout(10000 if full else 20000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "response",
        lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None,
    )
    if unpacked:

        def isolated(route):
            if route.request.url.startswith(url + "/"):
                return route.continue_()
            errors.append(("external URL", route.request.url))
            route.abort()

        page.route("**/*", isolated)

    def fit():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), (
            width,
            page.url,
        )

    def capture(what):
        if where := os.getenv("SCREENSHOTS"):
            out = Path(where)
            out.mkdir(exist_ok=True, parents=True)
            page.screenshot(path=out / f"{what}-{engine}-{width}.png")

    def download(selector, filename):
        with page.expect_download() as event:
            page.locator(selector).first.click()
        result = event.value
        assert result.failure() is None, result.failure()
        assert (
            hashlib.sha256(result.path().read_bytes()).digest()
            == hashlib.sha256((WEB / "guide" / filename).read_bytes()).digest()
        ), filename

    try:
        root = url if unpacked else url + "/guide"
        page.goto(root + index)
        expect(page.locator("h1")).to_have_text("From synthetic shifts to real data")
        expect(page.locator(".step:visible")).to_have_count(1)
        fit()
        capture("guide-home")
        if not unpacked and full:
            download("header [download]", "kiro-kit.zip")
        for label, detail in [
            ("Sun 22:00", "Pre-gate"),
            ("Mon 06:00", "Jan 27"),
            ("Mon 14:00", "Jan 09"),
            ("Mon 22:00", "Cleared"),
        ]:
            page.get_by_role("button", name=label, exact=True).click()
            expect(page.locator(".step:visible")).to_contain_text(detail)
            fit()
        page.get_by_text("Browse the dictionary", exact=True).click()
        expect(page.locator(".record:visible")).to_have_count(len(catalog))
        capture("guide-catalog")
        page.locator('[data-pick="SQLite"]').click()
        expect(page.locator(".record:visible")).to_have_count(12)
        expect(page.locator("#blocker-events")).to_be_visible()
        for key in ("publications", "reason-events", "outbox", "access-log"):
            expect(page.locator("#" + key)).to_be_visible()
        expect(
            page.locator(
                ".record:visible:not(#publications,#reason-events,#outbox,#access-log)"
            )
        ).to_have_count(8)
        page.locator("#find").fill("ETRAC")
        expect(page.locator("#empty")).to_be_visible()
        page.locator("#clear").click()
        suggested = "WEB_APP.FOCUS_FGI_ETRAC_PART_IMPACTS"
        page.locator("#find").fill(suggested)
        expect(page.locator("#etrac-impact")).to_be_visible()
        expect(page.locator("#model-job")).to_be_hidden()
        page.locator("#find").fill("actual_arrival")
        expect(page.locator("#etrac-impact")).to_be_visible()
        page.locator("#etrac-impact summary").click()
        expect(page.locator("#etrac-impact .info code")).to_have_text(suggested)
        expect(page.locator("#etrac-impact .fields")).to_contain_text("in hand")
        fit()
        page.locator("#etrac-impact .src a").click()
        expect(page).to_have_url(root + "/catalog.html#etrac-impact")
        page.reload()
        expect(page.locator("#etrac-impact .fields")).to_be_visible()
        fit()
        capture("guide-etrac")
        if full and not unpacked:
            download('a[href="mapping.csv"]', "mapping.csv")
        page.locator("#clear").click()
        page.locator('[data-filter="domain"]').select_option(
            label="Customer inspection"
        )
        page.locator("#expand").click()
        assert page.locator(".record[open]:visible").count() >= 5
        page.locator("#expand").click()
        expect(page.locator(".record[open]:visible")).to_have_count(0)
        if width < 931:
            page.locator(".mobile summary").click()
        page.locator("nav:visible a[href='discovery.html']").click()
        page.locator("#oracle-columns summary").click()
        fit()
        expect(page.locator("#oracle-columns pre")).to_contain_text("all_tab_columns")
        page.locator("#oracle-columns button").click()
        expect(page.locator("#toast")).to_contain_text("op")
        for stem in (
            "handoff",
            "integration",
            "ask-focus",
            "cutover",
            "connect",
            "api",
        ):
            page.goto(root + "/" + stem + ".html")
            fit()
            assert page.locator("main h2").count() >= 3, stem
            if stem == "handoff":
                page.locator('#posit a[href="connect.html#split"]').click()
                expect(page).to_have_url(root + "/connect.html#split")
                expect(page.locator("#split")).to_be_in_viewport()
                card = page.locator("#addresses .step:visible")
                expect(card).to_have_count(1)
                urls = card.locator("dd code").all_text_contents()
                assert len(urls) == 3
                assert page.evaluate(
                    """([ui, api, status]) =>
                    new URL(ui).origin === new URL(api).origin && ui !== api &&
                    new URL('api/v1/status', api).href === status &&
                    new URL('api/v1/status', ui).href !== status""",
                    urls,
                ), urls
                capture("guide-addresses")
                for label, suffix in (
                    ("Two hosts", "/backend/api/v1/status"),
                    ("One app", "/fgi/api/v1/outlook/dispatch?scene=busy"),
                    ("Two paths", "/fgi-api/api/v1/status"),
                ):
                    button = page.get_by_role("button", name=label, exact=True)
                    button.click()
                    expect(button).to_have_attribute("aria-pressed", "true")
                    expect(card).to_have_count(1)
                    expect(card).to_contain_text(suffix)
                    fit()
                page.get_by_role("button", name="Two hosts", exact=True).click()
                card.locator('a[href="#cors"]').click()
                expect(page.locator("#cors p").first).to_be_visible()
                expect(page.locator("#cors")).to_contain_text("CSRF")
                page.goto(root + "/handoff.html")
            if stem == "ask-focus":
                expect(page.locator("#llm")).to_contain_text("LLM_HANDOFF.md")
                expect(page.locator("#llm")).to_contain_text(
                    "ask_focus_eval.py --export"
                )
                if not unpacked and full:
                    download("#llm a[download]", "kiro-kit.zip")
            if full:
                page.evaluate(
                    "document.querySelectorAll('main details').forEach(d=>d.open=true)"
                )
                fit()
        if not unpacked:
            page.goto(url + "/api-docs/index.html")
        if full:
            page.evaluate(
                "document.querySelectorAll('.record').forEach(d=>d.open=false)"
            )
        expect(page.locator("#hosting")).to_contain_text("POSIT_API_HANDOFF.md")
        total = sum(k in v for v in schema()["paths"].values() for k in ("get", "post"))
        expect(page.locator(".record:visible")).to_have_count(total)
        page.locator('[data-filter="layer"]').select_option("POST")
        expect(page.locator(".record:visible")).to_have_count(4)
        for endpoint in ("reviews", "handoffs", "ask", "blocker-review"):
            expect(page.locator("#post-" + endpoint)).to_be_visible()
        page.locator("#clear").click()
        page.locator("#find").fill("/outlook/study")
        expect(page.locator("#get-outlook-study")).to_be_visible()
        page.locator("#get-outlook-study summary").click()
        expect(page.locator("#get-outlook-study .inside")).to_contain_text(
            "availability_revision"
        )
        expect(page.locator("#get-outlook-study .inside")).to_contain_text(
            "cohort=unseen"
        )
        fit()
        page.locator("#find").fill("/outlook/training")
        expect(page.locator("#get-outlook-training")).to_be_visible()
        page.locator("#get-outlook-training summary").click()
        expect(page.locator("#get-outlook-training .inside")).to_contain_text(
            "new_coverage"
        )
        fit()
        page.locator("#find").fill("/outlook/runtime")
        expect(page.locator("#get-outlook-runtime")).to_be_visible()
        page.locator("#get-outlook-runtime summary").click()
        expect(page.locator("#get-outlook-runtime .inside")).to_contain_text(
            "worst_board_s"
        )
        page.locator("#get-outlook-runtime .src a").click()
        fit()
        capture("guide-api")
        page.locator("#find").fill("/outlook/decisions")
        expect(page.locator("#get-outlook-decisions")).to_be_visible()
        page.locator("#get-outlook-decisions summary").click()
        expect(page.locator("#get-outlook-decisions .inside")).to_contain_text("panel")
        expect(page.locator("#service-lab")).to_be_visible()
        if full:
            download('a[href="service-openapi.json"]', "service-openapi.json")
        fit()
        if not unpacked and full:
            download("header [download]", "api-docs.zip")
        assert not errors, errors
        print(
            "PASS",
            engine,
            width,
            "isolated bundle" if unpacked else "served",
            "guide, catalog, queries, steps, Posit API paths, API",
            flush=True,
        )
    finally:
        page.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url")
    p.add_argument(
        "--bundle",
        action="store_true",
        help="Extract the kit to a temporary loopback-only static server and block external requests",
    )
    args = p.parse_args()
    with ExitStack() as ctx:
        tmp = Path(ctx.enter_context(TemporaryDirectory()))
        if args.bundle:
            with ZipFile(WEB / "guide" / "kiro-kit.zip") as kit:
                kit.extractall(tmp)
            server = ctx.enter_context(
                ThreadingHTTPServer(
                    ("127.0.0.1", 0),
                    partial(SimpleHTTPRequestHandler, directory=str(tmp)),
                )
            )
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            ctx.callback(thread.join)
            ctx.callback(server.shutdown)
            url = f"http://127.0.0.1:{server.server_port}"
        elif args.url:
            assert args.url.startswith(("https://", "http://127.0.0.1:"))
            url = args.url.rstrip("/")
        else:
            server = ctx.enter_context(serve("127.0.0.1", 0, tmp / "app.sqlite"))
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            ctx.callback(thread.join)
            ctx.callback(server.shutdown)
            url = f"http://127.0.0.1:{server.server_port}"
        pw = ctx.enter_context(sync_playwright())
        for engine in os.getenv("ENGINES", "chromium").split(","):
            exe = os.getenv(
                engine.upper(), "/usr/bin/chromium" if engine == "chromium" else None
            )
            proxy = os.getenv("HTTPS_PROXY") if url.startswith("https://") else None
            with getattr(pw, engine).launch(
                executable_path=exe, proxy={"server": proxy} if proxy else None
            ) as b:
                for width in map(
                    int, os.getenv("WIDTHS", "320,390,768,1440").split(",")
                ):
                    exercise(b, engine, width, url, True, args.bundle)


if __name__ == "__main__":
    main()
