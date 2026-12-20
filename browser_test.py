"""Run separately with Playwright and a Chromium binary."""

import os, sys, subprocess, tempfile, time, shutil
from playwright.sync_api import sync_playwright, expect


def check():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=shutil.which("chromium"), args=["--no-sandbox"]
        )

        def page(path):
            p = browser.new_page(viewport={"width": 390, "height": 844})
            p.goto("http://127.0.0.1:8177/" + path)
            assert p.evaluate("document.body.scrollWidth <= innerWidth")
            return p

        user = page("")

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
        expect(user.locator("#panel")).to_contain_text("Space confirmed")
        expect(b.locator("#panel")).to_contain_text("0 available")
        print(user.locator("#panel").inner_text())
        user.screenshot(path="../demo-screen.png")
        browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        env = dict(
            os.environ,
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
