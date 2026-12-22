"""Exercise Vercel-style routing, mobile navigation and isolated trial feedback."""

import argparse
import json
from dataclasses import dataclass
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from time import perf_counter
from check_readiness import DISPLAY
from workload import digest, encode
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


@dataclass(frozen=True)
class Response:
    ok: bool
    status: int
    headers: dict
    body: str

    def text(self):
        return self.body

    def json(self):
        assert self.ok, self.status
        return json.loads(self.body)


def fetch(page, uri):
    """Use the same browser connection and origin as the visitor."""
    return Response(
        **page.evaluate(
            """async uri => {
        const response = await fetch(uri, {cache: "no-store"});
        return {ok: response.ok, status: response.status, headers: Object.fromEntries(response.headers), body: await response.text()};
    }""",
            uri,
        )
    )


def exercise(browser, engine, width, url, count, hosted):
    mobile = width < 681
    sizes = []
    errors = []
    routes = []
    journal_requests = []
    mount = urlsplit(url).path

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
            if mount and path != "/favicon.ico":
                if not path.startswith(mount + "/"):
                    errors.append(("escaped content prefix", path))
                path = path.removeprefix(mount)
            routes.append(path)
            if r.status >= 400 and path != "/favicon.ico":
                errors.append((r.status, path))
            sizes.append(int(r.headers.get("content-length", "0")))

        def track_journal(request):
            if urlsplit(request.url).path == mount + "/api/v1/demo-journal":
                data = request.post_data_json
                journal_requests.append((data["path"], "body" in data))

        page.on("request", track_journal)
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
        row = forward_release.replay().row("busy")
        assert row["placed"] == count
        started = perf_counter()
        page.goto(url + "/")
        expect(loc("h1")).to_have_text("Fleet plan")
        expect(loc("#fpSignal")).to_contain_text("2031-02-12")
        expect(loc("#fpSignal")).to_contain_text("Jan 23, 06:00 ET")
        assert page.url.endswith("/?cut=busy#outlook"), page.url
        # An empty tab should not need to fetch two known empty lists.
        assert not set(routes).intersection(
            {"/api/v1/reviews", "/api/v1/handoffs", "/api/v1/demo-journal"}
        ), routes
        fit()
        expect(loc(".evFoot")).to_contain_text(row["plan_id"][:12])
        loaded = perf_counter()
        with page.context.expect_page() as opened:
            click("#evBoard")
        lead = opened.value
        try:
            lead.wait_for_selector("tbody tr[data-index]", timeout=45000)
            data = lead.evaluate(DISPLAY)
            displayed = perf_counter()
            assert data["width"] == width
            assert len(data["body"]) == row["next_shift"] + row["appointments"]
            assert digest(encode(data["body"])) == row["cells"], (
                "Different displayed assignments"
            )
            lead.locator("#clock").click()
            expect(lead.locator("tbody tr").first).to_contain_text("EST")
            print(
                "Read only",
                engine,
                width,
                "fleet_s",
                round(loaded - started, 3),
                "through_board_s",
                round(displayed - started, 3),
                "rows",
                len(data["body"]),
                flush=True,
            )
        finally:
            lead.close()
        click("#fpSignal button")
        click('[data-impact="SIM-LONG"] .fpRelated')
        expect(loc("#fpLinked")).to_contain_text("Also waiting on A29 · open review")
        fit()
        click('[aria-label="Close panel"]')
        page.goto(url + "/?cut=busy&view=parts#outlook")
        expect(loc(".fpChosen").first).to_contain_text("Jan 23, 06:00 ET")
        check = fetch(page, url + "/api/v1/outlook?scene=busy")
        assert check.ok and check.json()["placed"] == count
        assert check.headers.get("x-fgi-workspace") == "synthetic-tab"
        plan_id = check.json()["plan_id"]
        assert (
            plan_id == row["plan_id"]
            and check.json()["forecast_revision"] == row["forecast"]
        )
        assert (
            fetch(page, url + "/api/v1/outlook/dispatch?scene=busy").json()["id"]
            == plan_id
        )
        board = fetch(page, url + "/api/v1/outlook/board?scene=busy")
        assert board.ok and plan_id in board.text() and "2031-02-12" in board.text()
        assert digest(board.text().encode()) == row["board"]
        assert fetch(page, url + "/openapi.json").ok
        assert fetch(page, url + "/agents").ok
        assert fetch(page, url + "/ping").ok
        from check_fleet_filters import verify_hierarchy

        verify_hierarchy(page, width, engine, forward_release.replay(), url)
        fit()
        page.goto(url + "/customer")
        expect(loc("h1")).to_have_text("Customer lookahead")
        assert "u/h" not in loc("body").inner_text()
        page.goto(url + "/#overview")
        expect(loc("h1")).to_have_text("Shift overview")
        fit()
        # All interactions below are synthetic and private to the test tab.
        page.goto(url + "/#dispatch")
        expect(loc("h1")).to_have_text("Lead dispatch")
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
        expect(loc("h1")).to_have_text("My work")
        expect(loc("#main [data-select='Crew member']")).to_be_visible()
        click("#main [data-action=report]")
        expect(loc("#drawer[open] #report")).to_be_visible()
        expect(loc("#drawer[open] .previewNotice")).to_contain_text(
            "synthetic examples"
        )
        expect(loc("#report [name=kind]")).to_have_value("Precedence")
        expect(loc("#related select")).to_be_visible()
        loc("#related select").select_option("WO-4111")
        loc("#report textarea").fill("Review synthetic predecessor <example>")
        click("#report button")
        expect(loc(".entry p")).to_have_text("Review synthetic predecessor <example>")
        # Saving refreshes the mechanic's tracker as well as the report.
        # Finish checking that read before measuring the engineering reload.
        expect(loc("#watch")).to_have_attribute("aria-busy", "false")
        assert loc("#watch .confirmed").inner_text().isdigit()
        assert loc("#watch .attentionCount").inner_text().isdigit()
        click('[aria-label="Close panel"]')
        page.goto(url + "/#engineering")
        expect(loc("h1")).to_have_text("Engineering feedback")
        expect(loc('[data-action="ticket:1"]')).to_be_visible()
        before = routes.count("/api/v1/demo-journal")
        assert len(journal_requests) == before, journal_requests
        start = len(routes)
        page.reload()
        expect(loc('[data-action="ticket:1"]')).to_be_visible()
        assert routes.count("/api/v1/demo-journal") == before + 1, routes[start:]
        assert journal_requests[before:] == [("state", False)], journal_requests
        click('[data-action="ticket:1"]')
        expect(loc("#reply")).to_be_visible()
        assert routes.count("/api/v1/demo-journal") == before + 2, routes[start:]
        assert journal_requests[before:] == [
            ("state", False),
            ("reviews", False),
        ], journal_requests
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
            assert fetch(separate, url + "/api/v1/reviews").json() == []
            assert fetch(separate, url + "/api/v1/handoffs").json() == []
        finally:
            separate.close()
        page.once("dialog", lambda d: d.accept())
        with page.expect_navigation():
            click(".previewNotice button")
        expect(loc("h1")).to_contain_text("Engineering")
        expect(loc('[data-action="ticket:1"]')).to_have_count(0)
        assert (
            fetch(page, url + "/api/v1/outlook?scene=busy").json()["plan_id"] == plan_id
        )
        if not hosted:
            # A bad entry after an interrupted save must not lock the user
            # out or erase their trial without an explicit choice.
            key = "focus.fgi.review.v1" + ("@" + mount + "/" if mount else "")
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
    cli.add_argument(
        "--connect",
        action="store_true",
        help="Use the WSGI review gateway under a nested URL and also verify timing and documentation",
    )
    args = cli.parse_args()
    if args.url and args.connect:
        cli.error("Connect rehearsal runs locally")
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
            mount = "/content/demo-fgi" if args.connect else ""
            if mount:
                import connect_review

                # Simulate the synthetic marker created separately by the reviewed packager.
                marker = "connect-bundle/" + "bd" * 20
                stack.enter_context(
                    patch.object(connect_review, "BUNDLE_RELEASE", marker)
                )
                server = stack.enter_context(connect_review.serve(port=0, prefix=mount))
            else:
                server = stack.enter_context(
                    ThreadingHTTPServer(("127.0.0.1", 0), Rewritten)
                )
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)
            url = f"http://127.0.0.1:{server.server_port}{mount}"
        pw = stack.enter_context(sync_playwright())
        for name in os.getenv("ENGINES", "chromium").split(","):
            path = os.getenv(
                name.upper(), "/usr/bin/chromium" if name == "chromium" else None
            )
            proxy = (
                (os.getenv("HTTPS_PROXY") or os.getenv("https_proxy"))
                if args.url
                else None
            )
            with getattr(pw, name).launch(
                executable_path=path, proxy={"server": proxy} if proxy else None
            ) as browser:
                for width in map(int, os.getenv("WIDTHS", "390,1440").split(",")):
                    exercise(
                        browser,
                        name,
                        width,
                        url,
                        9000 if args.pilot else 50000,
                        bool(args.url),
                    )
                    if args.connect:
                        import check_run_times
                        import check_guide

                        check_run_times.exercise(
                            browser, name, width, url, "outlook", marker
                        )
                        check_guide.exercise(browser, name, width, url, True, False)


if __name__ == "__main__":
    main()
