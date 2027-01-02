import tempfile
import unittest
from pathlib import Path

from tests.test_gcloud_service_invalid_bucket import _load_gcloud_service


class TestGcloudUploadSymlinkSource(unittest.TestCase):
    def test_rejects_symlink_backup_path_before_creating_client(self):
        client_calls = []

        def _fake_client():
            client_calls.append(True)
            raise AssertionError("storage.Client() must not be called for symlink backup_path")

        mod = _load_gcloud_service(_fake_client)
        service = mod.GcloudService()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            secret = root / "secret.txt"
            secret.write_text("secret", encoding="utf-8")
            link = root / "backup.zip"
            link.symlink_to(secret)

            with self.assertRaises(ValueError):
                service.upload_backup("my-bucket", link, "hourly/backup.zip")

        self.assertEqual(client_calls, [])

    def test_allows_regular_file_backup_path(self):
        uploaded = []

        class _FakeBlob:
            def upload_from_filename(self, filename, if_generation_match=None):
                uploaded.append((Path(filename), if_generation_match))

        class _FakeBucket:
            def blob(self, name):
                return _FakeBlob()

        class _FakeClient:
            def get_bucket(self, name):
                return _FakeBucket()

        mod = _load_gcloud_service(_FakeClient)
        service = mod.GcloudService()

        with tempfile.TemporaryDirectory() as tmp:
            backup = Path(tmp) / "backup.zip"
            backup.write_bytes(b"zip")
            service.upload_backup("my-bucket", backup, "hourly/backup.zip")
            self.assertEqual(uploaded, [(backup, 0)])


if __name__ == "__main__":
    unittest.main()
