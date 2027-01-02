import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_local_service():
    repo_root = Path(__file__).resolve().parent.parent
    stubs = {}
    def mod(name, **attrs):
        m = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(m, k, v)
        stubs[name] = m
        return m

    src = mod('src')
    src.__path__ = [str(repo_root / 'src')]
    cs = mod('src.cloud_services')
    cs.__path__ = [str(repo_root / 'src' / 'cloud_services')]
    mod('src.cloud_services.base', CloudService=object)
    models = mod('src.models')
    models.__path__ = [str(repo_root / 'src' / 'models')]
    mod('src.models.backups', Backup=object, BackupsList=object)
    utils = mod('src.utils')
    utils.__path__ = [str(repo_root / 'src' / 'utils')]

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec_safety = importlib.util.spec_from_file_location(
            'src.utils.safety', repo_root / 'src' / 'utils' / 'safety.py'
        )
        m_safety = importlib.util.module_from_spec(spec_safety)
        sys.modules['src.utils.safety'] = m_safety
        spec_safety.loader.exec_module(m_safety)

        spec = importlib.util.spec_from_file_location(
            'src.cloud_services.local_service',
            repo_root / 'src' / 'cloud_services' / 'local_service.py',
        )
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev
        sys.modules.pop('src.utils.safety', None)


class TestLocalServiceInnerTraversal(unittest.TestCase):
    def setUp(self):
        self.mod = _load_local_service()
        self.tmp = tempfile.TemporaryDirectory()
        self.prev_cwd = os.getcwd()
        self.geode_dir = Path(self.tmp.name) / "geode"
        self.geode_dir.mkdir()
        (Path(self.tmp.name) / "server" / "backups" / "hourly").mkdir(parents=True)
        os.chdir(self.geode_dir)

    def tearDown(self):
        os.chdir(self.prev_cwd)
        self.tmp.cleanup()

    def test_accepts_list_backups_relative_prefix(self):
        resolved = self.mod._resolve_backup_path("../server/backups/hourly/world.zip")
        expected = Path("../server/backups/hourly/world.zip").resolve()
        self.assertEqual(resolved, expected)

    def test_rejects_inner_dotdot_traversal_under_backups_prefix(self):
        for bad in [
            "../server/backups/hourly/../daily/world.zip",
            "../server/backups/../server/backups/hourly/world.zip",
        ]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.mod._resolve_backup_path(bad)


if __name__ == "__main__":
    unittest.main()
