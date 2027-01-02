import os
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_local_service():
    """Import LocalService with lightweight Backup/BackupsList stubs."""
    class _FakeBackup:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    class _FakeBackupsList:
        def __init__(self, root):
            self.root = root

    models_mod = types.ModuleType("src.models.backups")
    models_mod.Backup = _FakeBackup
    models_mod.BackupsList = _FakeBackupsList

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


class LocalServiceListBackupsTest(unittest.TestCase):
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
        self.secret = self.root / "secret.zip"
        self.secret.write_bytes(b"SECRET")
        os.chdir(self.app_dir)

    def tearDown(self):
        os.chdir(self.orig_cwd)
        self.tmp.cleanup()

    def test_list_backups_skips_symlinks_and_directories(self):
        valid = self.backup_dir / "world.zip"
        valid.write_bytes(b"valid-zip")

        broken_link = self.backup_dir / "broken.zip"
        broken_link.symlink_to(self.root / "missing.zip")

        escape_link = self.backup_dir / "escape.zip"
        escape_link.symlink_to(self.secret)

        fake_dir = self.backup_dir / "dir_backup.zip"
        fake_dir.mkdir()

        result = self.service.list_backups("bucket")
        names = [item.name for item in result.root]
        self.assertEqual(names, ["world.zip"])
        self.assertEqual(result.root[0].type, "hourly")
        self.assertEqual(result.root[0].size_bytes, len(b"valid-zip"))


if __name__ == "__main__":
    unittest.main()
