import importlib.util
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _load_cloud_base():
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    ensure('src.models')
    ensure('src.models.backups', BackupsList=object)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'cloud_services' / 'base.py'
        spec = importlib.util.spec_from_file_location('cloud_base_under_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class CloudServiceFactoryTest(unittest.TestCase):
    def setUp(self):
        self.cloud_base = _load_cloud_base()

    def test_rejects_unknown_or_malicious_provider_without_importing(self):
        for bad in ['unknown', '../evil', 'local;import os', '']:
            with self.subTest(provider=bad):
                with patch.dict(os.environ, {'CLOUD_SERVICE': bad}, clear=False):
                    with patch.object(self.cloud_base.importlib, 'import_module') as import_mock:
                        with self.assertRaises(ValueError):
                            self.cloud_base.get_cloud_service()
                        import_mock.assert_not_called()

    def test_loads_allowed_provider_case_insensitive(self):
        fake_cls = lambda: 'ok-instance'
        fake_mod = types.SimpleNamespace(LocalService=fake_cls)
        with patch.dict(os.environ, {'CLOUD_SERVICE': ' LOCAL '}, clear=False):
            with patch.object(self.cloud_base.importlib, 'import_module', return_value=fake_mod) as import_mock:
                result = self.cloud_base.get_cloud_service()
        self.assertEqual(result, 'ok-instance')
        import_mock.assert_called_once_with('src.cloud_services.local_service')


if __name__ == '__main__':
    unittest.main()
