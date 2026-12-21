"""Exercise the reporting hierarchy from role navigation through CSV and assignments."""

import csv
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from workspace import serve


def exercise(browser, engine, width, url):
    page = browser.new_page(
        viewport={"width": width, "height": 831},
        has_touch=width < 600,
        is_mobile=engine != "firefox" and width < 600,
        timezone_id="Asia/Tokyo",
    )
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    page.set_default_timeout(9000)
    loc = page.locator
    org = loc('[data-manage="organization"]')
    d = page.request.get(url + "api/v1/snapshot?shift=day").json()
    jobs = d["jobs"]
    matching = [j for j in jobs if j["team"] == "Systems"]
    all_ids = {j["soi"] for j in matching}

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
            width,
            page.url,
        )
        overflow = page.evaluate(
            """() => [...document.querySelectorAll('.orgPath, .orgselect, .orgPath > div,dialog[open]')]
            .filter(x=>x.scrollWidth>x.clientWidth+1)
            .map(x=>[x.className, x.scrollWidth,x.clientWidth, ...[...x.children].map(n=>[n.tagName,n.scrollWidth,n.clientWidth])])"""
        )
        assert not overflow, (page.url, overflow)

    def tap(selector):
        target = loc(selector).first
        if width < 600:
            target.tap()
        else:
            target.click()

    def check(value):
        expect(org).to_have_value(value)
        scope, unit = value.split("|")
        q = parse_qs(urlsplit(page.url).query)
        if unit:
            assert (q["level"], q["unit"]) == ([scope], [unit]), page.url
            expect(loc(".orgPath b")).to_contain_text(unit)
        else:
            assert "level" not in q and "unit" not in q
            expect(loc(".orgPath")).to_have_count(0)
        fits()

    def view(name):
        # Follow the same hash route as the role menu, including URL persistence.
        page.evaluate("(v)=>location.hash=v", name)
        page.wait_for_function("v=>page===v", arg=name)
        check("team|Systems")

    def export(action="export"):
        with page.expect_download() as event:
            tap('[data-action="' + action + '"]')
        with event.value.path().open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    try:
        page.goto(url + "#overview")
        check("fgi|")
        expect(org.locator("optgroup")).to_have_count(2)
        expect(org.locator("option")).to_have_count(10)
        org.select_option("mbu|Assembly")
        check("mbu|Assembly")
        expect(loc("#overviewPulse")).to_contain_text("Assembly")
        tap('[data-org-jump="superintendent|Position B"]')
        check("superintendent|Position B")
        tap('[data-org-jump="team|Systems"]')
        check("team|Systems")
        page.reload()
        check("team|Systems")
        out = os.getenv("SCREENSHOTS")
        if out:
            folder = Path(out)
            folder.mkdir(parents=True, exist_ok=True)
            expect(loc("#overviewBody .metrics")).to_be_visible()
            page.screenshot(path=folder / f"scope-{engine}-{width}.png")
        for name in (
            "priorities",
            "tracker",
            "performance",
            "jobs",
            "dispatch",
            "support",
            "mechanic",
            "mechanics",
            "engineering",
            "supply",
            "quality",
            "fleet",
            "customer",
            "inspections",
        ):
            view(name)
            if name in ("priorities", "tracker"):
                target = (
                    "#priorities .jobtitle[data-job]"
                    if name == "priorities"
                    else "#tracking tr[data-job]"
                )
                expect(loc(target).first).to_be_visible()
                assert (
                    set(loc(target).evaluate_all("rows=>rows.map(r=>r.dataset.job)"))
                    <= all_ids
                )
            elif name == "performance":
                expect(loc(".closed")).to_contain_text("Systems")
            elif name in ("jobs", "dispatch", "support", "mechanic", "quality"):
                expected = matching
                if name == "support":
                    expected = [j for j in expected if j["reason"]]
                elif name == "quality":
                    expected = []
                elif name in ("mechanic", "dispatch"):
                    expected = [j for j in expected if j["status"] == "This shift"]
                if name == "mechanic":
                    crew = loc('[data-select="Crew member"]')
                    assert set(
                        crew.locator("option").evaluate_all("rs=>rs.map(r=>r.value)")
                    ) == {m for j in expected for m in j["crew"]}
                    who = crew.input_value()
                    expected = [j for j in expected if who in j["crew"]]
                rows = export()
                assert sorted(r["SOI"] for r in rows) == sorted(
                    j["soi"] for j in expected
                ), name
                assert all(
                    r["Team"] == "Systems"
                    and r["MBU"] == "Assembly"
                    and r["Superintendent position"] == "Position B"
                    for r in rows
                )
                if name == "quality":
                    org.select_option("superintendent|Position C")
                    rows = export()
                    assert rows and {j["SOI"] for j in rows} == {
                        j["soi"] for j in jobs if j["team"] == "Quality"
                    }
                    org.select_option("team|Systems")
            elif name == "mechanics":
                loc('[data-manage="rosterShift"]').select_option("all")
                expect(loc("#mechanicRows tbody tr")).to_have_count(
                    sum(m["team"] == "Systems" for m in d["mechanics"])
                )
                expect(loc('[data-manage="directoryTeam"] option')).to_have_count(2)
            elif name == "engineering":
                tap("[data-action=report]")
                assert (
                    set(
                        loc("#report [name=job] option").evaluate_all(
                            "rows=>rows.map(r=>r.value)"
                        )
                    )
                    == all_ids
                )
                expect(loc("#related option")).to_have_count(len(jobs) + 1)
                tap("#drawer [data-action=close]")
            elif name == "supply":
                ids = {
                    p["soi"] for p in d["etracs"] if p["active"] and p["soi"] in all_ids
                }
                assert (
                    set(
                        loc("#supplyBoard tr[data-job]").evaluate_all(
                            "rows=>rows.map(r=>r.dataset.job)"
                        )
                    )
                    == ids
                )
            elif name in ("customer", "fleet"):
                table = loc("#main .tablepanel tbody tr")
                expect(table).to_have_count(len({j["aircraft"] for j in matching}))
                for ident, opened, blocked in table.evaluate_all(
                    "rs=>rs.map(r=>[0,3,4].map(i=>r.cells[i].innerText))"
                ):
                    chosen = [j for j in matching if j["aircraft"] == ident]
                    assert int(opened) == len(chosen)
                    assert int(blocked) == len([j for j in chosen if j["reason"]])
                expect(loc("#main")).to_contain_text("entire aircraft")
            elif name == "inspections":
                expect(loc("#ciResults")).to_contain_text("0 SOIs")
                org.select_option("team|Quality")
                expect(loc("#ciResults")).to_contain_text("Unscored duty")
                rows = export("ci:export")
                assert rows and all(r["Scored SOI"] == "false" for r in rows)
                tap('[data-action="ci:tab-tags"]')
                expect(loc("#ciResults tbody tr")).to_have_count(0)
                org.select_option("team|Interiors")
                expect(loc("#ciResults tbody tr")).to_have_count(12)
                expect(loc("#ciWritten")).to_contain_text("12 written")
                tap("#ciNext")
                page.wait_for_url("**shift=second**")
                check("team|Interiors")
                expect(loc("#ciBody")).to_have_attribute("aria-busy", "false")
                tap('[data-action="ci:tab-close"]')
                matches = loc("#ciResults tbody tr")
                assert matches.count() > 0 and all(
                    "Interiors" in t for t in matches.all_inner_texts()
                )
                tap('[data-org-jump="mbu|Completion"]')
                check("mbu|Completion")
                tap('[data-org-jump="fgi|"]')
                check("fgi|")
            fits()
        page.goto(url + "customer?shift=day")
        expect(loc("#main tbody tr").first).to_be_visible()
        expect(org).to_have_count(0)
        assert "Systems" not in loc("#main").inner_text()
        assert not errors, errors
        print(
            "PASS",
            engine,
            width,
            "15 role views, hierarchy, cross-team context, task and inspection exports, clean customer",
            flush=True,
        )
    finally:
        page.close()


def main():
    with (
        TemporaryDirectory() as tmp,
        serve("127.0.0.1", 0, Path(tmp) / "role.db") as server,
        sync_playwright() as pw,
    ):
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            for engine in os.getenv("ENGINES", "chromium").split(","):
                path = os.getenv(
                    engine.upper(),
                    "/usr/bin/chromium" if engine == "chromium" else None,
                )
                with getattr(pw, engine).launch(executable_path=path) as browser:
                    for width in os.getenv("WIDTHS", "1440,390,320").split(","):
                        exercise(
                            browser,
                            engine,
                            int(width),
                            f"http://127.0.0.1:{server.server_port}/",
                        )
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
