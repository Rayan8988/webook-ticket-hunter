import json
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

URL = "https://webook.com/en/sa/riyadh/experience/events/riyadh-88internationa-moc5498l-book-fair-2026/book"

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1100}, locale="en-US")
        page.set_default_timeout(12000)
        print("Opening:", URL)
        try:
            page.goto(URL, wait_until="domcontentloaded", timeout=60000)
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except PlaywrightTimeoutError:
                pass
            page.wait_for_timeout(5000)
            print("FINAL_URL:", page.url)
            print("TITLE:", page.title())
            body = page.locator("body").inner_text(timeout=10000)
            print("=== VISIBLE PAGE TEXT ===")
            print(body[:12000])

            controls = page.locator("button, [role=button], a, [role=option]")
            items = []
            for i in range(min(controls.count(), 250)):
                item = controls.nth(i)
                try:
                    if item.is_visible():
                        label = " ".join(item.inner_text(timeout=1000).split())
                        aria = item.get_attribute("aria-label") or ""
                        disabled = item.get_attribute("disabled") is not None or item.get_attribute("aria-disabled") == "true"
                        if label or aria:
                            items.append({"tag": item.evaluate("(e) => e.tagName"),
                                          "text": label[:180], "aria": aria[:180],
                                          "disabled": disabled})
                except Exception:
                    continue
            print("=== VISIBLE INTERACTIVE CONTROLS ===")
            print(json.dumps(items, ensure_ascii=False, indent=2))
            page.screenshot(path="webook_diagnostic.png", full_page=True)
            Path("webook_diagnostic.txt").write_text(
                "URL: " + page.url + "\nTITLE: " + page.title() +
                "\n\nTEXT:\n" + body +
                "\n\nCONTROLS:\n" + json.dumps(items, ensure_ascii=False, indent=2),
                encoding="utf-8")
        finally:
            browser.close()

if __name__ == "__main__":
    main()
