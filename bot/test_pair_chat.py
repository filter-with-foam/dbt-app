import unittest
from pair_chat import find_chat


class PairChatTest(unittest.TestCase):
    def update(self, chat_id=123, chat_type="private", text="/pair example-secret-code", date=9999):
        return {"message": {"chat": {"id": chat_id, "type": chat_type}, "text": text, "date": date}}

    def test_exact_private_match(self):
        self.assertEqual(find_chat([self.update(), self.update()], "example-secret-code", 10000), 123)

    def test_wrong_code_group_and_stale(self):
        updates = [self.update(text="/pair wrong"), self.update(chat_type="group"), self.update(date=1)]
        with self.assertRaises(ValueError):
            find_chat(updates, "example-secret-code", 10000)

    def test_ambiguous_match_rejected(self):
        with self.assertRaises(ValueError):
            find_chat([self.update(), self.update(chat_id=456)], "example-secret-code", 10000)
