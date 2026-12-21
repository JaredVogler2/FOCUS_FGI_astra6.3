"""Check mobile reporting scope against the served forecast and untouched dispatch."""

from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import os

from playwright.sync_api import expect


def verify_hierarchy(page, width, engine, model, url, timeline="outlook"):
    ahead = timeline == "outlook"
    loc = page.locator
    mobile = width < 681
    control = loc("#evScope")
    heading = loc(".fpPrice strong" if ahead else ".evNumber")

    def tap(selector):
        target = loc(selector).first
        target.tap() if mobile else target.click()

    def tab(name):
        box = (
            "#dock"
            if width <= 700 and ahead and name in ("work", "tracker", "results")
            else ".evViews"
        )
        tap(f'{box} [data-action="econ:{name}"]')
        expect(loc("#ev")).to_have_attribute("data-view", name)

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
            width,
            page.url,
        )
        wide = page.evaluate("""()=>[...document.querySelectorAll('.evScope, .evScopeChoice,.evScopeData,.evPanel,.fpCard,#evBody .tablewrap,dialog[open]')]
            .filter(n=>n.clientWidth && n.scrollWidth>n.clientWidth+1)
            .map(n=>[n.className,n.id,n.scrollWidth,n.clientWidth])""")
        assert not wide, (width, page.url, wide)

    def check(value):
        parsed = parse_qs(urlsplit(page.url).query)
        assert parsed.get("scope", ["fgi:"]) == [value], page.url
        expect(control).to_have_value(value)
        expect(loc(".evFoot")).to_contain_text(plan_id[:12])
        expect(heading).to_have_text(price)
        assert loc("#evBoard").get_attribute("href") == link
        fits()

    def verify_report(scope, report):
        expect(loc(".evScopeTitle")).to_be_visible(timeout=45000)
        links = loc(".evScopeLink strong")
        expect(links).to_have_text(
            [
                f"{n:,}"
                for n in (
                    report["open"],
                    report["next_shift"],
                    report["conditional_sois"]
                    if ahead
                    else sum(report["blocked"].values()),
                )
            ]
        )
        check(scope)

    page.goto(url + "/?cut=busy#" + timeline)
    expect(control).to_have_value("fgi:")
    plan_id = model.identity("busy")["plan_id"]
    price = heading.inner_text()
    link = loc("#evBoard").get_attribute("href")
    qa = model.page("busy", level="team", unit="qa")
    quality = qa["scope"]
    work = model.page("busy", level="team", unit="work")["scope"]
    control.select_option("team:qa")
    verify_report("team:qa", quality)
    expect(loc("button.evPlane")).to_have_count(len(quality["aircraft"]))
    tab("work")
    expect(loc("#evList tbody tr")).to_have_count(50)
    assert loc("#evList tr td:first-child button:first-child").evaluate_all(
        "rs=>rs.map(n=>n.textContent)"
    ) == [r["soi"] for r in qa["items"]]
    if width <= 700:
        tap(".evSkip")
        expect(loc("#evList")).to_be_focused()
        expect(loc("#evList tbody tr").first).to_be_in_viewport()
    tap('#evList [data-action="econ:next"]')
    expect(loc("#evList .evPage").first).to_contain_text("51–100")
    expected = model.page("busy", level="team", unit="qa", offset=50)
    expect(loc("#evList tbody tr").first).to_contain_text(expected["items"][0]["soi"])
    fits()
    if os.getenv("SCREENSHOTS") and engine == "chromium":
        folder = Path(os.environ["SCREENSHOTS"])
        folder.mkdir(parents=True, exist_ok=True)
        page.evaluate("scrollTo(0,0)")
        page.screenshot(path=folder / f"scope-{timeline}-{width}.png")
    tap('.evScopeLink[data-action="econ:committed"]')
    expect(loc("#fleetFilter [name=status]")).to_have_value("Committed")
    expect(loc("#evList .evPage").first).to_contain_text(
        "of " + str(quality["next_shift"])
    )
    tab("people")
    targets = loc(".evTarget")
    for i, name in enumerate(("critical", "development")):
        expected = quality["crew"][name]
        expect(targets.nth(i)).to_contain_text(
            f"{expected['satisfied']} / {expected['opportunities']}"
        )
    check("team:qa")
    tab("tracker")
    expect(loc("#evUnit")).to_have_value("team:qa", timeout=45000)
    expect(loc("#evTracker .evSection")).to_contain_text(
        f"{quality['next_shift']} frozen SOIs"
    )
    loc("#evUnit").select_option("mbu:Assembly")
    expect(loc("#evTracker .evSection")).to_contain_text(
        f"Assembly · {work['next_shift']} frozen SOIs"
    )
    tab("results")
    expect(loc("#frCriteria [name=scope]")).to_have_value("mbu:Assembly", timeout=45000)
    loc("#frCriteria [name=scope]").select_option("team:qa")
    expect(loc("#frScope")).to_contain_text("Quality")
    tab("planes")
    verify_report("team:qa", quality)
    page.reload()
    verify_report("team:qa", quality)
    if ahead:
        tab("parts")
        expect(loc(".fpCard")).to_have_count(len(quality["parts"]))
        expect(loc(".fpHold")).to_have_count(len(quality["holds"]))
        if quality["holds"]:
            expect(loc(".fpHold").first).to_contain_text(
                f"{quality['holds']['A29']:,} SOIs"
            )
        control.select_option("mbu:Assembly")
        verify_report("mbu:Assembly", work)
        card = loc('[data-impact="SIM-LONG"]')
        expect(card).to_contain_text("2031-02-12")
        tap('[data-impact="SIM-LONG"] .fpRelated')
        expect(loc("#fpLinked")).to_contain_text(
            f"{work['parts']['SIM-LONG']:,} linked SOIs", timeout=45000
        )
        fits()
        tap('[aria-label="Close panel"]')
    control.select_option("superintendent:Position 1")
    verify_report("superintendent:Position 1", model.page("busy", level="fgi")["scope"])
    # A position from the next shift cannot acquire another crew by accident.
    loc("#evCut").select_option("quiet")
    expect(loc("#evBody")).to_contain_text("unavailable at this cutoff")
    expect(loc("button.evPlane")).to_have_count(0)
    tap(".evScopeReset")
    expect(control).to_have_value("fgi:")
    tab("planes")
    expect(loc("button.evPlane")).to_have_count(30)
    fits()
    print(
        "PASS",
        timeline,
        engine,
        width,
        "opening organization, paged SOIs, crew, tracker, results and isolation",
        flush=True,
    )
