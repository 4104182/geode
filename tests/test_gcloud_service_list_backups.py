import importlib
import sys
import types
import unittest
from datetime import datetime, timezone


def _load_gcloud_service(fake_blobs):
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    class _FakeBucket:
        def list_blobs(self, match_glob=None):
            return iter(fake_blobs)

    class _FakeClient:
        def get_bucket(self, bucket_name):
            return _FakeBucket()

    class _FakeBackup:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    class _FakeBackupsList:
        def __init__(self, root):
            self.root = root

    ensure('google')
    ensure('google.cloud')
    ensure('google.cloud.storage', Client=_FakeClient, Blob=object)
    ensure('src.cloud_services.base', CloudService=object)
    ensure('src.models')
    ensure('src.models.backups', Backup=_FakeBackup, BackupsList=_FakeBackupsList)

    saved = {k: sys.modules.get(k) for k in stubs}
    saved['src.cloud_services.gcloud_service'] = sys.modules.get('src.cloud_services.gcloud_service')
    try:
        sys.modules.update(stubs)
        sys.modules.pop('src.cloud_services.gcloud_service', None)
        return importlib.import_module('src.cloud_services.gcloud_service')
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class GcloudServiceListBackupsTest(unittest.TestCase):
    def test_list_backups_uses_unknown_type_for_root_level_blob(self):
        now = datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc)
        blobs = [
            types.SimpleNamespace(name='hourly/2027/world.zip', time_created=now, size=1024),
            types.SimpleNamespace(name='root_backup.zip', time_created=now, size=2048),
        ]
        mod = _load_gcloud_service(blobs)
        result = mod.GcloudService().list_backups('my-bucket')
        self.assertEqual(len(result.root), 2)
        self.assertEqual(result.root[0].name, 'world.zip')
        self.assertEqual(result.root[0].type, 'hourly')
        self.assertEqual(result.root[1].name, 'root_backup.zip')
        self.assertEqual(result.root[1].type, 'unknown')


if __name__ == '__main__':
    unittest.main()
