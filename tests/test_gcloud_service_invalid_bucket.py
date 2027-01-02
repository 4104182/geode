import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_gcloud_service(client_factory):
    google_mod = types.ModuleType("google")
    cloud_mod = types.ModuleType("google.cloud")
    storage_mod = types.ModuleType("google.cloud.storage")
    storage_mod.Client = client_factory
    storage_mod.Blob = object
    cloud_mod.storage = storage_mod
    google_mod.cloud = cloud_mod

    pkg_src = types.ModuleType("src")
    pkg_src.__path__ = [str(Path("src").resolve())]
    pkg_cs = types.ModuleType("src.cloud_services")
    pkg_cs.__path__ = [str(Path("src/cloud_services").resolve())]
    pkg_models = types.ModuleType("src.models")
    pkg_models.__path__ = [str(Path("src/models").resolve())]

    base_mod = types.ModuleType("src.cloud_services.base")

    class _CloudService:
        pass

    base_mod.CloudService = _CloudService

    backups_mod = types.ModuleType("src.models.backups")

    class _Backup:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    class _BackupsList:
        def __init__(self, root=None):
            self.root = list(root or [])

    backups_mod.Backup = _Backup
    backups_mod.BackupsList = _BackupsList

    saved = {}
    overrides = {
        "google": google_mod,
        "google.cloud": cloud_mod,
        "google.cloud.storage": storage_mod,
        "src": pkg_src,
        "src.cloud_services": pkg_cs,
        "src.cloud_services.base": base_mod,
        "src.models": pkg_models,
        "src.models.backups": backups_mod,
    }
    for name, mod in overrides.items():
        saved[name] = sys.modules.get(name)
        sys.modules[name] = mod

    try:
        spec = importlib.util.spec_from_file_location(
            "src.cloud_services.gcloud_service",
            Path("src/cloud_services/gcloud_service.py"),
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        for name, old in saved.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old


class TestGcloudServiceInvalidBucket(unittest.TestCase):
    def test_rejects_invalid_bucket_name_before_creating_client(self):
        client_calls = []

        def _fake_client():
            client_calls.append(True)
            raise AssertionError("storage.Client() must not be called for invalid bucket_name")

        mod = _load_gcloud_service(_fake_client)
        service = mod.GcloudService()

        with tempfile.NamedTemporaryFile(suffix=".zip") as tmp_file:
            backup_file = Path(tmp_file.name)
            for bad_bucket in ("", "   ", "bucket\x00name", None):
                with self.subTest(op="list_backups", bucket_name=bad_bucket):
                    with self.assertRaises(ValueError):
                        service.list_backups(bad_bucket)
                with self.subTest(op="upload_backup", bucket_name=bad_bucket):
                    with self.assertRaises(ValueError):
                        service.upload_backup(bad_bucket, backup_file, "world/backup.zip")
                with self.subTest(op="download_backup", bucket_name=bad_bucket):
                    with self.assertRaises(ValueError):
                        service.download_backup(bad_bucket, Path("/tmp/out.zip"), "world/backup.zip")

        self.assertEqual(client_calls, [])


if __name__ == "__main__":
    unittest.main()
