import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_local_service():
    names = (
        'src.cloud_services',
        'src.cloud_services.base',
        'src.models',
        'src.models.backups',
        'src.utils',
        'src.utils.safety',
    )
    saved = {n: sys.modules.get(n) for n in names}

    base_mod = types.ModuleType('src.cloud_services.base')
    base_mod.CloudService = object
    sys.modules['src.cloud_services'] = types.ModuleType('src.cloud_services')
    sys.modules['src.cloud_services.base'] = base_mod

    models_mod = types.ModuleType('src.models.backups')
    models_mod.Backup = lambda **kw: kw
    models_mod.BackupsList = lambda root: types.SimpleNamespace(root=root)
    sys.modules['src.models'] = types.ModuleType('src.models')
    sys.modules['src.models.backups'] = models_mod

    root = Path(__file__).resolve().parent.parent
    sys.modules['src.utils'] = types.ModuleType('src.utils')
    safety_spec = importlib.util.spec_from_file_location('src.utils.safety', root / 'src' / 'utils' / 'safety.py')
    safety_mod = importlib.util.module_from_spec(safety_spec)
    sys.modules['src.utils.safety'] = safety_mod
    safety_spec.loader.exec_module(safety_mod)

    try:
        spec = importlib.util.spec_from_file_location(
            'src.cloud_services.local_service',
            root / 'src' / 'cloud_services' / 'local_service.py',
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for n, prev in saved.items():
            if prev is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = prev


class TestLocalServiceResolveBackupPathType(unittest.TestCase):
    def test_rejects_non_string_backup_paths_with_value_error(self):
        mod = _load_local_service()
        for bad in (None, 123, ['world/b.zip'], {'path': 'world/b.zip'}, b'world/b.zip'):
            with self.subTest(raw_path=bad):
                with self.assertRaises(ValueError):
                    mod._resolve_backup_path(bad)


if __name__ == '__main__':
    unittest.main()
