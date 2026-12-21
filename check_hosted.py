"""Exercise Vercel-style routing, mobile navigation and isolated trial feedback."""

import argparse
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from unittest.mock import patch
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright

import forward_release
from api.index import handler


class Rewritten(handler):
    def handle_api(self, post):
        url = urlsplit(self.path)
        if url.path.startswith("/api/v1/") or url.path in {
            "/agents",
            "/agents/fgi-guide",
            "/openapi.json",
            "/ping",
            "/runs",
        }:
            self.path = (
                "/api/index?__fgi_path="
                + url.path[1:]
                + ("&" + url.query if url.query else "")
            )
        super().handle_api(post)


def exercise(browser, engine, width, url, count, hosted):
    mobile = width < 681
    sizes = []
    errors = []
    routes = []

    def fresh():
        page = browser.new_page(
            viewport=dict(width=width, height=870),
            is_mobile=mobile and engine != "firefox",
            has_touch=mobile,
            timezone_id="Asia/Tokyo",
        )
        page.set_default_timeout(45000)
        page.on("pageerror", lambda e: errors.append(str(e)))

        def observe(r):
            path = urlsplit(r.url).path
            routes.append(path)
            if r.status >= 400 and path != "/favicon.ico":
                errors.append((r.status, path))
            sizes.append(int(r.headers.get("content-length", "0")))

        page.on("response", observe)
        return page

    page = fresh()
    loc = page.locator

    def click(query):
        el = loc(query).first
        el.tap() if mobile else el.click()

    def fit():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors, errors

    try:
        page.goto(url + "/")
        expect(loc("h1")).to_have_text("Fleet plan", timeout=45000)
        expect(loc("#uiTrial")).to_contain_text("9,000 jobs")
        expect(loc("#fpSignal")).to_contain_text("2031-02-12")
        expect(loc("#fpSignal")).to_contain_text("Jan 23, 06:00 ET")
        assert page.url.endswith("/?cut=busy#outlook"), page.url
        # An empty tab should not need to fetch two known empty lists.
        assert not set(routes).intersection(
            {"/api/v1/reviews", "/api/v1/handoffs", "/api/v1/demo-journal"}
        ), routes
        fit()
        click("#fpSignal button")
        click('[data-impact="SIM-LONG"] .fpRelated')
        expect(loc("#fpLinked")).to_contain_text("Also waiting on A29 · open review")
        fit()
        click('[aria-label="Close panel"]')
        page.goto(url + "/?cut=busy&view=parts#outlook")
        expect(loc(".fpChosen").first).to_contain_text("Jan 23, 06:00 ET")
        check = page.request.get(url + "/api/v1/outlook?scene=busy")
        assert check.ok and check.json()["placed"] == count
        assert check.headers.get("x-fgi-workspace") == "synthetic-tab"
        plan_id = check.json()["plan_id"]
        assert (
            page.request.get(url + "/api/v1/outlook/dispatch?scene=busy").json()["id"]
            == plan_id
        )
        board = page.request.get(url + "/api/v1/outlook/board?scene=busy")
        assert board.ok and plan_id in board.text() and "2031-02-12" in board.text()
        assert page.request.get(url + "/openapi.json").ok
        assert page.request.get(url + "/agents").ok
        assert page.request.get(url + "/ping").ok
        page.goto(url + "/customer")
        expect(loc("h1")).to_have_text("Customer lookahead")
        assert "u/h" not in loc("body").inner_text()
        page.goto(url + "/#overview")
        expect(loc("h1")).to_have_text("Shift overview")
        fit()
        # All interactions below are synthetic and private to the test tab.
        page.goto(url + "/#dispatch")
        click("[data-action=pins]")
        click(".jobtitle")
        expect(loc(".previewNotice")).to_contain_text("this tab")
        click("#handoff button")
        expect(loc("#drawer")).to_contain_text("Acknowledged")
        click("#handoff button")
        expect(loc("#drawer")).to_contain_text("Completion reported")
        fit()
        click('[aria-label="Close panel"]')
        page.goto(url + "/#mechanic")
        click("[data-action=report]")
        expect(loc(".previewNotice")).to_contain_text("synthetic examples")
        loc("#related select").select_option("WO-4111")
        loc("#report textarea").fill("Review synthetic predecessor <example>")
        click("#report button")
        expect(loc(".entry p")).to_have_text("Review synthetic predecessor <example>")
        click('[aria-label="Close panel"]')
        page.goto(url + "/#engineering")
        expect(loc('[data-action="ticket:1"]')).to_be_visible()
        before = routes.count("/api/v1/demo-journal")
        page.reload()
        click('[data-action="ticket:1"]')
        assert routes.count("/api/v1/demo-journal") == before + 1
        loc("#reply [name=state]").select_option("In review")
        loc("#reply textarea").fill("Checking synthetic network")
        click("#reply button")
        expect(loc(".entry").last).to_contain_text("Checking synthetic network")
        fit()
        separate = fresh()
        try:
            separate.goto(url + "/#engineering")
            expect(separate.locator("h1")).to_contain_text("Engineering")
            expect(separate.locator('[data-action="ticket:1"]')).to_have_count(0)
            assert separate.request.get(url + "/api/v1/reviews").json() == []
            assert separate.request.get(url + "/api/v1/handoffs").json() == []
        finally:
            separate.close()
        page.once("dialog", lambda d: d.accept())
        with page.expect_navigation():
            click(".previewNotice button")
        expect(loc("h1")).to_contain_text("Engineering")
        expect(loc('[data-action="ticket:1"]')).to_have_count(0)
        assert (
            page.request.get(url + "/api/v1/outlook?scene=busy").json()["plan_id"]
            == plan_id
        )
        if not hosted:
            # A bad entry after an interrupted save must not lock the user
            # out or erase their trial without an explicit choice.
            key = "focus.fgi.review.v1"
            page.evaluate("key => sessionStorage.setItem(key, '{')", key)
            page.reload()
            expect(loc("#trialProblem")).to_contain_text("saved trial")
            page.once("dialog", lambda d: d.dismiss())
            click("#resetTrial")
            assert page.evaluate("key => sessionStorage.getItem(key)", key) == "{"
            with page.expect_navigation():
                click("#retryTrial")
            expect(loc("#trialProblem")).to_be_visible()
            fit()
            page.once("dialog", lambda d: d.accept())
            with page.expect_navigation():
                click("#resetTrial")
            expect(loc("h1")).to_contain_text("Engineering")
            assert page.evaluate("key => sessionStorage.getItem(key)", key) is None
        assert max(sizes) < 4_500_000
        fit()
        print(
            "PASS",
            "hosted" if hosted else "loopback",
            engine,
            width,
            count,
            "jobs, part, frozen board, customer, isolated handoffs and engineering, reset",
            flush=True,
        )
    except Exception:
        print("Location", urlsplit(page.url).path, "errors", errors[:4], flush=True)
        raise
    finally:
        page.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--pilot", type=Path)
    mode.add_argument("--url")
    args = cli.parse_args()
    with ExitStack() as stack:
        if args.pilot:
            from experiments.outlook_pilot import pilot

            model = pilot(args.pilot)
            stack.enter_context(
                patch.object(forward_release, "replay", return_value=model)
            )
        if args.url:
            url = args.url.rstrip("/")
            assert url.startswith("https://")
        else:
            server = stack.enter_context(
                ThreadingHTTPServer(("127.0.0.1", 0), Rewritten)
            )
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)
            url = f"http://127.0.0.1:{server.server_port}"
        pw = stack.enter_context(sync_playwright())
        for name in os.getenv("ENGINES", "chromium").split(","):
            path = os.getenv(
                name.upper(), "/usr/bin/chromium" if name == "chromium" else None
            )
            with getattr(pw, name).launch(executable_path=path) as browser:
                for width in map(int, os.getenv("WIDTHS", "390,1440").split(",")):
                    exercise(
                        browser,
                        name,
                        width,
                        url,
                        9000,
                        bool(args.url),
                    )


if __name__ == "__main__":
    main()
