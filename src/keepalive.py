import os
import re
import sys
import time

from playwright.sync_api import sync_playwright

APP_URL = "https://euro-intern-radar.streamlit.app/"

# total time allowed for the app to show up, waking included
TIMEOUT_S = 300
# stay on the page after it loads so the visit counts as traffic
STAY_S = 15

# Streamlit Community Cloud shows this button when the app is asleep
WAKE_TEXT = re.compile(r"get this app back up", re.IGNORECASE)
# the caption under the table; if it renders, the app reached the database
LOADED_TEXT = re.compile(r"\d+ active listings")


def write_summary(line):
    path = os.getenv("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else APP_URL
    start = time.monotonic()
    woken = False

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=90_000)

        # the app itself runs in an iframe under /~/+/
        app = page.frame_locator('iframe[src*="/~/+/"]')
        wake_button = page.get_by_text(WAKE_TEXT)
        loaded = app.get_by_text(LOADED_TEXT)

        caption = None
        while time.monotonic() - start < TIMEOUT_S:
            if not woken and wake_button.count() > 0 and wake_button.first.is_visible():
                wake_button.first.click()
                woken = True
                print("app was asleep, clicked the wake button")
            if loaded.count() > 0:
                caption = loaded.first.inner_text()
                break
            page.wait_for_timeout(2000)

        seconds = round(time.monotonic() - start)

        if caption is None:
            print(f"status=failed woken={woken} seconds={seconds}")
            print("page text:", page.inner_text("body")[:500])
            write_summary(f"failed after {seconds}s (woken: {woken})")
            browser.close()
            sys.exit(1)

        page.wait_for_timeout(STAY_S * 1000)
        browser.close()

    status = "woken" if woken else "awake"
    print(f'status={status} seconds={seconds} caption="{caption}"')
    write_summary(f"{status} in {seconds}s: {caption}")


if __name__ == "__main__":
    main()
