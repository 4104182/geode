import tempfile
import unittest
from pathlib import Path

from tests.test_gcloud_service_invalid_bucket import _load_gcloud_service


class TestGcloudUploadTraversalDest(unittest.TestCase):
    def test_rejects_absolute_and_traversal_cloud_dest_path(self):
        client_calls = []

        def _fake_client():
            client_calls.append(True)
            raise AssertionError("storage.Client() must not be called for unsafe cloud_dest_path")

        mod = _load_gcloud_service(_fake_client)
        service = mod.GcloudService()

        with tempfile.NamedTemporaryFile(suffix=".zip") as tmp:
            backup = Path(tmp.name)
            bad_paths = (
                "/hourly/backup.zip",
                "C:\\hourly\\backup.zip",
                "../escape.zip",
                "..\\escape.zip",
                "hourly/../escape.zip",
            )
            for bad in bad_paths:
                with self.subTest(cloud_dest_path=bad):
                    with self.assertRaises(ValueError):
                        service.upload_backup("my-bucket", backup, bad)

        self.assertEqual(client_calls, [])

    def test_allows_relative_cloud_dest_path(self):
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

        with tempfile.NamedTemporaryFile(suffix=".zip") as tmp:
            backup = Path(tmp.name)
            service.upload_backup("my-bucket", backup, "hourly/backup.zip")
            self.assertEqual(uploaded, [(backup, 0)])


if __name__ == "__main__":
    unittest.main()
