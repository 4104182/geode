import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_gcloud_service(client_calls):
    repo_root = Path(__file__).resolve().parent.parent

    class _FakeClient:
        def __init__(self):
            client_calls.append('Client')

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

    models_pkg = types.ModuleType('src.models')
    models_pkg.__path__ = [str(repo_root / 'src' / 'models')]
    models_backups = types.ModuleType('src.models.backups')
    models_backups.Backup = object
    models_backups.BackupsList = object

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
        return mod.GcloudService
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class GcloudServiceUploadMissingSourceTest(unittest.TestCase):
    def test_fails_before_creating_storage_client_when_source_missing_or_directory(self):
        client_calls = []
        GcloudService = _load_gcloud_service(client_calls)
        with tempfile.TemporaryDirectory() as tmp:
            svc = GcloudService()
            with self.assertRaises(FileNotFoundError):
                svc.upload_backup('test-bucket', Path(tmp) / 'missing.zip', 'hourly/out.zip')
            with self.assertRaises(FileNotFoundError):
                svc.upload_backup('test-bucket', Path(tmp), 'hourly/out.zip')
            self.assertEqual(client_calls, [])


if __name__ == '__main__':
    unittest.main()
