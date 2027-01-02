import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_local_service():
    # Minimal stubs so src.cloud_services.local_service imports without pydantic/sanic.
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
    models_backups.Backup = dict
    models_backups.BackupsList = dict

    utils_pkg = types.ModuleType('src.utils')
    utils_pkg.__path__ = [str(repo_root / 'src' / 'utils')]

    safety_spec = importlib.util.spec_from_file_location(
        'src.utils.safety', repo_root / 'src' / 'utils' / 'safety.py'
    )
    safety_mod = importlib.util.module_from_spec(safety_spec)
    safety_spec.loader.exec_module(safety_mod)

    stubs = {
        'src': src_pkg,
        'src.cloud_services': cs_pkg,
        'src.cloud_services.base': cs_base,
        'src.models': models_pkg,
        'src.models.backups': models_backups,
        'src.utils': utils_pkg,
        'src.utils.safety': safety_mod,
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
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class LocalServiceBlankPathTest(unittest.TestCase):
    def setUp(self):
        self.mod = _load_local_service()

    def test_rejects_whitespace_only_backup_path(self):
        for bad_path in (' ', '   ', '\t', '\n', ' \t\n '):
            with self.subTest(raw_path=bad_path):
                with self.assertRaises(ValueError):
                    self.mod._resolve_backup_path(bad_path)

    def test_allows_normal_relative_backup_path(self):
        with tempfile.TemporaryDirectory() as td:
            old_cwd = Path.cwd()
            try:
                base = Path(td) / 'geode'
                base.mkdir()
                (Path(td) / 'server' / 'backups' / 'hourly').mkdir(parents=True)
                import os
                os.chdir(base)
                resolved = self.mod._resolve_backup_path('hourly/world.zip')
                self.assertEqual(resolved, (Path(td) / 'server' / 'backups' / 'hourly' / 'world.zip').resolve())
            finally:
                import os
                os.chdir(old_cwd)


if __name__ == '__main__':
    unittest.main()
