import importlib.util
import sys
import types
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace


def _load_gcloud_service(blobs):
    repo_root = Path(__file__).resolve().parent.parent

    class _FakeBucket:
        def list_blobs(self, match_glob=None):
            return iter(blobs)

    class _FakeClient:
        def get_bucket(self, bucket_name):
            return _FakeBucket()

    google_mod = types.ModuleType('google')
    google_cloud_mod = types.ModuleType('google.cloud')
    storage_mod = types.ModuleType('google.cloud.storage')
    storage_mod.Client = _FakeClient
    storage_mod.Blob = object
    google_cloud_mod.storage = storage_mod
    google_mod.cloud = google_cloud_mod

    src_pkg = types.ModuleType('src')
    src_pkg.__path__ = [str(repo_root / 'src')]
    cs_pkg = types.ModuleType('src.cloud_services')
    cs_pkg.__path__ = [str(repo_root / 'src' / 'cloud_services')]
    cs_base = types.ModuleType('src.cloud_services.base')

    class _CloudService:
        pass

    cs_base.CloudService = _CloudService

    class _Backup:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    class _BackupsList:
        def __init__(self, root):
            self.root = root

    models_pkg = types.ModuleType('src.models')
    models_pkg.__path__ = [str(repo_root / 'src' / 'models')]
    models_backups = types.ModuleType('src.models.backups')
    models_backups.Backup = _Backup
    models_backups.BackupsList = _BackupsList

    stubs = {
        'google': google_mod,
        'google.cloud': google_cloud_mod,
        'google.cloud.storage': storage_mod,
        'src': src_pkg,
        'src.cloud_services': cs_pkg,
        'src.cloud_services.base': cs_base,
        'src.models': models_pkg,
        'src.models.backups': models_backups,
    }
    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location(
            'src.cloud_services.gcloud_service',
            repo_root / 'src' / 'cloud_services' / 'gcloud_service.py',
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class GcloudServiceListBackupsStripNormalizedTest(unittest.TestCase):
    def test_strips_outer_whitespace_before_leading_slash_for_type_and_name(self):
        ts = datetime(2027, 1, 2, 12, 0, 0)
        blobs = [
            SimpleNamespace(name='  /hourly/world.zip', time_created=ts, size=10),
            SimpleNamespace(name='daily/backup.zip  ', time_created=ts, size=20),
        ]
        mod = _load_gcloud_service(blobs)
        result = mod.GcloudService().list_backups('test-bucket')
        self.assertEqual([b.type for b in result.root], ['hourly', 'daily'])
        self.assertEqual([b.name for b in result.root], ['world.zip', 'backup.zip'])
        self.assertEqual(
            [b.full_path for b in result.root],
            ['  /hourly/world.zip', 'daily/backup.zip  '],
        )


if __name__ == '__main__':
    unittest.main()
