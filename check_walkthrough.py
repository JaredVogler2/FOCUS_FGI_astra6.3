"""Exercise the phone video with real media decoding, chapters and transcript."""

import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect
from check_fleet_inspections import main


def exercise(browser, engine, width, url, timeline):
    phone = width < 700
    height = {320: 667, 390: 844, 568: 320, 768: 1024}.get(width, 900)
    context = browser.new_context(
        viewport={"width": width, "height": height},
        has_touch=phone,
        is_mobile=phone and engine != "firefox",
        timezone_id="America/New_York",
    )
    context.set_default_timeout(30000)
    seen, errors = [], []
    origin = urlsplit(url)
    prefix = origin.path + "/"
    source = url + "/walkthrough.html"

    def watch(request):
        parsed = urlsplit(request.url)
        path = parsed.path
        # WebKit creates local image blobs for its built-in video controls.
        # They are never HTTP fetches. Verify type and origin separately.
        if parsed.scheme == "blob":
            asset = urlsplit(path)
            if not (
                engine == "webkit"
                and request.resource_type == "image"
                and request.method == "GET"
                and asset[:2] == origin[:2]
                and re.fullmatch("/[0-9a-f-]{36}", asset.path)
            ):
                errors.append(("unexpected blob", request.resource_type))
            return
        if parsed[:2] != origin[:2] or request.method != "GET":
            errors.append((request.method, parsed.scheme, parsed.netloc))
        if path == "/favicon.ico":
            return
        if not path.startswith(prefix):
            errors.append((request.method, path))
        seen.append(path.removeprefix(prefix))

    context.on("request", watch)
    context.on("page", lambda p: p.on("pageerror", lambda e: errors.append(str(e))))
    context.on(
        "response",
        lambda r: errors.append((r.status, r.url))
        if r.status >= 400 and not r.url.endswith("/favicon.ico")
        else None,
    )
    page = context.new_page()

    def click(el):
        el.tap() if phone else el.click()

    def screen(label):
        assert not errors, errors
        wide = page.evaluate("""()=>[document.documentElement,...document.querySelectorAll('main,.bar,.stage,.controls,.tabs,#segments,.cue,.words,.downloads')]
           .filter(e=>e.clientWidth && e.scrollWidth>e.clientWidth+1)
           .map(e=>e.id || e.className || e.tagName)""")
        assert not wide, (label, width, wide)
        if engine == "chromium" and os.getenv("SCREENSHOTS"):
            folder = Path(os.environ["SCREENSHOTS"])
            folder.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=folder / f"guide-{width}-{label}.png")

    def ready(target, playing=True):
        result = movie.evaluate(
            """(m,[t,play])=>new Promise(resolve=>{
          const limit=performance.now()+24000;
          function step(){
            if(!m.error && !m.seeking && m.readyState>=2 && m.videoWidth===1080 && m.videoHeight===1920 &&
                m.currentTime>=t-.08 && m.currentTime<t+5 && (!play||(!m.paused && m.currentTime>t+.07))) return resolve(true);
            if(m.error||performance.now()>limit)return resolve([m.error?.message,m.readyState,m.seeking,m.paused,m.currentTime,m.videoWidth,m.videoHeight,
                m.networkState,m.playbackRate,Array.from({length:m.buffered.length},(_,i)=>[m.buffered.start(i),m.buffered.end(i)])]);
            requestAnimationFrame(step);
          } step()})""",
            [target, playing],
        )
        assert result is True, (target, result)

    try:
        # Check the entry point without paying for the movie on a board read.
        if width == 390:
            page.goto(url + "/?cut=busy#outlook")
            link = page.locator("#roleHome .rsFilm")
            expect(link).to_be_visible(timeout=35000)
            expect(link).to_have_attribute("href", "./walkthrough.html")
            assert not any(path.startswith("walkthrough.") for path in seen)
            screen("entry")
            seen.clear()
            opener = page
            with context.expect_page() as opened:
                click(link)
            page = opened.value
            page.wait_for_load_state("domcontentloaded")
            assert page.url == source
            assert page.evaluate("window.opener===null")
            assert opener.url == url + "/?cut=busy#outlook"
            opener.close()
        else:
            page.goto(source, wait_until="domcontentloaded")
        loc = page.locator
        movie = loc("#video")
        expect(loc("#startFilm")).to_be_visible()
        expect(loc("#startFilm")).to_have_text("Play walkthrough")
        expect(loc("#alert")).to_be_hidden()
        expect(loc(".cue")).to_have_count(18)
        expect(loc("#pick option")).to_have_count(18)
        expect(loc(".fresh")).to_have_count(5)
        expect(loc(".kicker")).to_contain_text("11:17")
        expect(loc(".words").first).to_be_hidden()
        expect(loc("#previous")).to_be_disabled()
        expect(loc(".open")).to_have_attribute("href", "./?cut=busy#outlook")
        assert movie.evaluate(
            """m=>m.paused && m.hasAttribute('playsinline') &&
               (!('playsInline' in m) || m.playsInline) && !m.autoplay && !m.muted"""
        )
        screen("start")
        click(loc("#startFilm"))
        ready(0)
        assert movie.evaluate(
            "m=>m.controls && !document.fullscreenElement && !m.muted && Math.abs(m.duration-676.6)<.05"
        )
        expect(movie).to_be_in_viewport(ratio=0.99)
        if not phone:
            loc("#rate").select_option("1.5")
            expect(movie).to_have_js_property("playbackRate", 1.5)
        chapters = loc(".cue").evaluate_all(
            "rows=>rows.map(e=>[e.hash,Number(e.dataset.seconds)])"
        )
        for index, (key, at) in enumerate(chapters[1:], 1):
            loc("#pick").select_option(str(index))
            ready(at)
            assert page.url == source + key
            expect(loc(".cue[aria-current]")).to_have_attribute("href", key)
            if key in ("#parts", "#command", "#impact", "#integrations"):
                screen(key[1:])
        expect(loc("#next")).to_be_disabled()
        click(loc("#previous"))
        ready(chapters[-2][1])
        click(loc("#next"))
        ready(chapters[-1][1])
        movie.evaluate("m=>{m.currentTime=m.duration-.3}")
        expect(loc("#startFilm")).to_have_text("Play again", timeout=15000)
        click(loc("#startFilm"))
        ready(0)
        movie.evaluate("m=>m.pause()")
        click(loc("#textMode"))
        expect(loc(".words").first).to_be_visible()
        expect(loc("#segments")).to_contain_text("SIM-P401")
        expect(loc("#segments")).to_contain_text("35,145")
        expect(loc("#segments")).to_contain_text("12,900")
        expect(loc("#segments")).to_contain_text("fleet_decisions")
        screen("transcript")
        for hash_value in ("#command", "#integrations"):
            jump = loc(f'.quick a[href="{hash_value}"]')
            expect(jump).to_be_visible()
            row = loc(f'.cue[href="{hash_value}"]')
            expect(jump).to_contain_text(row.locator(".time").inner_text())
            click(jump)
            ready(dict(chapters)[hash_value])
            expect(row).to_have_attribute("aria-current", "step")
            assert page.url == source + hash_value
        click(loc('.cue[href="#tracker"]'))
        ready(chapters[6][1])
        assert page.url.endswith("#tracker")
        assert not any(path.startswith("api/") for path in seen), seen
        page.reload(wait_until="domcontentloaded")
        expect(loc("#startFilm")).to_have_text("Play chapter")
        expect(loc("#pick")).to_have_value("6")
        click(loc("#startFilm"))
        ready(chapters[6][1])
        expect(loc("#alert")).to_be_hidden()
        assert not errors, errors
        if width == 390:
            # Opening the new link from Help must select the right chapter
            # without a play gesture or any dispatch identifiers in the URL.
            for hash_value, at in chapters[10:15]:
                page.goto("about:blank")
                page.goto(source + hash_value, wait_until="domcontentloaded")
                expect(loc("#startFilm")).to_have_text("Play chapter")
                expect(movie).to_have_js_property("paused", True)
                expect(loc(".cue[aria-current]")).to_have_attribute("href", hash_value)
                click(loc("#startFilm"))
                ready(at)
                assert page.url == source + hash_value
            assert not any(path.startswith("api/") for path in seen), seen
        if width == 390 and url.startswith("http://127.0.0.1"):
            # After the real playback checks, simulate a buffered decoder stuck
            # on a chapter's first frame. Restore the native properties as soon
            # as it restarts. The new seek and playback must succeed for real.
            loc("#rate").select_option("1.5")
            loc("#pick").select_option("7")
            target = chapters[7][1]
            ready(target)
            restarted = movie.evaluate(
                """(m,t)=>new Promise(resolve=>{
                    const finish=result=>{
                      for(const p of ["readyState","currentTime","buffered"]) delete m[p];
                      resolve(result);
                    };
                    const timeout=setTimeout(()=>finish(false),6000);
                    m.addEventListener("emptied",()=>{clearTimeout(timeout);finish(true)}, {once:true});
                    Object.defineProperties(m,{
                      readyState:{configurable:true,value:2},
                      currentTime:{configurable:true,value:t+.02},
                      buffered:{configurable:true,value:{length:1,start:()=>0,end:()=>m.duration}}
                    });
                })""",
                target,
            )
            assert restarted, "Buffered decoder did not restart"
            ready(target)
            expect(movie).to_have_js_property("playbackRate", 1.5)
            expect(loc("#pick")).to_have_value("7")
            assert page.url == source + chapters[7][0]
            # The readable lesson must still work with no video decoder or media connection.
            # Use a distinct source so Firefox cannot reuse its decoded copy.
            failed = []

            def offline(route):
                failed.append(route.request.url)
                route.abort()

            page.route("**/walkthrough.mp4?offline", offline)
            movie.evaluate("m=>{m.src='./walkthrough.mp4?offline';m.load()}")
            expect(loc("#alert")).to_be_visible(timeout=15000)
            assert failed, "Missing media request never ran"
            expect(loc(".words").first).to_be_visible()
            expect(loc("#startFilm")).to_be_hidden()
            expect(loc("#segments")).to_contain_text("Fulfillment")
            click(loc('.cue[href="#confidence"]'))
            expect(loc('.cue[href="#confidence"] + .words')).to_be_in_viewport()
            screen("no-media")
        assert not errors, errors
        print(
            "PASS",
            engine,
            width,
            "18 chapters, playback, seeking, end and replay, transcript and direct links",
            flush=True,
        )
    finally:
        context.close()


if __name__ == "__main__":
    main(exercise, __doc__)
