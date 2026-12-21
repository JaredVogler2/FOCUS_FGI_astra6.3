"""Check interaction stability when a tracker response or role change is delayed."""

from http.server import ThreadingHTTPServer
import os
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from check_hosted import Rewritten

# Keep the application's real requests and responses. Hold only delivery to JS.
HOLD = """() => {
    let gate;
    const original = window.fetch;
    window.holdNext = (match) => {
        document.documentElement.dataset.delivery = "pending";
        gate = match;
    };
    window.fetch = async (...args) => {
        const response = await original(...args);
        if (gate && args[0].includes(gate)) {
            gate = "";
            await new Promise(resolve => {
                window.release = resolve;
                document.documentElement.dataset.delivery = "held";
            });
        }
        return response;
    };
}"""


def exercise(browser, engine, width, url):
    mobile = width < 681
    page = browser.new_page(
        viewport={"width": width, "height": 870},
        has_touch=mobile,
        is_mobile=mobile and engine != "firefox",
    )
    errors = []
    page.set_default_timeout(9000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    loc = page.locator

    def choose(name):
        button = loc(name).first
        button.tap() if mobile else button.click()

    def hold(part):
        page.evaluate("s => window.holdNext(s)", part)

    def release():
        page.evaluate("window.release()")

    def start_report():
        choose("#main [data-action=report]")
        expect(loc("#drawer[open] #report")).to_be_visible()
        loc("#report textarea").fill("Keep this synthetic draft intact")

    def preserved():
        expect(loc("#drawer[open] #report textarea")).to_have_value(
            "Keep this synthetic draft intact"
        )
        choose("#drawer [data-action=close]")

    try:
        page.goto(url + "/#overview")
        expect(loc("h1")).to_have_text("Shift overview")
        page.evaluate(HOLD)
        hold("api/v1/tracker?")
        page.goto(url + "/#mechanic")
        expect(loc("h1")).to_have_text("My work")
        expect(loc("html")).to_have_attribute("data-delivery", "held")
        report = loc("#main [data-action=report]").first
        before = report.bounding_box()
        expect(loc("#watch")).to_have_attribute("aria-busy", "true")
        release()
        expect(loc("#watch")).to_have_attribute("aria-busy", "false")
        expect(loc("#watch")).to_contain_text("Original roster retained")
        after = report.bounding_box()
        movement = max(abs(before[k] - after[k]) for k in before)
        print("Tracker arrival", engine, width, "move px", movement, flush=True)
        assert movement < 1, (before, after)
        start_report()
        preserved()

        # Simulate switching roles on a slow connection. Finish the old lookup
        # after a different report opens, then wait for the real handler to end.
        page.goto(url + "/#dispatch")
        expect(loc("h1")).to_have_text("Lead dispatch")
        expect(loc("#watch")).to_have_attribute("aria-busy", "false")
        page.evaluate("""() => {
            const inspectJob = window.inspect;
            window.inspect = (...args) => window.lastLookup = inspectJob(...args);
        }""")
        hold("api/v1/jobs/")
        choose(".jobtitle")
        expect(loc("html")).to_have_attribute("data-delivery", "held")
        page.keyboard.press("Escape")
        page.goto(url + "/#mechanic")
        expect(loc("h1")).to_have_text("My work")
        start_report()
        release()
        page.evaluate("() => window.lastLookup")
        preserved()

        # A late confirmation still belongs in the journal. It must leave
        # whatever the user has opened in the meantime alone.
        choose(".jobtitle")
        expect(loc("#handoff")).to_be_visible()
        hold("api/v1/demo-journal")
        page.evaluate("""() => {
            const button = document.querySelector("#handoff button");
            window.saveDone = new Promise(resolve => {
                const observer = new MutationObserver(() => {
                    if (!button.disabled) {
                        observer.disconnect();
                        resolve();
                    }
                });
                observer.observe(button, {attributes:true,attributeFilter:['disabled']});
            });
        }""")
        choose("#handoff button")
        expect(loc("html")).to_have_attribute("data-delivery", "held")
        choose("#drawer [data-action=close]")
        start_report()
        release()
        page.evaluate("() => window.saveDone")
        preserved()
        choose(".jobtitle")
        expect(loc("#drawer .handoff")).to_contain_text("Acknowledged")

        # Answers for a closed evidence panel cannot install old context.
        page.evaluate("""() => {
            const ask = window.query;
            window.query = (...args) => window.lastAnswer = ask(...args);
        }""")
        hold("api/v1/ask")
        choose("#drawer [data-action^='ask:']")
        expect(loc("html")).to_have_attribute("data-delivery", "held")
        choose("#drawer [data-action=close]")
        start_report()
        release()
        page.evaluate("() => window.lastAnswer")
        preserved()
        choose("[data-action=ask]")
        expect(loc("#conversation")).to_be_empty()
        hold("api/v1/ask")
        loc("#ask input").fill("Top blockers")
        choose("#ask button")
        expect(loc("html")).to_have_attribute("data-delivery", "held")
        expect(loc("#ask button")).to_be_disabled()
        loc("#ask input").fill("Explain score")
        release()
        expect(loc("#conversation .question")).to_have_text("Top blockers")
        expect(loc("#ask button")).to_be_enabled()
        expect(loc("#ask input")).to_have_value("Explain score")
    finally:
        page.close()
    assert not errors, errors
    print("PASS", engine, width, "delayed observation and role changes", flush=True)


def main():
    with (
        ThreadingHTTPServer(("127.0.0.1", 0), Rewritten) as server,
        sync_playwright() as pw,
    ):
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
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
                            f"http://127.0.0.1:{server.server_port}",
                        )
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
