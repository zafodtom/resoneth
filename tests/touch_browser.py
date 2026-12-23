"""Exercise the kiosk at native resolution. Network endpoints simulated in this UI test."""
import shutil
import threading
from playwright.sync_api import sync_playwright, expect
from player.linux.resoneth_touch.__main__ import make_server


def check_touch(browser, width=800, height=480):
    with make_server(0) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        page = browser.new_page(viewport={"width":width, "height":height}, has_touch=True)
        page.set_default_timeout(5000)
        commands, errors = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        track = dict(title="Číslo jedna " * 15, artist="Žluťoučký " * 20, album="Album", genre="Rock",
                     id="test", preference=0, codec="FLAC", bits=24, sample_rate=96000, channels=2)
        state = dict(ready=True, online=True, state="pause", entry_id="current", revision=8,
                     cursor=10, total=100, elapsed=45, duration=120, track=track, mode="sequential")

        def command(route):
            data = route.request.post_data_json
            commands.append(data)
            if data["action"] == "play":
                state["state"] = "play"
            if data["action"] == "seek":
                state["elapsed"] = data["position"]
            route.fulfill(json={"ok":True})

        try:
            page.route("**/state", lambda r: r.fulfill(json=state))
            page.route("**/command", command)
            page.route("**/ambient", lambda r: r.fulfill(json=dict(
                options=dict(enabled=True,idle=120,while_playing=True),photo=None)))
            page.clock.install()
            page.goto(f"http://127.0.0.1:{server.server_port}")
            expect(page.locator("#connection")).to_have_text("11/100")
            expect(page.locator("#player-clock")).to_have_text(__import__("re").compile(r"^\d{2}:\d{2}$"))
            assert page.locator(".transport button").count() == 8
            assert page.evaluate("""() => {const a=[...document.querySelectorAll(".transport button")].map(e=>e.getBoundingClientRect());return a.every(r=>Math.abs((r.top+r.bottom)/2-(a[0].top+a[0].bottom)/2)<1 && r.width>=60 && r.height>=60)}""")
            assert page.evaluate("""() => sourceFormat({codec:"DSF",sample_rate:2822400,channels:2})""") == "DSD64 · 2,8224 MHz · Stereo"
            assert page.evaluate("""() => [...document.querySelectorAll('main button,#status,#seek')].every(e=>{
              const r=e.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight
            }) && document.querySelector('#status').getBoundingClientRect().bottom <=
            document.querySelector('.track').getBoundingClientRect().bottom+1""")
            page.locator('[data-action="play"]').tap()
            expect(page.locator("#status")).to_have_text("Přehrává se")
            page.wait_for_function("() => !busy")
            page.locator("#seek").tap(position={"x":300,"y":20})
            expect(page.locator("#elapsed")).not_to_have_text("0:45")
            page.wait_for_function("() => !busy")
            assert commands[-1]["action"] == "seek"
            box = page.locator("#seek").bounding_box()
            assert abs(commands[-1]["position"] - round(300 / box["width"] * 119)) <= 1
            # Hold across polling, move, release: exactly one final seek.
            count = len(commands)
            page.mouse.move(box["x"] + box["width"] * .2, box["y"] + 20)
            page.mouse.down()
            page.mouse.move(box["x"] + box["width"] * .8, box["y"] + 20)
            page.clock.run_for(2000)
            assert len(commands) == count
            with page.expect_response(lambda r: r.url.endswith('/command') and r.request.method=='POST'):
                page.mouse.up()
            expect(page.locator("#seek")).to_be_enabled()
            page.wait_for_function("() => !busy")
            assert len(commands) == count + 1 and abs(commands[-1]["position"] - 95) <= 1
            # Cancel must not send a command.
            page.mouse.move(box["x"] + 20, box["y"] + 20)
            page.mouse.down()
            page.locator("#seek").dispatch_event("pointercancel", {"pointerId":1})
            page.mouse.up()
            assert len(commands) == count + 1
            expect(page.locator("#seek")).to_be_enabled()
            page.locator('[data-action="random"]').tap()
            page.locator("#cancel").tap()
            assert [c["action"] for c in commands] == ["play","seek","seek"], commands
            page.locator('[data-action="random"]').tap()
            page.locator("#replace").tap()
            expect(page.locator("#feedback")).to_have_text("")
            expect(page.locator("#status")).to_have_text("Přehrává se")
            page.wait_for_function("() => !busy")
            assert commands[-1]["confirm"] is True
            page.locator("#power-menu").tap()
            expect(page.locator("#power-dialog")).to_be_visible()
            page.locator("#power-cancel").tap()
            expect(page.locator("#power-dialog")).to_be_hidden()
            for _ in range(3):
                page.clock.fast_forward(125000)
                expect(page.locator("#ambient")).to_be_visible()
                expect(page.locator(".ambient-brand")).to_be_visible()
                expect(page.locator("main")).to_be_hidden()
                assert page.locator("#credit").count() == 0
                page.touchscreen.tap(268,342)
                expect(page.locator("#ambient")).to_be_hidden()
                page.clock.run_for(100)
                expect(page.locator("main")).to_be_visible()
                assert not page.locator("body").evaluate("(e) => e.classList.contains('ambient-repaint')")
                assert page.evaluate("""() => getComputedStyle(document.querySelector('#ambient')).display === 'none' &&
                    [...document.querySelectorAll('#ambient *')].every(e => e.getClientRects().length === 0)""")
                frozen = page.locator("#clock").text_content()
                page.clock.fast_forward(61000)
                assert page.locator("#clock").text_content() == frozen
                expect(page.locator("#ambient")).to_be_hidden()
            state.update(ready=False, online=False)
            expect(page.locator("#connection")).to_have_text("Přehrávač offline")
            expect(page.locator("#seek")).to_be_disabled()
            state.update(ready=True, online=True)
            expect(page.locator("#seek")).to_be_enabled()
            page.wait_for_function("() => !busy")
            assert len(commands)==4 and not errors, (commands,errors)
        finally:
            page.close()
            server.shutdown()
            thread.join()


if __name__=="__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"))
        check_touch(browser)
        check_touch(browser, 1024, 600)
        browser.close()
