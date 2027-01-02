import importlib
import os
import sys
import types
import unittest
from unittest.mock import patch


def _import_gcloud_service():
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    ensure('google')
    ensure('google.cloud')
    ensure('google.cloud.storage', Client=object, Blob=object)
    ensure('src.cloud_services.base', CloudService=object)
    ensure('src.models')
    ensure('src.models.backups', Backup=object, BackupsList=object)

    saved = {k: sys.modules.get(k) for k in stubs}
    saved['src.cloud_services.gcloud_service'] = sys.modules.get('src.cloud_services.gcloud_service')
    try:
        sys.modules.update(stubs)
        sys.modules.pop('src.cloud_services.gcloud_service', None)
        return importlib.import_module('src.cloud_services.gcloud_service')
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class GcloudServiceEnvTest(unittest.TestCase):
    def test_preserves_existing_google_credentials_env(self):
        with patch.dict(os.environ, {'GOOGLE_APPLICATION_CREDENTIALS': '/custom/creds.json'}, clear=False):
            _import_gcloud_service()
            self.assertEqual(os.environ['GOOGLE_APPLICATION_CREDENTIALS'], '/custom/creds.json')

    def test_sets_default_google_credentials_env_when_unset(self):
        env = dict(os.environ)
        env.pop('GOOGLE_APPLICATION_CREDENTIALS', None)
        with patch.dict(os.environ, env, clear=True):
            _import_gcloud_service()
            self.assertEqual(os.environ['GOOGLE_APPLICATION_CREDENTIALS'], '../google-credentials.json')


if __name__ == '__main__':
    unittest.main()
