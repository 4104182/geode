import os
import tempfile
import unittest
from pathlib import Path

from src.cloud_services.local_service import LocalService


class LocalServicePathSafetyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.storage = self.root / "storage"
        self.app_dir = self.storage / "app"
        self.app_dir.mkdir(parents=True)
        self._old_cwd = Path.cwd()
        os.chdir(self.app_dir)
        self.service = LocalService()

    def tearDown(self):
        os.chdir(self._old_cwd)
        self._tmp.cleanup()

    def test_upload_and_download_within_storage_root(self):
        src = self.app_dir / "source.zip"
        src.write_bytes(b"backup-data")

        self.service.upload_backup("local", src, "server/backups/world/b1.zip")
        stored = self.storage / "server/backups/world/b1.zip"
        self.assertTrue(stored.is_file())
        self.assertEqual(stored.read_bytes(), b"backup-data")

        dest = Path("restored/nested/download.zip")
        self.service.download_backup("local", dest, "server/backups/world/b1.zip")
        self.assertTrue((self.app_dir / dest).is_file())
        self.assertEqual((self.app_dir / dest).read_bytes(), b"backup-data")
        # Must not erroneously create ../restored/nested
        self.assertFalse((self.storage / "restored").exists())

    def test_upload_rejects_traversal_and_absolute_paths(self):
        src = self.app_dir / "source.zip"
        src.write_bytes(b"backup-data")

        with self.assertRaises(ValueError):
            self.service.upload_backup("local", src, "../escape.zip")
        with self.assertRaises(ValueError):
            self.service.upload_backup("local", src, "/tmp/escape.zip")

    def test_download_rejects_traversal_and_absolute_paths(self):
        outside = self.root / "secret.txt"
        outside.write_bytes(b"secret")

        with self.assertRaises(ValueError):
            self.service.download_backup("local", Path("out.zip"), "../secret.txt")
        with self.assertRaises(ValueError):
            self.service.download_backup("local", Path("out.zip"), str(outside))

    def test_rejects_symlink_escape(self):
        outside = self.root / "outside.zip"
        outside.write_bytes(b"outside")
        link = self.storage / "escape_link.zip"
        link.symlink_to(outside)

        with self.assertRaises(ValueError):
            self.service.download_backup("local", Path("out.zip"), "escape_link.zip")
        with self.assertRaises(ValueError):
            self.service.upload_backup("local", outside, "escape_link.zip")
