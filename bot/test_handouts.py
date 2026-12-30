import io
import unittest
import zipfile
from unittest.mock import patch

from handouts import archive_members, uploaded_archive, send_handouts, ARCHIVE_NAME


class HandoutTests(unittest.TestCase):
    def make_archive(self, extra=None):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            for i in range(1, 27):
                archive.writestr(f"{i:02d}/handout.pdf", b"sample")
            if extra:
                archive.writestr(extra, b"bad")
        return data.getvalue()

    def test_select_day(self):
        self.assertEqual(archive_members(self.make_archive(), 3), [("handout.pdf", b"sample")])
        self.assertEqual(archive_members(self.make_archive()), [])

    def test_reject_unexpected_path(self):
        with self.assertRaises(ValueError):
            archive_members(self.make_archive("03/../../secret.pdf"))

    def test_only_configured_private_chat(self):
        document = {"file_name": ARCHIVE_NAME, "file_id": "valid_file_id_123", "file_size": 30}
        update = {"update_id": 1, "message": {"chat": {"type": "private", "id": 123}, "document": document}}
        self.assertEqual(uploaded_archive([update], 123), "valid_file_id_123")
        with self.assertRaises(ValueError):
            uploaded_archive([update], 456)

    @patch("handouts.time.sleep")
    @patch("handouts.send_document")
    @patch("handouts.download_archive")
    def test_send_only_selected(self, download, send, sleep):
        download.return_value = self.make_archive()
        send_handouts("mock-token", 123, "mock-file-id", 4)
        send.assert_called_once_with("mock-token", 123, "handout.pdf", b"sample")
