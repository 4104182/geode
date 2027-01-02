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
    models_mod.Backup = object
    models_mod.BackupsList = object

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


class TestLocalDownloadDestControlChars(unittest.TestCase):
    def test_rejects_control_characters(self):
        mod = _load_local_service_module()
        for bad in ('a\nb.zip', 'a\rb.zip', 'a\x00b.zip', 'a\x1bb.zip', 'a\x7f.zip'):
            with self.assertRaises(ValueError):
                mod.LocalService().download_backup('unused', Path(bad), 'daily/a.zip')

    def test_missing_backup_with_valid_dest_raises_file_not_found(self):
        mod = _load_local_service_module()
        with self.assertRaises(FileNotFoundError):
            mod.LocalService().download_backup('unused', Path('valid_dest.zip'), 'daily/definitely_missing_12345.zip')


if __name__ == '__main__':
    unittest.main()
