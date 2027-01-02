import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock


def _load_gcloud_module(downloaded):
    root = Path(__file__).resolve().parent.parent
    pkg = types.ModuleType('src.cloud_services')
    pkg.__path__ = [str(root / 'src' / 'cloud_services')]

    base_mod = types.ModuleType('src.cloud_services.base')
    base_mod.CloudService = object

    models_mod = types.ModuleType('src.models.backups')
    models_mod.Backup = object
    models_mod.BackupsList = object

    class FakeBlob:
        def download_to_filename(self, path):
            downloaded.append(str(path))

    class FakeBucket:
        def blob(self, name):
            downloaded.append(('blob', name))
            return FakeBlob()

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


class TestGcloudDownloadNameControlChars(unittest.TestCase):
    def test_rejects_control_characters(self):
        downloaded = []
        mod = _load_gcloud_module(downloaded)
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / 'out.zip'
            for bad in ('daily/a\n.zip', 'daily/a\r.zip', 'daily/a\x00.zip', 'daily/a\x1b.zip', 'daily/a\x7f.zip'):
                with self.assertRaises(ValueError):
                    mod.GcloudService().download_backup('my-bucket', dest, bad)
        self.assertEqual(downloaded, [])

    def test_accepts_valid_cloud_backup_name(self):
        downloaded = []
        mod = _load_gcloud_module(downloaded)
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / 'out.zip'
            mod.GcloudService().download_backup('my-bucket', dest, 'daily/a.zip')
        self.assertEqual(downloaded[0], ('blob', 'daily/a.zip'))


if __name__ == '__main__':
    unittest.main()
