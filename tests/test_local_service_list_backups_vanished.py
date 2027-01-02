import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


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

    class _Backup:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    class _BackupsList:
        def __init__(self, root):
            self.root = root

    models_pkg = types.ModuleType('src.models')
    models_pkg.__path__ = [str(repo_root / 'src' / 'models')]
    models_backups = types.ModuleType('src.models.backups')
    models_backups.Backup = _Backup
    models_backups.BackupsList = _BackupsList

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


class LocalServiceListBackupsVanishedTest(unittest.TestCase):
    def test_skips_file_removed_during_listing(self):
        mod = _load_local_service()
        with tempfile.TemporaryDirectory() as td:
            old_cwd = Path.cwd()
            try:
                base = Path(td) / 'geode'
                base.mkdir()
                backup_dir = Path(td) / 'server' / 'backups' / 'hourly'
                backup_dir.mkdir(parents=True)
                vanished = backup_dir / 'a_vanished.zip'
                kept = backup_dir / 'b_kept.zip'
                vanished.write_bytes(b'ZIP1')
                kept.write_bytes(b'ZIP2')
                os.chdir(base)

                real_stat = os.stat
                real_getsize = os.path.getsize

                def _stat_vanish(path, *a, **k):
                    if Path(path).name == 'a_vanished.zip':
                        raise FileNotFoundError(str(path))
                    return real_stat(path, *a, **k)

                def _getsize_vanish(path):
                    if Path(path).name == 'a_vanished.zip':
                        raise FileNotFoundError(str(path))
                    return real_getsize(path)

                with patch('os.stat', side_effect=_stat_vanish), patch(
                    'os.path.getsize', side_effect=_getsize_vanish
                ):
                    result = mod.LocalService().list_backups('unused', glob_filter='**/*.zip')

                self.assertEqual([b.name for b in result.root], ['b_kept.zip'])
            finally:
                os.chdir(old_cwd)


if __name__ == '__main__':
    unittest.main()
