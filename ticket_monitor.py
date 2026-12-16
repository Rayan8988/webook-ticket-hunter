import os
import re
import json
import urllib.request
from datetime import datetime, timezone

EVENT_URL = "https://webook.com/en/sa/riyadh/experience/events/riyadh-88internationa-moc5498l-book-fair-2026/book"
FALLBACK_URL = "https://webook.com/en/sa/riyadh/experience/events/riyadh-88internationa-moc5498l-book-fair-2026"
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
STATE_FILE = "monitor_state.json"


def telegram(message):
    if not TOKEN or not CHAT_ID:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID GitHub Actions secrets.")
    data = json.dumps({"chat_id": CHAT_ID, "text": message, "disable_web_page_preview": False}).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as response:
        payload = json.loads(response.read().decode())
    if not payload.get("ok"):
        raise RuntimeError("Telegram API did not accept the message.")


def fetch(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; TicketAvailabilityMonitor/1.0)",
            "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f"WeBook returned HTTP {response.status}")
        return response.read().decode("utf-8", errors="replace"), response.geturl()


def classify(html):
    text = html.lower()
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)

    available_patterns = [
        r"tickets?\s+available",
        r"available\s+timeslots?",
        r"available\s+time\s+slots?",
        r"select\s+(?:a\s+)?time\s+slot",
        r"choose\s+(?:a\s+)?time\s+slot",
    ]
    unavailable_patterns = [
        r"sold\s+out",
        r"no\s+(?:tickets?|timeslots?|time\s+slots?)\s+available",
        r"fully\s+booked",
        r"booking\s+closed",
    ]

    unavailable = any(re.search(pattern, text) for pattern in unavailable_patterns)
    available = any(re.search(pattern, text) for pattern in available_patterns)
    if available and not unavailable:
        return "available"
    if unavailable:
        return "unavailable"
    return "unknown"


def read_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def write_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)


def main():
    if not TOKEN or not CHAT_ID:
        raise RuntimeError("Add TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in GitHub Actions secrets first.")

    # A manual run sends a test message so Telegram connectivity can be verified.
    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        telegram("✅ تم ربط بوت WeBook مع Telegram بنجاح. سأرسل لك تنبيهًا عند رصد توفر واضح للتذاكر.")

    try:
        html, final_url = fetch(EVENT_URL)
    except Exception as first_error:
        try:
            html, final_url = fetch(FALLBACK_URL)
        except Exception as second_error:
            raise RuntimeError(f"WeBook could not be checked: {first_error}; fallback: {second_error}")

    status = classify(html)
    state = read_state()

    if status == "available" and state.get("last_notified_status") != "available":
        telegram(
            "🎟️ قد تكون تذاكر معرض الرياض الدولي للكتاب متاحة الآن!\n"
            "افتح صفحة الحجز وتأكد من توفر الموعد قبل إكمال الحجز:\n"
            f"{EVENT_URL}"
        )
        state["last_notified_status"] = "available"
    elif status == "unavailable":
        state["last_notified_status"] = "unavailable"

    state["last_observed_status"] = status
    state["last_checked_utc"] = datetime.now(timezone.utc).isoformat()
    state["last_page_url"] = final_url
    write_state(state)
    print(f"WeBook check complete. Classification={status}; URL={final_url}")


if __name__ == "__main__":
    main()
