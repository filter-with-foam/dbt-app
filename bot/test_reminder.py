import datetime as dt
import json
import unittest
from unittest.mock import patch, MagicMock
from send_reminder import compose, diary_url, load_curriculum, practice_for_date, telegram_call, public_source_for_date, PUBLIC_SOURCES

class TestReminder(unittest.TestCase):
    def setUp(self):
        self.data = load_curriculum()
        self.start = dt.date.fromisoformat(self.data["cycleStart"])

    def test_cycle(self):
        self.assertEqual(practice_for_date(self.start, self.data)["id"], 1)
        self.assertEqual(practice_for_date(self.start - dt.timedelta(days=1), self.data), self.data["items"][-1])
        self.assertEqual(practice_for_date(self.start + dt.timedelta(days=len(self.data["items"])), self.data)["id"], 1)

    def test_each_message(self):
        for item in self.data["items"]:
            for lang in ("ru", "en"):
                result = compose(self.start, item, lang)
                self.assertIn(item["title"][lang], result["text"])
                self.assertIn(item["lowEnergy"][lang], result["text"])
                self.assertLess(len(result["text"]), 4096)
                self.assertNotIn("reply_markup", result)

    def test_public_sources_complete_and_rotating(self):
        catalog = json.loads(PUBLIC_SOURCES.read_text(encoding="utf-8"))
        self.assertEqual(set(catalog), {str(item["id"]) for item in self.data["items"]})
        for i, item in enumerate(self.data["items"]):
            current = self.start + dt.timedelta(days=i)
            next_cycle = current + dt.timedelta(days=len(self.data["items"]))
            first = public_source_for_date(current, item["id"])
            second = public_source_for_date(next_cycle, item["id"])
            self.assertNotEqual(first["url"], second["url"])
            self.assertTrue(first["url"].startswith("https://"))
            for lang in ("ru", "en"):
                result = compose(current, item, lang)
                self.assertIn(first["title"][lang], result["text"])
                self.assertIn(first["url"], result["text"])
                self.assertNotIn(second["url"], result["text"])
                self.assertLess(len(result["text"]), 4096)

    def test_link(self):
        self.assertEqual(diary_url("https://example.org/?foo=1&date=old", self.start), "https://example.org/?foo=1&date=2026-12-31")
        self.assertIn("reply_markup", compose(self.start, self.data["items"][0], app_url="https://example.org"))
        with self.assertRaises(ValueError):
            diary_url("http://example.org", self.start)

    @patch("send_reminder.urllib.request.urlopen")
    def test_http_payload(self, mocked):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({"ok": True, "result": {"message_id": 1}}).encode()
        mocked.return_value = response
        result = telegram_call("123:dummy_token", "sendMessage", {"chat_id": 456, "text": "тест"})
        self.assertEqual(result["message_id"], 1)
        request = mocked.call_args.args[0]
        self.assertEqual(json.loads(request.data)["chat_id"], 456)

if __name__ == "__main__":
    unittest.main()
