import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_gcloud_service():
    names = (
        'google',
        'google.cloud',
        'google.cloud.storage',
        'src.cloud_services',
        'src.cloud_services.base',
        'src.models',
        'src.models.backups',
    )
    saved = {n: sys.modules.get(n) for n in names}

    google_mod = types.ModuleType('google')
    cloud_mod = types.ModuleType('google.cloud')
    storage_mod = types.ModuleType('google.cloud.storage')

    class FakeBlob:
        def download_to_filename(self, filename):
            Path(filename).write_bytes(b'zipdata')

    class FakeBucket:
        def blob(self, _name):
            return FakeBlob()

    class FakeClient:
        def get_bucket(self, _name):
            return FakeBucket()

    storage_mod.Client = FakeClient
    storage_mod.Blob = FakeBlob
    cloud_mod.storage = storage_mod
    google_mod.cloud = cloud_mod
    sys.modules['google'] = google_mod
    sys.modules['google.cloud'] = cloud_mod
    sys.modules['google.cloud.storage'] = storage_mod

    base_mod = types.ModuleType('src.cloud_services.base')
    base_mod.CloudService = object
    sys.modules['src.cloud_services'] = types.ModuleType('src.cloud_services')
    sys.modules['src.cloud_services.base'] = base_mod

    models_mod = types.ModuleType('src.models.backups')
    models_mod.Backup = dict
    models_mod.BackupsList = dict
    sys.modules['src.models'] = types.ModuleType('src.models')
    sys.modules['src.models.backups'] = models_mod

    try:
        path = Path(__file__).resolve().parent.parent / 'src' / 'cloud_services' / 'gcloud_service.py'
        spec = importlib.util.spec_from_file_location('src.cloud_services.gcloud_service', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for n, prev in saved.items():
            if prev is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = prev


class TestGcloudDownloadBackup(unittest.TestCase):
    def test_download_backup_creates_missing_parent_directories(self):
        mod = _load_gcloud_service()
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / 'nested' / 'dir' / 'backup.zip'
            mod.GcloudService().download_backup('bucket', dest, 'world/backup.zip')
            self.assertEqual(dest.read_bytes(), b'zipdata')

    def test_download_backup_accepts_str_path(self):
        mod = _load_gcloud_service()
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / 'sub' / 'backup.zip'
            mod.GcloudService().download_backup('bucket', str(dest), 'world/backup.zip')
            self.assertEqual(dest.read_bytes(), b'zipdata')


if __name__ == '__main__':
    unittest.main()
