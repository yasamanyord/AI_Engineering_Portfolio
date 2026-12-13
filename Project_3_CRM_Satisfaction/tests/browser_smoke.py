"""Start the actual service and exercise both dashboard layouts."""

import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


def main():
    root = Path(__file__).resolve().parents[1]
    url = "http://127.0.0.1:8767"
    env = os.environ.copy()
    env.pop("SUPPORTLENS_CSV", None)
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "supportlens.api:app", "--port", "8767"],
        cwd=root,
        env=env,
        stdout=subprocess.DEVNULL,
    )
    try:
        for _ in range(50):
            try:
                with urlopen(url + "/health", timeout=1):
                    break
            except OSError:
                time.sleep(0.2)
        else:
            raise RuntimeError("Demo server did not start")
        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=os.getenv("CHROMIUM_PATH") or None
            )
            errors = []
            for width in (1440, 390):
                page = browser.new_page(viewport={"width": width, "height": 960})
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(url)
                expect(page.locator("#csat")).to_have_text("71.0%")
                expect(page.locator("#queue-count")).to_have_text("25 tickets")
                expect(page.locator("#trend circle")).to_have_count(4)
                if width == 1440 and os.getenv("SCREENSHOT_PATH"):
                    page.screenshot(path=os.environ["SCREENSHOT_PATH"], full_page=True)
                page.get_by_role("button", name="Payment status").click()
                expect(page.locator("#queue-count")).to_have_text("19 tickets")
                expect(page.locator("#csat")).to_have_text("23.3%")
                page.locator("#next").click()
                expect(page.locator("#page-info")).to_have_text("Showing 6–10 of 19")
                page.locator("#channel").select_option("Email")
                expect(page.locator("#prev")).to_be_disabled()
                page.locator("#days").select_option("14")
                expect(page.locator("#trend circle")).to_have_count(2)
                page.locator("#reset").click()
                expect(page.locator("#queue-count")).to_have_text("25 tickets")
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                )
                assert not errors, errors
                page.close()
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    main()
