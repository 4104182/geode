import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock


def _load_gcloud_module(uploaded):
    root = Path(__file__).resolve().parent.parent
    pkg = types.ModuleType('src.cloud_services')
    pkg.__path__ = [str(root / 'src' / 'cloud_services')]

    base_mod = types.ModuleType('src.cloud_services.base')
    base_mod.CloudService = object

    models_mod = types.ModuleType('src.models.backups')
    models_mod.Backup = object
    models_mod.BackupsList = object

    class FakeBlob:
        def upload_from_filename(self, path, if_generation_match=0):
            uploaded.append((path, if_generation_match))

    class FakeBucket:
        def blob(self, name):
            uploaded.append(('blob', name))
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


class TestGcloudUploadDestControlChars(unittest.TestCase):
    def test_rejects_control_characters(self):
        uploaded = []
        mod = _load_gcloud_module(uploaded)
        with tempfile.NamedTemporaryFile() as f:
            for bad in ('daily/a\n.zip', 'daily/a\r.zip', 'daily/a\x00.zip', 'daily/a\x1b.zip', 'daily/a\x7f.zip'):
                with self.assertRaises(ValueError):
                    mod.GcloudService().upload_backup('my-bucket', Path(f.name), bad)
        self.assertEqual(uploaded, [])

    def test_accepts_valid_dest_path(self):
        uploaded = []
        mod = _load_gcloud_module(uploaded)
        with tempfile.NamedTemporaryFile() as f:
            mod.GcloudService().upload_backup('my-bucket', Path(f.name), 'daily/a.zip')
        self.assertEqual(uploaded[0], ('blob', 'daily/a.zip'))


if __name__ == '__main__':
    unittest.main()
