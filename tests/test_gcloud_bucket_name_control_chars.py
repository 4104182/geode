import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock


def _load_gcloud_module():
    root = Path(__file__).resolve().parent.parent
    pkg = types.ModuleType('src.cloud_services')
    pkg.__path__ = [str(root / 'src' / 'cloud_services')]

    base_mod = types.ModuleType('src.cloud_services.base')
    base_mod.CloudService = object

    models_mod = types.ModuleType('src.models.backups')
    models_mod.Backup = object
    models_mod.BackupsList = object

    google_mod = types.ModuleType('google')
    gcloud_mod = types.ModuleType('google.cloud')
    gcloud_mod.storage = object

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


class TestGcloudBucketNameControlChars(unittest.TestCase):
    def test_rejects_control_characters(self):
        mod = _load_gcloud_module()
        for bad in ('bucket\nname', 'bucket\rname', 'bucket\x00name', 'bucket\x1bname', 'bucket\x7f'):
            with self.assertRaises(ValueError):
                mod._validate_bucket_name(bad)

    def test_accepts_valid_bucket_name(self):
        mod = _load_gcloud_module()
        self.assertEqual(mod._validate_bucket_name('  my-backup-bucket  '), 'my-backup-bucket')


if __name__ == '__main__':
    unittest.main()
