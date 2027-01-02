import os
import tempfile
import unittest
from pathlib import Path

from tests.test_local_service_list_backups_escape import _load_local_service


class TestLocalUploadSymlinkSource(unittest.TestCase):
    def setUp(self):
        self.LocalService = _load_local_service()
        self.service = self.LocalService()
        self.orig_cwd = os.getcwd()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.app_dir = self.root / "geode"
        self.backup_root = self.root / "server" / "backups"
        self.app_dir.mkdir(parents=True)
        self.backup_root.mkdir(parents=True)
        os.chdir(self.app_dir)

    def tearDown(self):
        os.chdir(self.orig_cwd)
        self.tmp.cleanup()

    def test_rejects_symlink_backup_path(self):
        secret = self.root / "secret.txt"
        secret.write_text("secret", encoding="utf-8")
        link = self.root / "backup.zip"
        link.symlink_to(secret)

        with self.assertRaises(ValueError):
            self.service.upload_backup("bucket", link, "hourly/backup.zip")

        self.assertFalse((self.backup_root / "hourly" / "backup.zip").exists())

    def test_allows_regular_file_backup_path(self):
        backup = self.root / "backup.zip"
        backup.write_bytes(b"zip-data")

        self.service.upload_backup("bucket", backup, "hourly/backup.zip")

        dest = self.backup_root / "hourly" / "backup.zip"
        self.assertTrue(dest.is_file())
        self.assertEqual(dest.read_bytes(), b"zip-data")


if __name__ == "__main__":
    unittest.main()
