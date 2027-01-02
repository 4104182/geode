import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock


def _load_local_service_module():
    root = Path(__file__).resolve().parent.parent
    pkg = types.ModuleType('src.cloud_services')
    pkg.__path__ = [str(root / 'src' / 'cloud_services')]

    base_mod = types.ModuleType('src.cloud_services.base')
    base_mod.CloudService = object

    models_mod = types.ModuleType('src.models.backups')
    models_mod.Backup = dict
    models_mod.BackupsList = lambda root: root

    stubs = {
        'src.cloud_services': pkg,
        'src.cloud_services.base': base_mod,
        'src.models.backups': models_mod,
    }
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location(
            'src.cloud_services.local_service',
            root / 'src' / 'cloud_services' / 'local_service.py',
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


class TestLocalListGlobControlChars(unittest.TestCase):
    def test_rejects_control_characters(self):
        mod = _load_local_service_module()
        for bad in ('daily/*.zip\n', 'daily/*.zip\r', 'daily/\x00*.zip', 'daily/\x1b*.zip', 'daily/\x7f*.zip'):
            with self.assertRaises(ValueError):
                mod.LocalService().list_backups('unused', bad)

    def test_accepts_valid_glob(self):
        mod = _load_local_service_module()
        self.assertEqual(mod.LocalService().list_backups('unused', '**/**/*.zip'), [])


if __name__ == '__main__':
    unittest.main()
