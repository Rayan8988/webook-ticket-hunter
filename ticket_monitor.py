import json
import os
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

EVENT_SLUG = "riyadh-88internationa-moc5498l-book-fair-2026"
API_BASE = f"https://api.webook.com/api/v2/event-detail/{EVENT_SLUG}/timeslot-capacity"
BOOKING_URL = f"https://webook.com/en/sa/riyadh/experience/events/{EVENT_SLUG}/book"
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
STATE_FILE = "monitor_state.json"
RIYADH = ZoneInfo("Asia/Riyadh")


def telegram(message):
    if not TOKEN or not CHAT_ID:
        raise RuntimeError("Missing Telegram secrets.")
    payload = json.dumps({
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": False,
    }).encode("utf-8")
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read().decode("utf-8"))
    if not result.get("ok"):
        raise RuntimeError("Telegram did not accept the message.")


def fetch_day(day):
    url = f"{API_BASE}?time_slot={day.isoformat()}&visible_in=rs&lang=en"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; WeBookAvailabilityMonitor/1.0)",
            "Accept": "application/json",
            "Origin": "https://webook.com",
            "Referer": BOOKING_URL,
        },
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status} for {day}")
        payload = json.loads(response.read().decode("utf-8"))
    if payload.get("status") != "success" or not isinstance(payload.get("data"), list):
        raise RuntimeError(f"Unexpected API response for {day}")
    return payload["data"]


def classify_slot(slot):
    if slot.get("is_soldout") is True:
        return "unavailable"
    if slot.get("is_soldout") is not False:
        return "unknown"

    ticket_ids = slot.get("selected_event_tickets") or []
    quantities = [
        slot.get(ticket_id)
        for ticket_id in ticket_ids
        if isinstance(slot.get(ticket_id), (int, float))
    ]
    return "available" if any(qty > 0 for qty in quantities) else "unknown"


def read_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as file:
            state = json.load(file)
            return state if isinstance(state, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def main():
    if not TOKEN or not CHAT_ID:
        raise RuntimeError("Add TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID as GitHub Actions secrets.")

    today = datetime.now(RIYADH).date()
    state = read_state()
    notified = set(state.get("notified_slots", []))
    currently_available = set()
    checked = unknown = 0
    errors = []

    for offset in range(3):
        day = today + timedelta(days=offset)
        try:
            slots = fetch_day(day)
            for slot in slots:
                checked += 1
                status = classify_slot(slot)
                slot_id = str(slot.get("_id") or "")
                slot_date = slot.get("date", day.isoformat())
                start = slot.get("time_from", "")
                end = slot.get("time_to", "")
                key = f"{slot_date}|{start}|{end}|{slot_id}"

                if status == "available":
                    currently_available.add(key)
                    if key not in notified:
                        telegram(
                            "🎟️ قد تكون تذاكر معرض الرياض الدولي للكتاب متاحة الآن!\n"
                            f"📅 {slot_date}\n"
                            f"🕒 {start} - {end}\n"
                            "افتح WeBook وتأكد من التوفر قبل الحجز:\n"
                            f"{BOOKING_URL}"
                        )
                        notified.add(key)
                elif status == "unknown":
                    unknown += 1
        except Exception as error:
            errors.append(f"{day}: {error}")

    notified.intersection_update(currently_available)
    state["notified_slots"] = sorted(notified)
    state["last_checked_riyadh"] = datetime.now(RIYADH).isoformat()
    with open(STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)

    print(
        f"Checked {checked} slots across 3 days; "
        f"available={len(currently_available)}, unknown={unknown}, errors={len(errors)}"
    )
    for error in errors:
        print("WARNING:", error)
    if errors and checked == 0:
        raise RuntimeError("No dates could be checked; see API errors above.")


if __name__ == "__main__":
    main()
