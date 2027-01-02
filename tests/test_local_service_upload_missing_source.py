import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_local_service():
    repo_root = Path(__file__).resolve().parent.parent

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
    models_backups.Backup = lambda **kw: types.SimpleNamespace(**kw)
    models_backups.BackupsList = lambda root: types.SimpleNamespace(root=root)

    utils_pkg = types.ModuleType('src.utils')
    utils_pkg.__path__ = [str(repo_root / 'src' / 'utils')]

    stubs = {
        'src': src_pkg,
        'src.cloud_services': cs_pkg,
        'src.cloud_services.base': cs_base,
        'src.models': models_pkg,
        'src.models.backups': models_backups,
        'src.utils': utils_pkg,
    }
    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location(
            'src.cloud_services.local_service',
            repo_root / 'src' / 'cloud_services' / 'local_service.py',
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.LocalService
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class LocalServiceUploadMissingSourceTest(unittest.TestCase):
    def test_does_not_create_dest_parent_when_source_missing_or_directory(self):
        LocalService = _load_local_service()
        with tempfile.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            try:
                base = Path(tmp) / 'geode'
                base.mkdir()
                backup_root = Path(tmp) / 'server' / 'backups'
                backup_root.mkdir(parents=True)
                src_dir = Path(tmp) / 'src_dir'
                src_dir.mkdir()
                os.chdir(base)

                svc = LocalService()
                with self.assertRaises(FileNotFoundError):
                    svc.upload_backup('local', Path(tmp) / 'missing.zip', 'new_dir_missing/out.zip')
                self.assertFalse((backup_root / 'new_dir_missing').exists())

                with self.assertRaises(FileNotFoundError):
                    svc.upload_backup('local', src_dir, 'new_dir_isdir/out.zip')
                self.assertFalse((backup_root / 'new_dir_isdir').exists())
            finally:
                os.chdir(cwd)


if __name__ == '__main__':
    unittest.main()
