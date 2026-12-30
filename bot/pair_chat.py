"""One-time private chat pairing. Never log the token, messages or chat ID."""
import hmac
import os
import re
import sys
import time
from send_reminder import telegram_call


def find_chat(updates, code, now):
    ids = set()
    for update in updates:
        msg = update.get("message", {})
        chat = msg.get("chat", {})
        message = msg.get("text", "").strip()
        chat_id = chat.get("id")
        if (chat.get("type") == "private"
                and isinstance(chat_id, int) and chat_id > 0
                and 0 <= now - msg.get("date", 0) <= 3600
                and hmac.compare_digest(message.encode(), ("/pair " + code).encode())):
            ids.add(chat_id)
    if len(ids) != 1:
        raise ValueError("No unique private pairing message in the last hour. Send /pair CODE again, then rerun. If multiple users matched, change the secret first.")
    return ids.pop()


def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    code = os.getenv("TELEGRAM_SETUP_CODE", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{12,64}", code):
        raise ValueError("Set TELEGRAM_SETUP_CODE to a private random code (12-64 letters, digits, underscores or hyphens).")
    telegram_call(token, "getMe", {})
    print("Bot token verified.")
    updates = telegram_call(token, "getUpdates", {"allowed_updates": ["message"], "limit": 100, "timeout": 0})
    chat_id = find_chat(updates, code, int(time.time()))
    telegram_call(token, "sendMessage", {"chat_id": chat_id, "text": f"☁️ Туманчик на связи!\n\nТвой ID личного чата: {chat_id}\n\nСкопируй только число в секрет GitHub TELEGRAM_CHAT_ID. Затем удали TELEGRAM_SETUP_CODE и запусти Daily practice reminder."})
    print("Pairing reply sent to the verified private chat.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
