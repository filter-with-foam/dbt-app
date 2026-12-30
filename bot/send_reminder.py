"""One private Telegram reminder per invocation. No diary access or persistence."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
CURRICULUM = ROOT / "dbt-skills-tracker/src/data/dailyPractice.json"
PUBLIC_SOURCES = ROOT / "bot/public_sources.json"

def load_curriculum():
    return json.loads(CURRICULUM.read_text(encoding="utf-8"))

def practice_for_date(day, curriculum):
    offset = (day - dt.date.fromisoformat(curriculum["cycleStart"])).days
    return curriculum["items"][offset % len(curriculum["items"])]

def https_link(value):
    if not value:
        return None
    parsed = urllib.parse.urlsplit(value.strip())
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Optional link must be a valid HTTPS URL.")
    return parsed.geturl()

def diary_url(value, day):
    valid = https_link(value)
    if not valid:
        return None
    parsed = urllib.parse.urlsplit(valid)
    query = [(k, v) for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True) if k != "date"]
    query.append(("date", day.isoformat()))
    return urllib.parse.urlunsplit(parsed._replace(query=urllib.parse.urlencode(query)))

def public_source_for_date(day, practice_id):
    catalog = json.loads(PUBLIC_SOURCES.read_text(encoding="utf-8"))
    options = catalog.get(str(practice_id), [])
    if not options:
        return None
    curriculum = load_curriculum()
    cycle = (day - dt.date.fromisoformat(curriculum["cycleStart"])).days // len(curriculum["items"])
    return options[cycle % len(options)]

def compose(day, item, lang="ru", app_url=None, materials_url=None):
    if lang not in ("ru", "en"):
        raise ValueError("Language must be ru or en.")
    if lang == "ru":
        lines = ["☁️ Туманчик — практика дня", "", item["title"][lang], item["practice"][lang],
                 "", "Если мало сил: " + item["lowEnergy"][lang],
                 "", "Раздатка: " + item["source"],
                 "Можно отметить навык в дневнике. Пропущенный день не нужно отрабатывать."]
    else:
        lines = ["☁️ Daily practice", "", item["title"][lang], item["practice"][lang],
                 "", "Low-energy option: " + item["lowEnergy"][lang],
                 "", "Course handout: " + item["source"],
                 "You can record the skill in your diary. No need to catch up on missed days."]
    if materials_url:
        lines += ["", ("Материалы: " if lang == "ru" else "Materials: ") + https_link(materials_url)]
    extra = public_source_for_date(day, item["id"])
    if extra:
        header = "Дополнительно, если хочется (не обязательно):" if lang == "ru" else "Optional further reading:"
        lines += ["", header, f'{extra["title"][lang]} — {extra["provider"]} ({extra["language"].upper()})', https_link(extra["url"])]
    result = {"text": "\n".join(lines), "link_preview_options": {"is_disabled": True}}
    link = diary_url(app_url, day)
    if link:
        result["reply_markup"] = {"inline_keyboard": [[{"text": "Открыть дневник" if lang == "ru" else "Open diary", "url": link}]]}
    return result

def telegram_call(token, method, payload):
    if not re.fullmatch(r"\d+:[A-Za-z0-9_-]+", token or ""):
        raise ValueError("Missing or invalid TELEGRAM_BOT_TOKEN.")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        # Never log endpoint URLs, token, or API response body.
        raise RuntimeError(f"Telegram HTTP error {error.code}; verify token, private chat ID and /start.") from None
    except (urllib.error.URLError, TimeoutError, ValueError):
        raise RuntimeError("Telegram request failed; check connectivity and try manually.") from None
    if not isinstance(result, dict) or result.get("ok") is not True:
        raise RuntimeError("Telegram rejected the request.") 
    return result["result"]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Render without sending or needing a bot token.")
    parser.add_argument("--date", type=dt.date.fromisoformat, help="Override date for testing (YYYY-MM-DD).")
    args = parser.parse_args()
    day = args.date or dt.datetime.now(ZoneInfo("Europe/Moscow")).date()
    item = practice_for_date(day, load_curriculum())
    payload = compose(day, item, os.getenv("DBT_LANGUAGE") or "ru", os.getenv("DBT_APP_URL"), os.getenv("DBT_MATERIALS_URL"))
    if args.dry_run:
        # Avoid writing optional private URLs into CI logs.
        safe = compose(day, item, os.getenv("DBT_LANGUAGE") or "ru")
        print(safe["text"])
        return
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not re.fullmatch(r"[1-9][0-9]*", chat_id):
        raise ValueError("TELEGRAM_CHAT_ID must be the positive numeric ID of your private chat.")
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    # Sending only to the configured private user. No dynamic recipients.
    telegram_call(token, "sendMessage", {"chat_id": int(chat_id), **payload})
    print("Telegram reminder sent.")
    archive_id = os.getenv("DBT_HANDOUTS_FILE_ID", "").strip()
    if archive_id:
        from handouts import send_handouts
        send_handouts(token, int(chat_id), archive_id, item["id"])

if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
