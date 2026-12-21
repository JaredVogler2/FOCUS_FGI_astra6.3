"""Check the selected method and benchmark evidence on phone and desktop."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from fleet_study_view import FRESH, METHODS, results
from workspace import serve


def exercise(browser, engine, width, url):
    mobile = width < 681
    page = browser.new_page(
        viewport=dict(width=width, height=844 if mobile else 1000),
        has_touch=mobile,
        is_mobile=mobile and engine != "firefox",
        timezone_id="America/Los_Angeles",
    )
    errors = []
    page.set_default_timeout(15000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "response",
        lambda r: errors.append((r.url, r.status)) if r.status >= 400 else None,
    )
    loc = page.locator

    def click(selector):
        target = loc(selector).first
        target.tap() if mobile else target.click()

    def fit():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
            page.url
        )
        overflow = page.evaluate("""()=>[...document.querySelectorAll('#top,.evPanel,.stMethod,.stHero,.stOptions,.stHero>div,.stCut,.stBody,.stChange,.stContributions,.stContribution,.stBounds,.stCert,.stRange,.stRange>div')]
        .filter(n=>n.clientWidth && n.scrollWidth>n.clientWidth+1)
        .map(n=>[n.className,n.id,n.scrollWidth,n.clientWidth])""")
        assert not overflow, (width, page.url, overflow)
        assert not errors, errors

    def verify(cohort, against):
        raw = results(cohort=cohort, against=against)
        chosen = next(m for m in raw["methods"] if m["method"] == raw["method"])
        expect(loc("#study")).not_to_have_attribute("aria-busy", "true")
        expect(loc("#studyMean")).to_have_text(
            f"{chosen['mean']:,}".rstrip("0").rstrip(".")
            if chosen["mean"] % 1
            else f"{int(chosen['mean']):,}"
        )
        expect(loc("#studyWins")).to_have_text(
            f"{chosen['full']['wins']} / {chosen['full']['cases']}"
        )
        bounds = raw["bounds"]
        expect(loc("#studyShare")).to_have_text(
            f"{bounds['minimum_captured_bp'] / 100:.2f}%"
        )
        expect(loc("#studyGap")).to_have_text(f"{bounds['worst_bp'] / 100:.2f}%")
        expect(loc("#studyRoom")).to_have_text(f"{bounds['max_remaining']:,}")
        expect(loc("#studyCohort")).to_have_value(cohort)
        expect(loc("#studyAgainst")).to_have_value(against)
        expect(loc(".stMethod")).to_have_count(len(METHODS))
        expect(loc(".stWinner")).to_have_count(1)
        expect(loc(".stCut")).to_have_count(len(raw["cases"]))
        expect(loc(".evFoot")).to_contain_text(raw["commit"][:12])
        fit()
        return raw

    try:
        page.goto(url + "/?cut=quiet#economics")
        expect(loc("#evCut")).to_have_value("quiet")
        click(".evStudyLink")
        verify("all", "baseline")
        target = os.environ.get("SCREENSHOTS")
        if target and engine == "chromium":
            directory = Path(target)
            directory.mkdir(exist_ok=True, parents=True)
            page.screenshot(path=directory / f"study-{width}.png")
        loc("#studyCohort").select_option("unseen")
        verify("unseen", "baseline")
        loc("#studyAgainst").select_option("search")
        raw = verify("unseen", "search")
        assert {t["suite"] for t in raw["cases"]} == set(FRESH)
        page.reload()
        verify("unseen", "search")
        loc("#studyFilter").select_option("partial")
        expect(loc(".stCut")).to_have_count(2 * len(FRESH))
        click(".stCut summary")
        expect(loc(".stCut[open]")).to_contain_text("Unknown")
        expect(loc(".stCut[open]")).to_contain_text("Subtotal only")
        expect(loc(".stCut[open]")).to_contain_text("A13")
        item = next(t for t in raw["cases"] if t["total_change"] is None)
        bound = loc(".stCut[open] .stBounds")
        expect(bound).to_contain_text("Priced aircraft only")
        expect(bound).to_contain_text("Fleet improvement is unknown")
        expect(bound).to_contain_text(f"{item['quality']['lower']:,}")
        expect(bound).not_to_contain_text("Share captured")
        figures = loc(".stCut[open] .stContributions")
        expect(figures).to_have_count(1)
        for entry in item["contributors"]["largest"]:
            expect(figures).to_contain_text(entry["aircraft"])
            expect(figures).to_contain_text(f"{entry['before']:,} → {entry['after']:,}")
        if item["contributors"]["largest"]:
            expect(figures).to_contain_text("Net subtotal change")
        else:
            expect(figures).to_contain_text("charges are unchanged")
        expect(figures).not_to_contain_text("A13")
        fit()
        click("#studyRoomCut")
        expect(loc("#studyFilter")).to_have_value("full")
        most = max(
            (r for r in raw["cases"] if r["selected"] is not None),
            key=lambda r: r["quality"]["remaining"],
        )
        expect(loc(".stCut[open]")).to_have_attribute(
            "data-case", f"{most['suite']}-{most['scene']}"
        )
        expect(bound).to_contain_text("Whole fleet")
        expect(bound).to_contain_text(f"Up to {most['quality']['remaining']:,}")
        expect(bound).to_contain_text(f"{most['quality']['captured_bp'] / 100:.2f}%")
        expect(bound).to_contain_text(f"{most['quality']['baseline_total']:,}")
        fit()
        if target and engine == "chromium":
            bound.screenshot(path=directory / f"study-bound-{width}.png")
        click("#studyRefresh summary")
        expect(loc("#studyRefresh tr")).to_have_count(4)
        fit()
        loc("#studyFilter").select_option("fallback")
        expect(loc(".stCut")).to_have_count(len(FRESH))
        click('[data-action="econ:studyHelp"]')
        expect(loc("#drawer")).to_contain_text("Study guide")
        page.keyboard.press("Escape")
        loc("#studyFilter").select_option("all")
        loc("#studyCohort").select_option("heldout")
        verify("heldout", "search")
        loc("#studyAgainst").select_option("baseline")
        raw = verify("heldout", "baseline")
        click(".stCut summary")
        first = raw["cases"][0]
        assert first["contributors"]["largest"]
        box = loc(".stCut[open] .stContributions")
        expect(box).to_contain_text("Net fleet change")
        expect(box).to_contain_text(f"{abs(first['total_change']):,}")
        fit()
        if target and engine == "chromium":
            box.scroll_into_view_if_needed()
            box.screenshot(path=directory / f"study-pair-{width}.png")
        loc("#studyAgainst").select_option("search")
        verify("heldout", "search")
        click(".stCut summary")
        click(".stCut[open] a")
        expect(loc("#evCut")).to_have_value("initial")
        assert not errors, errors
        print(
            "PASS",
            engine,
            width,
            "coverage, clock, partial rows, reference, shift navigation",
            flush=True,
        )
    finally:
        page.close()


def check():
    with (
        TemporaryDirectory() as tmp,
        serve("127.0.0.1", 0, Path(tmp) / "test.db") as server,
        sync_playwright() as pw,
    ):
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            for engine in os.getenv("ENGINES", "chromium").split(","):
                options = {}
                if engine == "chromium" or os.getenv(engine.upper()):
                    options["executable_path"] = os.getenv(
                        engine.upper(), "/usr/bin/chromium"
                    )
                browser = getattr(pw, engine).launch(**options)
                for width in map(
                    int, os.getenv("WIDTHS", "1440,768,390,320").split(",")
                ):
                    exercise(
                        browser, engine, width, f"http://127.0.0.1:{server.server_port}"
                    )
                browser.close()
        finally:
            server.shutdown()


if __name__ == "__main__":
    check()
