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


class LocalServiceInvalidGlobFilterTest(unittest.TestCase):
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

    def test_rejects_invalid_and_traversal_glob_filters(self):
        invalid_filters = (
            None,
            123,
            "",
            "   ",
            "*.zip\x00",
            "/etc/*",
            "C:\\backups\\*.zip",
            "../outside/*.zip",
            "..\\outside\\*.zip",
            "hourly/../../outside/*.zip",
        )
        for bad_filter in invalid_filters:
            with self.subTest(glob_filter=bad_filter):
                with self.assertRaises(ValueError):
                    self.service.list_backups("bucket", glob_filter=bad_filter)

    def test_allows_valid_relative_glob_filter(self):
        hourly = self.backup_root / "hourly"
        hourly.mkdir(parents=True)
        (hourly / "world.zip").write_bytes(b"ok")

        result = self.service.list_backups("bucket", glob_filter="hourly/*.zip")
        self.assertEqual([item.name for item in result.root], ["world.zip"])


if __name__ == "__main__":
    unittest.main()
