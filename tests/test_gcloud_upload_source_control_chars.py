import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _load_gcloud_service():
    # Minimal stubs for optional dependencies not installed in this environment.
    if "google" not in sys.modules:
        google_mod = types.ModuleType("google")
        cloud_mod = types.ModuleType("google.cloud")
        storage_mod = types.ModuleType("google.cloud.storage")
        storage_mod.Client = lambda: None
        cloud_mod.storage = storage_mod
        google_mod.cloud = cloud_mod
        sys.modules["google"] = google_mod
        sys.modules["google.cloud"] = cloud_mod
        sys.modules["google.cloud.storage"] = storage_mod

    if "pydantic" not in sys.modules:
        pydantic_mod = types.ModuleType("pydantic")

        class _BaseModel:
            def __init__(self, **kwargs):
                for k, v in kwargs.items():
                    setattr(self, k, v)

            @classmethod
            def model_json_schema(cls, **kwargs):
                return {}

        class _RootModel(_BaseModel):
            @classmethod
            def __class_getitem__(cls, item):
                return cls

        pydantic_mod.BaseModel = _BaseModel
        pydantic_mod.RootModel = _RootModel
        pydantic_mod.create_model = lambda name, **kwargs: type(name, (_BaseModel,), {})
        sys.modules["pydantic"] = pydantic_mod

    if "sanic_ext" not in sys.modules:
        sanic_ext_mod = types.ModuleType("sanic_ext")
        ext_mod = types.ModuleType("sanic_ext.extensions")
        openapi_mod = types.ModuleType("sanic_ext.extensions.openapi")

        class _OpenAPI:
            @staticmethod
            def component():
                return lambda cls: cls

        openapi_mod.openapi = _OpenAPI
        ext_mod.openapi = openapi_mod
        sanic_ext_mod.extensions = ext_mod
        sys.modules["sanic_ext"] = sanic_ext_mod
        sys.modules["sanic_ext.extensions"] = ext_mod
        sys.modules["sanic_ext.extensions.openapi"] = openapi_mod

    from src.cloud_services.gcloud_service import GcloudService

    return GcloudService


class TestGcloudUploadSourceControlChars(unittest.TestCase):
    def test_rejects_control_chars_in_backup_path_before_client(self):
        service = _load_gcloud_service()()
        for bad_path in (
            "backup\n.zip",
            "backup\r.zip",
            "backup\x1b.zip",
            "backup\x7f.zip",
            Path("backup\n.zip"),
        ):
            with self.subTest(bad_path=bad_path):
                with patch("src.cloud_services.gcloud_service.storage.Client") as mock_client:
                    with self.assertRaises(ValueError):
                        service.upload_backup("my-bucket", bad_path, "world/backup.zip")
                    mock_client.assert_not_called()

    def test_allows_clean_backup_path_to_reach_client(self):
        service = _load_gcloud_service()()
        with patch.object(Path, "is_file", return_value=True), patch(
            "src.cloud_services.gcloud_service.storage.Client"
        ) as mock_client:
            service.upload_backup("my-bucket", Path("world-backup.zip"), "world/backup.zip")
            mock_client.assert_called_once()


if __name__ == "__main__":
    unittest.main()
