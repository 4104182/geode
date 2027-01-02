import os
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_local_service():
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


class LocalServiceListBackupsRootTypeTest(unittest.TestCase):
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

    def test_root_level_backup_uses_unknown_type(self):
        root_zip = self.backup_root / "root.zip"
        root_zip.write_bytes(b"root-backup")

        result = self.service.list_backups("bucket", glob_filter="*.zip")
        self.assertEqual(len(result.root), 1)
        self.assertEqual(result.root[0].name, "root.zip")
        self.assertEqual(result.root[0].type, "unknown")


if __name__ == "__main__":
    unittest.main()
