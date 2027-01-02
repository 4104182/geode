import tempfile
import unittest
from pathlib import Path

from tests.test_gcloud_service_invalid_bucket import _load_gcloud_service


class TestGcloudDownloadSymlinkDest(unittest.TestCase):
    def test_rejects_symlink_local_dest_path_before_creating_client(self):
        client_calls = []

        def _fake_client():
            client_calls.append(True)
            raise AssertionError("storage.Client() must not be called for symlink local_dest_path")

        mod = _load_gcloud_service(_fake_client)
        service = mod.GcloudService()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "victim.txt"
            target.write_text("original", encoding="utf-8")
            link = root / "out.zip"
            link.symlink_to(target)

            with self.assertRaises(ValueError):
                service.download_backup("my-bucket", link, "hourly/backup.zip")

            self.assertEqual(target.read_text(encoding="utf-8"), "original")

        self.assertEqual(client_calls, [])

    def test_allows_regular_dest_path(self):
        downloaded = []

        class _FakeBlob:
            def download_to_filename(self, filename):
                downloaded.append(Path(filename))

        class _FakeBucket:
            def blob(self, name):
                return _FakeBlob()

        class _FakeClient:
            def get_bucket(self, name):
                return _FakeBucket()

        mod = _load_gcloud_service(_FakeClient)
        service = mod.GcloudService()

        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "out.zip"
            service.download_backup("my-bucket", dest, "hourly/backup.zip")
            self.assertEqual(downloaded, [dest])


if __name__ == "__main__":
    unittest.main()
