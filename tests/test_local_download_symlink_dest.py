import os
import tempfile
import unittest
from pathlib import Path

from tests.test_local_service_list_backups_escape import _load_local_service


class TestLocalDownloadSymlinkDest(unittest.TestCase):
    def setUp(self):
        self.LocalService = _load_local_service()
        self.service = self.LocalService()
        self.orig_cwd = os.getcwd()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.app_dir = self.root / "geode"
        self.backup_root = self.root / "server" / "backups" / "hourly"
        self.app_dir.mkdir(parents=True)
        self.backup_root.mkdir(parents=True)
        (self.backup_root / "backup.zip").write_bytes(b"backup-data")
        os.chdir(self.app_dir)

    def tearDown(self):
        os.chdir(self.orig_cwd)
        self.tmp.cleanup()

    def test_rejects_symlink_local_dest_path(self):
        victim = self.root / "victim.txt"
        victim.write_text("original", encoding="utf-8")
        link = self.root / "out.zip"
        link.symlink_to(victim)

        with self.assertRaises(ValueError):
            self.service.download_backup("bucket", link, "hourly/backup.zip")

        self.assertEqual(victim.read_text(encoding="utf-8"), "original")

    def test_allows_regular_local_dest_path(self):
        dest = self.root / "downloads" / "out.zip"

        self.service.download_backup("bucket", dest, "hourly/backup.zip")

        self.assertTrue(dest.is_file())
        self.assertEqual(dest.read_bytes(), b"backup-data")


if __name__ == "__main__":
    unittest.main()
