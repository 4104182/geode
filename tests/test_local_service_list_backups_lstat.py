import importlib.util
import os
import sys
import tempfile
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


class TestLocalServiceListBackupsLstat(unittest.TestCase):
    def test_uses_nofollow_stat_and_rejects_symlinks_and_dirs(self):
        mod = _load_local_service()
        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / 'server' / 'backups' / 'world'
            bdir.mkdir(parents=True)
            good = bdir / 'good.zip'
            good.write_bytes(b'12345')
            (bdir / 'dir.zip').mkdir()
            outside = Path(td) / 'outside.zip'
            outside.write_bytes(b'SECRET_DATA_1234567890')
            (bdir / 'link.zip').symlink_to(outside)

            geode_cwd = Path(td) / 'geode'
            geode_cwd.mkdir()
            old_cwd = os.getcwd()
            orig_stat = os.stat
            stat_follow_flags = []

            def spy_stat(p, *, follow_symlinks=True):
                if Path(p).name == 'good.zip':
                    stat_follow_flags.append(follow_symlinks)
                return orig_stat(p, follow_symlinks=follow_symlinks)

            os.chdir(geode_cwd)
            mod.os.stat = spy_stat
            try:
                res = mod.LocalService().list_backups('ignored')
            finally:
                mod.os.stat = orig_stat
                os.chdir(old_cwd)

            self.assertEqual([b['name'] for b in res.root], ['good.zip'])
            self.assertEqual(res.root[0]['size_bytes'], 5)
            self.assertEqual(stat_follow_flags, [False])


if __name__ == '__main__':
    unittest.main()
