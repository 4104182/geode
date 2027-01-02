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


class LocalServiceListBackupsEscapeTest(unittest.TestCase):
    def setUp(self):
        self.LocalService = _load_local_service()
        self.service = self.LocalService()
        self.orig_cwd = os.getcwd()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.app_dir = self.root / "geode"
        self.backup_root = self.root / "server" / "backups"
        self.hourly = self.backup_root / "hourly"
        self.outside = self.root / "outside"
        self.app_dir.mkdir(parents=True)
        self.hourly.mkdir(parents=True)
        self.outside.mkdir(parents=True)
        os.chdir(self.app_dir)

    def tearDown(self):
        os.chdir(self.orig_cwd)
        self.tmp.cleanup()

    def test_list_backups_skips_file_under_symlinked_parent_dir_escaping_root(self):
        valid = self.hourly / "world.zip"
        valid.write_bytes(b"valid-zip")

        outside_zip = self.outside / "secret.zip"
        outside_zip.write_bytes(b"secret-zip")

        link_dir = self.backup_root / "linked_outside"
        link_dir.symlink_to(self.outside, target_is_directory=True)

        result = self.service.list_backups("bucket")
        names = [item.name for item in result.root]
        self.assertEqual(names, ["world.zip"])

    def test_list_backups_skips_symlinked_parent_dir_with_explicit_glob(self):
        outside_zip = self.outside / "secret.zip"
        outside_zip.write_bytes(b"secret-zip")

        link_dir = self.backup_root / "linked_outside"
        link_dir.symlink_to(self.outside, target_is_directory=True)

        result = self.service.list_backups("bucket", glob_filter="linked_outside/*.zip")
        self.assertEqual(result.root, [])


if __name__ == "__main__":
    unittest.main()
