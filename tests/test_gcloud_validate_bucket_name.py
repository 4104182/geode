import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_gcloud_service():
    root = Path(__file__).resolve().parent.parent
    stub_names = [
        "google",
        "google.cloud",
        "google.cloud.storage",
        "src",
        "src.cloud_services",
        "src.cloud_services.base",
        "src.models",
        "src.models.backups",
    ]
    saved = {name: sys.modules.get(name) for name in stub_names}
    try:
        for name in stub_names:
            sys.modules[name] = types.ModuleType(name)

        sys.modules["src"].__path__ = [str(root / "src")]
        sys.modules["src.cloud_services"].__path__ = [str(root / "src" / "cloud_services")]
        sys.modules["src.models"].__path__ = [str(root / "src" / "models")]
        sys.modules["google.cloud"].storage = sys.modules["google.cloud.storage"]
        sys.modules["google.cloud.storage"].Client = object
        sys.modules["google.cloud.storage"].Blob = object
        sys.modules["src.cloud_services.base"].CloudService = object
        sys.modules["src.models.backups"].Backup = object
        sys.modules["src.models.backups"].BackupsList = object

        spec = importlib.util.spec_from_file_location(
            "src.cloud_services.gcloud_service",
            root / "src" / "cloud_services" / "gcloud_service.py",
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


class TestValidateBucketName(unittest.TestCase):
    def setUp(self):
        self.mod = _load_gcloud_service()

    def test_rejects_slashes_and_dot_segments(self):
        bad_names = [
            "bucket/extra",
            "bucket\\extra",
            "../other",
            "..",
            ".",
            "/leading-slash",
        ]
        for bad in bad_names:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.mod._validate_bucket_name(bad)

    def test_accepts_valid_bucket_name(self):
        self.assertEqual(self.mod._validate_bucket_name("  my-backup-bucket_1.0  "), "my-backup-bucket_1.0")


if __name__ == "__main__":
    unittest.main()
