"""Private archive delivery, using only the configured Telegram private chat."""
import datetime as dt
import io
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile

from send_reminder import load_curriculum, telegram_call

ARCHIVE_NAME = "dbt-handouts.zip"
MAX_ARCHIVE = 19_500_000
MAX_MEMBER = 12_000_000
MAX_TOTAL = 40_000_000
EXTENSIONS = {".pdf", ".docx", ".doc", ".pptx", ".jpg", ".jpeg", ".png"}
FILE_ID = re.compile(r"[A-Za-z0-9_-]{10,512}")


def private_chat_id():
    value = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not re.fullmatch(r"[1-9][0-9]*", value):
        raise ValueError("Configure TELEGRAM_CHAT_ID first.")
    return int(value)


def download_archive(token, file_id):
    if not FILE_ID.fullmatch(file_id):
        raise ValueError("Invalid DBT_HANDOUTS_FILE_ID.")
    meta = telegram_call(token, "getFile", {"file_id": file_id})
    path = meta.get("file_path", "")
    if not path or path.startswith("/") or any(p in {"", ".", ".."} for p in path.split("/")):
        raise RuntimeError("Telegram did not return a usable archive path.")
    if meta.get("file_size", 0) > MAX_ARCHIVE:
        raise ValueError("Archive is too large for Telegram downloads.")
    url = f"https://api.telegram.org/file/bot{token}/" + urllib.parse.quote(path, safe="/")
    try:
        with urllib.request.urlopen(url, timeout=40) as response:
            data = response.read(MAX_ARCHIVE + 1)
    except (urllib.error.URLError, TimeoutError, ValueError):
        raise RuntimeError("Could not retrieve the private archive from Telegram.") from None
    if len(data) > MAX_ARCHIVE:
        raise ValueError("Archive is too large.")
    return data


def archive_members(data, selected_id=None):
    """Validate all ZIP paths and sizes; never extract to the filesystem."""
    expected = {f"{int(item['id']):02d}" for item in load_curriculum()["items"]}
    result = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > 100 or sum(m.file_size for m in members) > MAX_TOTAL:
                raise ValueError("Archive exceeds safe limits.")
            seen = set()
            names = set()
            for member in members:
                if member.is_dir():
                    continue
                parts = member.filename.split("/")
                if (len(parts) != 2 or parts[0] not in expected
                        or not parts[1] or '\\' in parts[1]
                        or any(c in parts[1] for c in ('\r', '\n', '"', '\x00'))
                        or os.path.splitext(parts[1])[1].lower() not in EXTENSIONS
                        or member.file_size > MAX_MEMBER or member.flag_bits & 1
                        or member.filename in names):
                    raise ValueError("Archive contains unexpected files.")
                names.add(member.filename)
                seen.add(parts[0])
                if selected_id is not None and parts[0] == f"{int(selected_id):02d}":
                    result.append((parts[1], archive.read(member)))
            if seen != expected:
                raise ValueError("Archive must contain handouts for all practice days.")
            if selected_id is None and archive.testzip() is not None:
                raise ValueError("Archive is corrupted.")
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError):
        raise ValueError("Cannot read the handout archive.") from None
    return result


def uploaded_archive(updates, chat_id):
    candidates = []
    for update in updates:
        msg = update.get("message", {})
        chat = msg.get("chat", {})
        doc = msg.get("document", {})
        file_id = doc.get("file_id", "")
        if (chat.get("type") == "private" and chat.get("id") == chat_id
                and doc.get("file_name") == ARCHIVE_NAME
                and FILE_ID.fullmatch(file_id)
                and 0 < doc.get("file_size", 0) <= MAX_ARCHIVE):
            candidates.append((update.get("update_id", 0), file_id))
    if not candidates:
        raise ValueError("No matching archive from your private chat. Send dbt-handouts.zip as a file, then run again.")
    return max(candidates)[1]


def connect():
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = private_chat_id()
    updates = telegram_call(token, "getUpdates", {"allowed_updates": ["message"], "limit": 100, "timeout": 0})
    file_id = uploaded_archive(updates, chat_id)
    archive_members(download_archive(token, file_id))
    telegram_call(token, "sendMessage", {"chat_id": chat_id, "parse_mode": "HTML",
        "text": "☁️ Архив проверен! Скопируй код ниже в секрет GitHub DBT_HANDOUTS_FILE_ID:\n\n<code>" + file_id + "</code>\n\nЗатем запусти Daily practice reminder."})
    print("Private handout archive verified; connection code sent.")


def send_document(token, chat_id, filename, data):
    boundary = uuid.uuid4().hex
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat_id}\r\n'
            f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="{filename}"\r\n'
            'Content-Type: application/octet-stream\r\n\r\n').encode("utf-8") + data + f"\r\n--{boundary}--\r\n".encode()
    request = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendDocument",
        data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, method="POST")
    try:
        import json
        with urllib.request.urlopen(request, timeout=60) as response:
            result = json.load(response)
    except (urllib.error.URLError, TimeoutError, ValueError):
        raise RuntimeError("Telegram document upload failed.") from None
    if not isinstance(result, dict) or result.get("ok") is not True:
        raise RuntimeError("Telegram rejected the handout.")


def send_handouts(token, chat_id, file_id, practice_id):
    data = download_archive(token, file_id)
    members = archive_members(data, practice_id)
    if not members:
        raise ValueError("No handout for the current practice.")
    for filename, content in members:
        time.sleep(1.1)
        send_document(token, chat_id, filename, content)
    print("Daily handouts sent.")


if __name__ == "__main__":
    try:
        connect()
    except (ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
