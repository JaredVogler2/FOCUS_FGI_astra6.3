"""Exercise training priorities, evidence and export at phone and desktop sizes."""

import argparse
from contextlib import ExitStack
import csv
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from check_hosted import Rewritten, fetch
import forward_release


def exercise(browser, engine, width, url, control):
    phone = width < 681
    page = browser.new_page(
        viewport={"width": width, "height": 900},
        has_touch=phone,
        is_mobile=phone and engine != "firefox",
        timezone_id="Asia/Tokyo",
    )
    page.set_default_timeout(40000)
    loc = page.locator
    errors = []
    page.on("pageerror", lambda exc: errors.append((str(exc), exc.stack)))
    page.on(
        "response",
        lambda r: errors.append((r.status, r.url))
        if r.status >= 400 and not r.url.endswith("favicon.ico")
        else None,
    )

    def click(key):
        el = loc(key).first
        el.tap() if phone else el.click()

    def capture(label, anchor=None):
        wide = page.evaluate(
            """()=>[document.documentElement,...document.querySelectorAll('#ev,.evViews,.tnHead,.tnStats,.tn,.tnDetail,.tnPerson,.tnRow,.tnExamples,.tnLayout,.tnFilters,dialog[open],.tnPersonPanel')].filter(n=>n.clientWidth && n.scrollWidth>n.clientWidth+1).map(n=>[n.className,n.id,n.scrollWidth,n.clientWidth])"""
        )
        assert not wide and not errors, (wide, errors)
        if engine == "chromium" and os.getenv("SCREENSHOTS"):
            home = Path(os.environ["SCREENSHOTS"])
            home.mkdir(parents=True, exist_ok=True)
            if anchor:
                loc(anchor).evaluate("el=>el.scrollIntoView({block:'start'})")
            page.screenshot(path=home / f"training-{label}-{width}.png")

    def wait():
        expect(loc("#tnDetail")).to_be_visible(timeout=40000)

    try:
        page.goto(url + "/?view=training&cut=busy#outlook")
        wait()
        d = fetch(page, "./api/v1/outlook/training?scene=busy&window=day").json()
        assert d["complete_cost"] and d["shifts"] == 3
        assert d["summary"]["no_backup"] == sum(p["no_backup"] for p in d["packages"])
        assert d["summary"]["new_coverage"] <= d["summary"]["no_backup"]
        p = d["packages"][0]
        assert p["band"] == "single" and p["thin"] and p["new_coverage"]
        first = p["people"][0]
        assert first["priority"] == 1 and first["options"] > 0
        expect(loc("#tnPeople")).to_contain_text(first["bemsid"])
        expect(loc("#tnDetail")).to_contain_text(f"{p['target_cost']:,} u")
        expect(loc("#tnDetail")).to_contain_text("Special")
        expect(loc("#tnView")).to_contain_text("06:00")
        capture("priorities", "#tnView")
        click("#evAsk")
        click('[data-action="query:Training priorities"]')
        expect(loc("#conversation")).to_contain_text(
            "no qualified backup", timeout=25000
        )
        expect(loc('#conversation [data-action="econ:training"]')).to_be_visible()
        click('[data-action="query:Valid excuses"]')
        expect(loc("#conversation")).to_contain_text("Fulfillment", timeout=25000)
        expect(loc('#conversation [data-action="econ:blockers"]')).to_be_visible()
        click('[aria-label="Close panel"]')
        click(".tnStats .info")
        expect(loc("#tip")).to_contain_text("assigned role")
        page.keyboard.press("Escape")
        click("#tnPeople .tnPerson")
        expect(loc(".tnPersonPanel")).to_contain_text("Before enrollment")
        expect(loc(".tnPersonPanel")).to_contain_text(first["example"]["job"])
        if first["exchange"]:
            expect(loc(".tnPersonPanel")).to_contain_text(first["exchange"])
        if first["options"] > 1:
            click(".tnPaths summary")
            expect(loc(".tnPaths .tnEvidence")).to_have_count(first["options"])
            capture("options")
            click(".tnPaths summary")
        capture("candidate")
        click(".tnPersonPanel .plain")
        expect(loc("#evNetwork")).to_contain_text(
            first["example"]["job"], timeout=30000
        )
        click('#drawer [aria-label="Close panel"]')
        loc("#tnList").select_option("all")
        click("#tnNext")
        expect(loc(".tnPages")).to_contain_text("7–12")
        click("#tnBack")
        loc("#tnFind").fill(first["bemsid"])
        expect(loc("#tnPeople .tnPerson")).to_have_count(1)
        with page.expect_download() as pending:
            click("#tnExport")
        with pending.value.path().open(newline="", encoding="utf8") as f:
            records = list(csv.DictReader(f))
        assert records and all(
            r["Plan"] == d["plan_id"] and r["BEMSID"] == first["bemsid"]
            for r in records
        )
        assert records[0]["Example"] == first["example"]["job"]
        loc("#tnFind").fill("Missing-exercise-credential")
        expect(loc("#tnExport")).to_be_disabled()
        expect(loc(".tnEmpty")).to_contain_text("No packages")
        loc("#tnFind").fill(first["example"]["job"])
        expect(loc("#tnDetail")).to_contain_text("Matching work")
        loc("#tnFind").fill("")
        loc("#tnShow").select_option("gap")
        if width <= 910:
            loc("#tnPackage").select_option(index=1)
        else:
            click(".tnRow:nth-child(2)")
        expect(loc("#tnDetail")).to_contain_text("Priority 2")
        loc("#tnUnit").select_option("team:qa")
        wait()
        expect(loc("#tnDetail")).to_contain_text("Inspection")
        capture("quality", "#tnDetail")
        loc("#tnUnit").select_option("mbu:Assembly")
        wait()
        expect(loc("#tnDetail")).to_contain_text("Assembly")
        loc("#tnUnit").select_option("superintendent:Position 1")
        wait()
        expect(loc("#tnDetail")).to_contain_text("Position 1")
        loc("#tnWindow").select_option("week")
        wait()
        expect(loc("#tnWindow")).to_have_value("week")
        loc("#tnWindow").select_option("shift")
        wait()
        loc("#tnUnit").select_option("fgi:")
        wait()
        click(".tnHelp summary")
        expect(loc(".tnHelp")).to_contain_text("Unknown slack")
        capture("help", ".tnHelp")
        loc("#evCut").select_option("quiet")
        wait()
        expect(loc("#tnView")).to_contain_text("22:00")
        expect(loc("#tnDetail")).to_contain_text("Shift 3")
        if control:
            page.goto(url + "/?view=training&cut=busy#economics")
            wait()
            expect(loc(".tnNotice")).to_contain_text("incomplete")
            expect(loc("#tnDetail")).to_contain_text("Unknown")
            capture("incomplete", "#tnView")
        assert not errors, errors
        print(
            "PASS",
            engine,
            width,
            "training, coverage, scoped CSV, trace, positions, windows, overnight, control",
            control,
            flush=True,
        )
    except Exception:
        print(
            "FAIL",
            engine,
            width,
            errors,
            loc("[role=alert]").all_text_contents(),
            page.url,
            flush=True,
        )
        raise
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    opts = parser.add_mutually_exclusive_group()
    opts.add_argument("--pilot", type=Path)
    opts.add_argument("--connect", action="store_true")
    opts.add_argument("--url")
    args = parser.parse_args()
    with ExitStack() as group:
        if args.pilot:
            from experiments.outlook_pilot import pilot

            group.enter_context(
                patch.object(forward_release, "replay", return_value=pilot(args.pilot))
            )
        if args.url:
            url = args.url.rstrip("/")
        else:
            if args.connect:
                import connect_review

                mount = "/content/synthetic"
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
            exe = os.getenv(
                engine.upper(), "/usr/bin/chromium" if engine == "chromium" else None
            )
            proxy = os.getenv("HTTPS_PROXY") if url.startswith("https://") else None
            with getattr(pw, engine).launch(
                executable_path=exe, proxy={"server": proxy} if proxy else None
            ) as browser:
                for width in map(
                    int, os.getenv("WIDTHS", "320,390,768,1440").split(",")
                ):
                    exercise(browser, engine, width, url, not args.pilot)


if __name__ == "__main__":
    main()
