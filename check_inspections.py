"""Optional browser verification of the read-only CI exercise on desktop and phones."""

import csv
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from inspection_view import view
from workspace import serve


def require(value, message):
    if not value:
        raise ValueError(message)


def exercise(browser, engine, url, width, captures):
    mobile = width < 681
    page = browser.new_page(
        viewport={"width": width, "height": 820 if mobile else 1030},
        has_touch=mobile,
        is_mobile=mobile and engine != "firefox",
        timezone_id="America/Los_Angeles",
    )
    page.set_default_timeout(9000)
    loc = page.locator
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)

    def shot(name):
        if captures is not None:
            captures.mkdir(parents=True, exist_ok=True)
            page.screenshot(
                path=captures / f"{name}-{engine}-{width}.png", full_page=True
            )

    def fits():
        require(
            page.evaluate("document.documentElement.scrollWidth<=innerWidth"), page.url
        )
        require(page.evaluate("innerWidth") == width, "viewport")
        overflow = page.evaluate("""()=>[...document.querySelectorAll('.panel, .ciTotals>div, #ciRecords .tablewrap, .ciDetail, dialog[open]')]
            .filter(n=>n.scrollWidth>n.clientWidth+1)
            .map(n=>[n.className,n.id,n.clientWidth,n.scrollWidth])""")
        require(not overflow, (width, page.url, overflow))
        require(not errors, errors)

    def click(query):
        target = loc(query).first
        if mobile:
            target.tap()
        else:
            target.click()

    def action(key):
        click(f'[data-action="ci:{key}"]')

    def ready(shift, t):
        packet = view(shift, t)
        expect(loc(".ciSource")).to_contain_text(packet["revision"][:10])
        expect(loc(".ciSource")).to_contain_text(packet["plan_id"][:10])
        expect(loc("#ciBody")).to_have_attribute("aria-busy", "false")
        expect(loc("#ciAt")).to_have_text(packet["asof"][11:16] + " UTC")
        return packet

    def minute(shift, t):
        loc("#ciMinute").fill(str(t))
        return ready(shift, t)

    def quantity(key, n):
        expect(loc(f'[data-amount="{key}"]')).to_have_text(str(n))

    def select(soi):
        if loc("#ciSelect").is_visible():
            loc("#ciSelect").select_option(soi)
        else:
            action("select-" + soi)
        expect(loc("#ciDetail h2")).to_have_text(soi)

    def verify_rows(d):
        entries = d["assignments"] + d["appointments"]
        rows = loc("#ciResults tbody tr")
        expect(rows).to_have_count(len(entries))
        for r in entries:
            content = rows.filter(has_text=r["soi"])
            expect(content).to_have_count(1)
            for v in [*r["crew"], *r["bemsids"], r["start"][11:16], r["end"][11:16]]:
                expect(content).to_contain_text(v)

    try:
        page.goto(url + "#inspections")
        d = ready("day", 360)
        expect(loc("#ciWritten")).to_have_text("12 written · 30 expected")
        for key, n in [("addressed", 5), ("open", 7), ("reserve", 18), ("released", 0)]:
            quantity(key, n)
        expect(loc(".ciPart")).to_contain_text("Awaiting receipt")
        expect(loc("#ciResults")).to_contain_text("Unscored duty")
        verify_rows(d)
        shot("partial")
        fits()
        if not mobile:
            loc(".ciTotals .info").nth(1).hover()
            expect(loc("#tip")).to_contain_text("unissued finding")
        else:
            click(".ciTotals>div:nth-child(2) .info")
            expect(loc("#tip")).to_contain_text("unissued finding")
        action("minute-0")
        first = ready("day", 0)
        require(d["plan_id"] == first["plan_id"], "Intrashift plan changed")
        verify_rows(first)
        quantity("reserve", 30)
        expect(loc(".ciPart")).to_have_count(0)
        expect(loc(".ciTotals")).to_contain_text("270")
        action("tab-outlook")
        expect(loc("#ciResults")).to_contain_text("+17,280")
        fits()
        action("showtags")
        expect(loc("#ciResults")).to_contain_text("No tags have been issued")
        minute("day", 360)
        expect(loc("#ciResults tbody tr")).to_have_count(12)
        loc("#ciFilter").select_option("Open")
        expect(loc("#ciResults tbody tr")).to_have_count(7)
        fits()
        click(".search")
        loc("#finder input").fill("SIM-P12")
        click("#matches button")
        expect(loc(".ciMatch")).to_contain_text("CI-01-012")
        click(".ciMatch button")
        expect(loc("#conversation")).to_contain_text("SIM-P12")
        expect(loc("#conversation")).to_contain_text("7 open, 18 estimated")
        click('#drawer [data-action="ci:find-CHECK-01"]')
        expect(loc("#drawer")).to_be_hidden()
        fits()
        click("#ciNext")
        d = ready("second", 0)
        quantity("reserve", 18)
        verify_rows(d)
        expect(loc(".ciTotals")).to_contain_text("Unknown")
        expect(loc("#ciResults")).not_to_contain_text("CI-01-012")
        with page.expect_download() as out:
            action("export")
        with out.value.path().open(newline="") as handle:
            rows = list(csv.reader(handle))
        require(
            len(rows) == len(d["assignments"]) + len(d["appointments"]) + 1,
            "CSV missing crew",
        )
        require(
            all(row[0] == d["plan_id"] and row[2] and row[9] for row in rows[1:]),
            "CSV plan or identity",
        )
        minute("second", 89)
        expect(loc(".ciPart")).to_contain_text("Awaiting receipt")
        quantity("reserve", 18)
        minute("second", 90)
        quantity("reserve", 0)
        quantity("released", 18)
        minute("second", 110)
        expect(loc(".ciPart")).to_contain_text("Received")
        expect(loc("#ciResults")).not_to_contain_text("CI-01-012")
        verify_rows(d)
        fits()
        select("CHECK-02")
        minute("second", 180)
        quantity("open", 34)
        quantity("reserve", 0)
        expect(loc(".ciGuide")).to_contain_text("4 above estimate")
        shot("overrun")
        page.reload()
        ready("second", 180)
        expect(loc("#ciDetail h2")).to_have_text("CHECK-02")
        select("CHECK-01")
        action("minute-479")
        ready("second", 479)
        expect(loc("#ciDetail")).to_contain_text("Ready to revalidate")
        expect(loc("#ciResults")).not_to_contain_text("Revalidation")
        click("#ciNext")
        night = ready("night", 0)
        expect(loc(".title")).to_contain_text("Mar 19")
        expect(loc("#ciResults")).to_contain_text("Revalidation")
        verify_rows(night)
        fits()
        action("tab-close")
        expect(loc("#ciResults")).to_contain_text("7 of 7 completed")
        fits()
        minute("night", 60)
        expect(loc("#ciDetail")).to_contain_text("Ready to close")
        action("tab-dispatch")
        expect(loc("#ciResults")).to_contain_text("Passed")
        click("#ciNext")
        following = ready("following", 0)
        verify_rows(following)
        expect(loc("#ciResults")).to_contain_text("Close baseline")
        minute("following", 45)
        expect(loc("#ciDetail .badge")).to_have_text("Closed")
        fits()
        requests = []
        page.on(
            "request",
            lambda r: requests.append(urlsplit(r.url).path)
            if "/api/" in r.url
            else None,
        )
        page.goto(url + "customer?view=inspections&shift=night")
        expect(loc("h1")).to_have_text("Inspection lookahead")
        expect(loc("tbody tr")).to_have_count(9)
        expect(loc("tbody tr").first).to_contain_text("Ready to revalidate")
        shot("customer")
        fits()
        require(requests == ["/api/v1/inspections/customer"], requests)
        text = loc("body").inner_text()
        require(
            all(
                item not in text
                for item in ("CHECK-", "CI-", "BEMSID", "SIM-M", "penalty", "SIM-P12")
            ),
            "internal customer data",
        )
        print(
            f"PASS {engine} {width} • gates, crew, tags, receipts, guide, CSV, customer isolation",
            flush=True,
        )
    except Exception:
        print("Browser errors", errors, flush=True)
        shot("failed")
        raise
    finally:
        page.close()


if __name__ == "__main__":
    output = os.getenv("FGI_SCREENSHOTS")
    with (
        TemporaryDirectory() as tmp,
        serve("127.0.0.1", 0, Path(tmp) / "exercise.db") as server,
        sync_playwright() as pw,
    ):
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            for name in os.getenv("ENGINES", "chromium").split(","):
                path = os.getenv(
                    name.upper(), "/usr/bin/chromium" if name == "chromium" else None
                )
                with getattr(pw, name).launch(executable_path=path) as browser:
                    for width in os.getenv("WIDTHS", "1440,390,320").split(","):
                        exercise(
                            browser,
                            name,
                            f"http://127.0.0.1:{server.server_port}/",
                            int(width),
                            Path(output) if output else None,
                        )
        finally:
            server.shutdown()
