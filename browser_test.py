"""Test the local app with a temporary database and no provider keys."""

import os, sys, tempfile, subprocess, shutil, time
from playwright.sync_api import sync_playwright, expect


def check():
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            executable_path=shutil.which("chromium"),
            args=[
                "--no-sandbox",
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
            ],
        )
        errors = []

        def page(path="", mobile=False):
            p = b.new_page(
                viewport={"width": 390, "height": 844}
                if mobile
                else {"width": 1380, "height": 960}
            )
            p.set_default_timeout(7500)
            p.on("pageerror", lambda e: errors.append(str(e)))
            if not os.getenv("ONLINE_MAP"):
                p.route("https://tile.openstreetmap.org/**", lambda r: r.abort())
            p.goto("http://127.0.0.1:8177/" + path)
            p.wait_for_selector("#app:not([hidden]),#desk:not([hidden])")
            assert p.evaluate("document.body.scrollWidth<=innerWidth")
            return p

        p = page()
        expect(p.locator("#tools")).to_be_hidden()
        expect(p.locator("#manual")).to_be_hidden()
        expect(p.locator("#review")).to_be_hidden()
        expect(p.locator("#cards article")).to_have_count(0)
        p.fill("#phrase", "Anand Vihar")
        p.click("#hint")
        expect(p.locator("#chat div").last).to_contain_text("How many")
        expect(p.locator("#review")).to_be_hidden()
        p.fill("#phrase", "family of five with wheelchair")
        p.click("#hint")
        expect(p.locator("#selection")).to_contain_text("NS ")
        expect(p.locator("#summary")).to_contain_text("Anand Vihar")
        expect(p.locator("#summary")).to_contain_text("5 people")
        expect(p.locator("#cards article").first).to_contain_text(" km")
        if os.getenv("ONLINE_MAP"):
            expect(p.locator(".pin.chosen")).to_be_in_viewport()
            p.wait_for_timeout(1700)
            p.screenshot(path="delhi.png")
        p.click("#clear")
        expect(p.locator("#review")).to_be_hidden()
        p.click("#mode")
        p.select_option("#area", "KG")
        p.click("#family")
        for _ in range(3):
            p.click("#plus")
        expect(p.locator("#selection")).to_contain_text("NS 23")
        p.wait_for_timeout(1600)
        if os.getenv("ONLINE_MAP"):
            assert p.locator(".leaflet-tile-loaded").count()
        p.locator("[data-info]").first.click()
        expect(p.locator("dialog .event")).to_have_count(7)
        if os.getenv("ONLINE_MAP"):
            p.click("#walk")
            p.wait_for_timeout(3500)
            print("Route", p.inner_text("#mapnote"))
        else:
            p.click("#close")
        p.click("#pin")
        p.locator("#map").click(position={"x": 230, "y": 155})
        expect(p.locator("#area")).not_to_have_value("KG")
        p.click("#locate")
        p.fill("#lookup", "Anand Vihar")
        p.locator("#suggest button").first.click()
        expect(p.locator("#area")).to_have_value("AV")
        p.click("#assistantTitle")
        for text, question in [
            ("Kashmere Gate family", "How many"),
            ("चार", "step-free"),
            ("no", "matches across Delhi"),
        ]:
            p.fill("#phrase", text)
            p.click("#hint")
            expect(p.locator("#chat div").last).to_contain_text(question)
        expect(p.locator("#consent")).not_to_be_checked()
        p.check("#consent")
        p.click("#submit")
        expect(p.locator("#status")).to_contain_text("Awaiting")
        desk = page("desk")
        desk.fill("#secret", "local-fixture")
        desk.click("#login button")
        desk.click("[data-act=decline]")
        expect(p.locator("#status")).to_contain_text("Declined")
        p.reload()
        p.click("[data-next]")
        expect(p.locator("#status")).to_contain_text("Skipped")
        expect(desk.locator("#queue")).to_contain_text("NS 161")
        desk.click("[data-act=accept]")
        expect(p.locator("#status")).to_contain_text("Request accepted")
        p.click("#reset")
        p.click("#mode")
        p.select_option("#area", "AV")
        expect(p.locator("#review")).to_be_visible()
        p.check("#consent")
        p.click("#submit")
        p.click("#cancel")
        expect(p.locator("#status")).to_contain_text("cancelled")
        m = page("directory", True)
        expect(m.locator("#resultTitle")).to_contain_text("383")
        m.select_option("#area", "SKK")
        m.click("#family")
        expect(m.locator("#review")).to_be_visible()
        m.fill("#filter", "NS 254")
        expect(m.locator("#cards article")).to_have_count(1)
        expect(m.locator("#selection")).to_contain_text("NS 254")
        m.click("[data-info]")
        assert not m.locator("#walk").count()
        m.click("#close")
        m.click("#lang")
        expect(m.locator("#title")).to_contain_text("सूची")
        assert m.evaluate("document.body.scrollWidth<=innerWidth")
        print(
            "Directory, map, Hindi, multi-turn, decline, skip, reload, accept and cancel OK"
        )
        chat = page("", True)
        chat.route(
            "**/api/guide",
            lambda route: route.fulfill(
                json=dict(
                    reply="Context received: " + route.request.post_data_json["text"],
                    mode="groq",
                    memory={},
                    informational=True,
                    choices=[],
                )
            ),
        )
        chat.fill("#phrase", "Can I compare places?")
        chat.click("#hint")
        expect(chat.locator("#chat div").last).to_have_text(
            "Context received: Can I compare places?"
        )
        expect(chat.locator("#review")).to_be_hidden()
        assert "groq" not in chat.inner_text("body").lower()
        voice = page("", True)
        config = voice.request.get("http://127.0.0.1:8177/api/options").json()
        voice.route(
            "**/api/options",
            lambda r: r.fulfill(json=config | dict(voice_enabled=True)),
        )

        def transcribe(r):
            assert len(r.request.post_data_buffer) > 100
            r.fulfill(json={"text": "चार लोग"})

        voice.route("**/api/transcribe?language=hi", transcribe)
        voice.reload()

        voice.click("#voiceTitle")
        voice.select_option("#language", "hi-IN")
        voice.click("#mic")
        expect(voice.locator("#mic")).to_have_text("Stop")
        voice.wait_for_timeout(800)
        voice.click("#mic")
        expect(voice.locator("#phrase")).to_have_value("चार लोग")
        assert not errors, errors
        print("Chromium microphone and mocked Groq response OK")
        b.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(
            os.environ,
            DB_PATH=tmp + "/test.db",
            PORT="8177",
            OPERATOR_KEY="local-fixture",
            AGENT_PROVIDER="off",
            OFFER_TTL_SECONDS="300",
        )
        proc = subprocess.Popen(
            [sys.executable, "run.py"], env=env, stdout=subprocess.DEVNULL
        )
        try:
            time.sleep(2)
            assert proc.poll() is None
            check()
        finally:
            proc.terminate()
            proc.wait()
