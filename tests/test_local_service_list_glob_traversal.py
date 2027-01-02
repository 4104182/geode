import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_local_service():
    repo_root = Path(__file__).resolve().parents[1]
    base_path = repo_root / 'src' / 'cloud_services' / 'base.py'
    local_path = repo_root / 'src' / 'cloud_services' / 'local_service.py'

    backups_mod = types.ModuleType('src.models.backups')

    class _Backup:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    class _BackupsList:
        def __init__(self, root):
            self.root = root

    backups_mod.Backup = _Backup
    backups_mod.BackupsList = _BackupsList

    pkg_mod = types.ModuleType('src.cloud_services')
    pkg_mod.__path__ = [str(repo_root / 'src' / 'cloud_services')]

    injected = {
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

        spec_local = importlib.util.spec_from_file_location('src.cloud_services.local_service', local_path)
        local_mod = importlib.util.module_from_spec(spec_local)
        sys.modules['src.cloud_services.local_service'] = local_mod
        spec_local.loader.exec_module(local_mod)
        return local_mod
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class TestLocalServiceListGlobTraversal(unittest.TestCase):
    def test_rejects_absolute_glob_filter(self):
        mod = _load_local_service()
        svc = mod.LocalService()
        with self.assertRaises(ValueError):
            svc.list_backups('bucket', '/etc/*')

    def test_rejects_parent_traversal_glob_filter(self):
        mod = _load_local_service()
        svc = mod.LocalService()
        with self.assertRaises(ValueError):
            svc.list_backups('bucket', '../**/*.zip')


if __name__ == '__main__':
    unittest.main()
