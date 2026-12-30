"""Local helper: obtain your private chat ID without printing or storing a bot token."""
from getpass import getpass
import sys
from send_reminder import telegram_call

def main():
    print("Open your own Telegram bot and send /start first. Then enter its token here (input is hidden).")
    token = getpass("Bot token: ").strip()
    updates = telegram_call(token, "getUpdates", {"allowed_updates": ["message"], "limit": 100, "timeout": 0})
    ids = sorted({m["chat"]["id"] for u in updates
                  if (m := u.get("message")) and m.get("chat", {}).get("type") == "private"
                  and m.get("text", "").startswith("/start")})
    if not ids:
        print("No private /start found. Send /start and retry soon. A webhook or another polling bot may interfere.")
        return 1
    print("Private chat IDs found (use ONLY the ID from your own chat):", *ids)
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
