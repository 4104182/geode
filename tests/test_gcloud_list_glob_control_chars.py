import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock


def _load_gcloud_module(seen):
    root = Path(__file__).resolve().parent.parent
    pkg = types.ModuleType('src.cloud_services')
    pkg.__path__ = [str(root / 'src' / 'cloud_services')]

    base_mod = types.ModuleType('src.cloud_services.base')
    base_mod.CloudService = object

    models_mod = types.ModuleType('src.models.backups')
    models_mod.Backup = dict
    models_mod.BackupsList = lambda root: root

    class FakeBucket:
        def list_blobs(self, match_glob=None):
            seen.append(match_glob)
            return []

    class FakeClient:
        def get_bucket(self, name):
            return FakeBucket()

    google_mod = types.ModuleType('google')
    gcloud_mod = types.ModuleType('google.cloud')
    gcloud_mod.storage = types.SimpleNamespace(Client=FakeClient)

    stubs = {
        'src.cloud_services': pkg,
        'src.cloud_services.base': base_mod,
        'src.models.backups': models_mod,
        'google': google_mod,
        'google.cloud': gcloud_mod,
    }
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location(
            'src.cloud_services.gcloud_service',
            root / 'src' / 'cloud_services' / 'gcloud_service.py',
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


class TestGcloudListGlobControlChars(unittest.TestCase):
    def test_rejects_control_characters(self):
        seen = []
        mod = _load_gcloud_module(seen)
        for bad in ('daily/*.zip\n', 'daily/*.zip\r', 'daily/\x00*.zip', 'daily/\x1b*.zip', 'daily/\x7f*.zip'):
            with self.assertRaises(ValueError):
                mod.GcloudService().list_backups('my-bucket', bad)
        self.assertEqual(seen, [])

    def test_accepts_valid_glob(self):
        seen = []
        mod = _load_gcloud_module(seen)
        mod.GcloudService().list_backups('my-bucket', '**/**/*.zip')
        self.assertEqual(seen, ['**/**/*.zip'])


if __name__ == '__main__':
    unittest.main()
