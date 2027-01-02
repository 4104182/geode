import os
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_local_service():
    """Import LocalService without requiring optional pydantic dependency."""
    models_mod = types.ModuleType("src.models.backups")
    models_mod.Backup = object
    models_mod.BackupsList = object

    saved = sys.modules.get("src.models.backups")
    try:
        sys.modules["src.models.backups"] = models_mod
        sys.modules.pop("src.cloud_services.local_service", None)
        from src.cloud_services.local_service import LocalService
        return LocalService
    finally:
        if saved is None:
            sys.modules.pop("src.models.backups", None)
        else:
            sys.modules["src.models.backups"] = saved


class LocalServicePathSafetyTest(unittest.TestCase):
    def setUp(self):
        self.LocalService = _load_local_service()
        self.service = self.LocalService()
        self.orig_cwd = os.getcwd()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.app_dir = self.root / "geode"
        self.backup_dir = self.root / "server" / "backups" / "hourly"
        self.app_dir.mkdir(parents=True)
        self.backup_dir.mkdir(parents=True)
        self.secret = self.root / "secret.txt"
        self.secret.write_text("TOP_SECRET", encoding="utf-8")
        os.chdir(self.app_dir)

    def tearDown(self):
        os.chdir(self.orig_cwd)
        self.tmp.cleanup()

    def test_download_backup_rejects_traversal_and_absolute_paths(self):
        dest = self.root / "out" / "download.zip"
        for bad_path in (
            "../../secret.txt",
            "../server/backups/../../secret.txt",
            "../server/server.properties",
            str(self.secret.resolve()),
            "../server/backups",
        ):
            with self.subTest(bad_path=bad_path):
                with self.assertRaises(ValueError):
                    self.service.download_backup("bucket", dest, bad_path)
                self.assertFalse(dest.exists())

    def test_download_backup_rejects_symlink_escape(self):
        link = self.backup_dir / "escape.zip"
        link.symlink_to(self.secret)
        dest = self.root / "out" / "download.zip"
        with self.assertRaises(ValueError):
            self.service.download_backup("bucket", dest, "../server/backups/hourly/escape.zip")
        self.assertFalse(dest.exists())

    def test_upload_backup_rejects_traversal_and_absolute_paths(self):
        src = self.root / "backup.zip"
        src.write_bytes(b"zipdata")
        for bad_dest in (
            "../../evil.zip",
            "../server/backups/../../evil.zip",
            str(self.root / "evil_abs.zip"),
        ):
            with self.subTest(bad_dest=bad_dest):
                with self.assertRaises(ValueError):
                    self.service.upload_backup("bucket", src, bad_dest)

    def test_upload_and_download_valid_backup_inside_backups_dir(self):
        src = self.root / "source.zip"
        src.write_bytes(b"valid-backup-bytes")

        self.service.upload_backup("bucket", src, "../server/backups/hourly/world.zip")
        stored = self.backup_dir / "world.zip"
        self.assertTrue(stored.is_file())
        self.assertEqual(stored.read_bytes(), b"valid-backup-bytes")

        dest = self.root / "restore_tmp" / "nested" / "download.zip"
        self.service.download_backup("bucket", dest, "../server/backups/hourly/world.zip")
        self.assertTrue(dest.is_file())
        self.assertEqual(dest.read_bytes(), b"valid-backup-bytes")
        # Ensure no bogus "../<dest>" directory was created relative to app_dir.
        bogus = Path(f"../{dest}").parent
        self.assertFalse(bogus.exists())

    def test_upload_and_download_relative_to_backups_dir(self):
        src = self.root / "source2.zip"
        src.write_bytes(b"rel-bytes")

        self.service.upload_backup("bucket", src, "hourly/rel.zip")
        stored = self.backup_dir / "rel.zip"
        self.assertTrue(stored.is_file())
        self.assertEqual(stored.read_bytes(), b"rel-bytes")

        dest = self.root / "restore_rel" / "download.zip"
        self.service.download_backup("bucket", dest, "hourly/rel.zip")
        self.assertEqual(dest.read_bytes(), b"rel-bytes")


if __name__ == "__main__":
    unittest.main()
