import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_gcloud_service():
    repo_root = Path(__file__).resolve().parents[1]
    base_path = repo_root / 'src' / 'cloud_services' / 'base.py'
    gcloud_path = repo_root / 'src' / 'cloud_services' / 'gcloud_service.py'

    backups_mod = types.ModuleType('src.models.backups')

    class _Backup:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    class _BackupsList:
        def __init__(self, root):
            self.root = root

    backups_mod.Backup = _Backup
    backups_mod.BackupsList = _BackupsList

    google_mod = types.ModuleType('google')
    cloud_mod = types.ModuleType('google.cloud')
    storage_mod = types.ModuleType('google.cloud.storage')

    client_calls = []

    class _Client:
        def __init__(self):
            client_calls.append(True)
            raise AssertionError("storage.Client() should not be called for invalid glob_filter")

    storage_mod.Client = _Client
    storage_mod.Blob = object
    cloud_mod.storage = storage_mod
    google_mod.cloud = cloud_mod

    pkg_mod = types.ModuleType('src.cloud_services')
    pkg_mod.__path__ = [str(repo_root / 'src' / 'cloud_services')]

    injected = {
        'google': google_mod,
        'google.cloud': cloud_mod,
        'google.cloud.storage': storage_mod,
        'src.models.backups': backups_mod,
        'src.cloud_services': pkg_mod,
    }
    saved = {k: sys.modules.get(k) for k in injected}
    try:
        sys.modules.update(injected)
        spec_base = importlib.util.spec_from_file_location('src.cloud_services.base', base_path)
        base_mod = importlib.util.module_from_spec(spec_base)
        sys.modules['src.cloud_services.base'] = base_mod
        spec_base.loader.exec_module(base_mod)

        spec_gcloud = importlib.util.spec_from_file_location('src.cloud_services.gcloud_service', gcloud_path)
        gcloud_mod = importlib.util.module_from_spec(spec_gcloud)
        sys.modules['src.cloud_services.gcloud_service'] = gcloud_mod
        spec_gcloud.loader.exec_module(gcloud_mod)
        return gcloud_mod, client_calls
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class TestGcloudListGlobTraversal(unittest.TestCase):
    def test_rejects_absolute_glob_filter_before_client(self):
        mod, client_calls = _load_gcloud_service()
        svc = mod.GcloudService()
        with self.assertRaises(ValueError):
            svc.list_backups('my-bucket', '/etc/*')
        self.assertEqual(client_calls, [])

    def test_rejects_parent_traversal_glob_filter_before_client(self):
        mod, client_calls = _load_gcloud_service()
        svc = mod.GcloudService()
        with self.assertRaises(ValueError):
            svc.list_backups('my-bucket', '../**/*.zip')
        self.assertEqual(client_calls, [])


if __name__ == '__main__':
    unittest.main()
