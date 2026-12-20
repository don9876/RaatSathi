"""Run separately with Playwright and a Chromium binary."""

import os
import shutil
import subprocess
import sys
import tempfile
import time

from playwright.sync_api import expect, sync_playwright


def check():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=shutil.which("chromium"),
            args=[
                "--no-sandbox",
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
            ],
        )

        def page(path):
            p = browser.new_page(viewport={"width": 390, "height": 844})
            p.goto("http://127.0.0.1:8177/" + path)
            assert p.evaluate("document.body.scrollWidth <= innerWidth")
            return p

        voice = page("")
        voice.route(
            "**/api/options", lambda route: route.fulfill(json={"voice_enabled": True})
        )

        def transcript(route):
            assert len(route.request.post_data_buffer) > 100
            route.fulfill(json={"text": "चार लोग"})

        voice.route("**/api/transcribe?language=hi", transcript)
        voice.reload()
        voice.click("#request > details summary")
        voice.click("#mic")
        expect(voice.locator("#mic")).to_have_text("Stop")
        voice.wait_for_timeout(900)
        voice.click("#mic")
        expect(voice.locator("#phrase")).to_have_value("चार लोग")
        voice.close()
        print("Chromium fake microphone recording + mocked transcription OK")
        user = page("")
        user.add_init_script("""
            window.SpeechRecognition = class {
              start() { window.rec = this; }
              abort() { this.onend(); }
            };
        """)
        expect(user.locator("#matches")).to_contain_text("8 matching desks")
        user.fill("[name=people]", "8")
        user.check("[name=step]")
        expect(user.locator("#matches")).to_contain_text("5 matching desks")
        user.reload()
        directory = page("directory")
        expect(directory.locator("#ask")).to_be_hidden()
        directory.wait_for_load_state("networkidle")
        expect(directory.locator("#ask")).to_be_hidden()
        directory.route(
            "**/api/options",
            lambda route: route.fulfill(
                json={"agent_enabled": True, "provider": "fixture"}
            ),
        )

        def simulate(route):
            snapshot = directory.request.get(
                "http://127.0.0.1:8177/api/directory"
            ).json()
            route.fulfill(
                json=dict(
                    status="searched",
                    location="254",
                    people=1,
                    family=False,
                    dates=snapshot["dates"],
                    records=[r for r in snapshot["records"] if r["code"] == 254],
                )
            )

        directory.route("**/api/assistant", simulate)
        directory.reload()
        directory.fill("#question", "NS 254")
        directory.click("#submit")
        expect(directory.locator("#note")).to_contain_text("Searched 254")
        expect(directory.locator(".card")).to_have_count(1)
        directory.fill("#search", "255")
        expect(directory.locator(".card strong")).to_contain_text("NS 255")
        print("Hosted search UI fixture + manual reset OK")
        directory.fill("#search", "254")
        expect(directory.locator(".card strong")).to_contain_text("Sarai Kale Khan")
        directory.click("summary")
        expect(directory.locator("tr")).to_have_count(7)
        directory.fill("#search", "nonexistent locality")
        expect(directory.locator("#count")).to_contain_text("0 results")
        print("Directory lookup and history OK")
        user.click("#request > details summary")
        expect(user.locator("#request > details #hint")).to_have_count(1)
        expect(user.locator("#privacy")).to_be_hidden()
        user.click("#mic")
        assert user.evaluate("rec.lang") == "hi-IN"
        user.evaluate("rec.onerror({error:'network'})")
        expect(user.locator("#speech")).to_contain_text("unreachable")
        user.click("#mic")
        user.evaluate("rec.onresult({results:[[{transcript:'सराय काले खां परिवार ४'}]]})")
        expect(user.locator("#phrase")).to_have_value("सराय काले खां परिवार ४")
        user.select_option("#language", "en-IN")
        user.click("#mic")
        assert user.evaluate("rec.lang") == "en-IN"
        user.evaluate("rec.onerror({error:'not-allowed'})")
        expect(user.locator("#speech")).to_contain_text("permission")
        expect(user.locator("#phrase")).to_have_value("सराय काले खां परिवार ४")
        user.click("#mic")
        user.click("#mic")
        expect(user.locator("#hint")).to_be_enabled()
        user.click("#hint")
        expect(user.locator("#feedback")).to_contain_text("Review")
        user.route(
            "**/api/options",
            lambda route: route.fulfill(
                json={"intake_enabled": True, "provider": "groq"}
            ),
        )

        def simulate_intake(route):
            if route.request.post_data_json["hosted"]:
                if route.request.post_data_json["text"] != "SKK family":
                    route.fulfill(status=503)
                    return
                route.fulfill(json={"fields": {"area": "SKK", "group": "family"}})
            else:
                route.continue_()

        user.route("**/api/draft", simulate_intake)
        user.reload()
        user.click("#request > details summary")
        user.fill("#phrase", "SKK family")
        user.check("[name=consent]")
        expect(user.locator("#privacy")).to_contain_text("Groq")
        user.click("#hint")
        expect(user.locator("#feedback")).to_contain_text(
            "How many people need shelter?"
        )
        expect(user.locator("[name=people]")).to_have_value("")
        expect(user.locator("[name=consent]")).not_to_be_checked()
        expect(user.locator("#panel")).to_be_hidden()
        print("Hosted intake UI fixture + missing fields OK")
        user.fill("#phrase", "Anand Vihar, teen log, family")
        user.click("#hint")
        expect(user.locator("[name=people]")).to_have_value("3")
        expect(user.locator("[name=area]")).to_have_value("AV")
        user.fill("#phrase", "SKK chaar log family")
        user.click("#hint")
        expect(user.locator("[name=people]")).to_have_value("4")
        user.click("#request > details summary")

        def desk(s):
            d = page("desk")
            d.fill("[name=key]", "fixture-" + s)
            d.click("#login button")
            expect(d.locator("#panel")).to_contain_text("available")
            return d

        a, b = desk("A"), desk("B")
        user.check("[name=consent]")
        user.click("#request button[type=submit]")
        expect(user.locator("#panel")).to_contain_text("Park Desk")
        a.get_by_text("Decline", exact=True).click(timeout=6000)
        user.reload()
        b.get_by_text("Accept", exact=True).click(timeout=6000)
        expect(user.locator("#panel")).to_contain_text("Request accepted")
        expect(b.locator("#panel")).to_contain_text("0 available")
        print(user.locator("#panel").inner_text())
        user.screenshot(path="demo-screen.png")
        user.get_by_text("New request", exact=True).click()
        user.check("[name=consent]")
        user.click("#request button[type=submit]")
        expect(user.locator("#panel")).to_contain_text("expired", timeout=38000)
        expect(user.locator("#panel")).to_contain_text("Garden Desk")
        user.click("button[value=next]")
        expect(user.locator(".active b")).to_have_text("Canal Desk")
        expect(user.locator("#panel")).to_contain_text("Skipped")
        user.click("button[value=cancel]")
        expect(user.locator("#panel")).to_contain_text("Request cancelled")
        print("Automatic expiry OK")
        browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        env = dict(
            os.environ,
            OFFER_TTL_SECONDS="12",
            AGENT_PROVIDER="off",
            DB_PATH=t + "/t.db",
            PORT="8177",
            **{"DESK_KEY_" + s: "fixture-" + s for s in "ABC"},
        )
        proc = subprocess.Popen(
            [sys.executable, "run.py"], env=env, stdout=subprocess.DEVNULL
        )
        try:
            time.sleep(1.5)
            assert proc.poll() is None
            check()
        finally:
            proc.terminate()
            proc.wait()
