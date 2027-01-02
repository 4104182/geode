import sys
import types
import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch


def _load_gcloud_service():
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


class TestGcloudListBackupsControlChars(unittest.TestCase):
    def test_skips_blobs_with_control_chars_in_name(self):
        service = _load_gcloud_service()()
        ts = datetime(2027, 1, 1, 0, 0, 0)
        blobs = [
            types.SimpleNamespace(name="world/bad\n.zip", time_created=ts, size=10),
            types.SimpleNamespace(name="world/bad\r.zip", time_created=ts, size=10),
            types.SimpleNamespace(name="world/bad\x1b.zip", time_created=ts, size=10),
            types.SimpleNamespace(name="world/bad\x7f.zip", time_created=ts, size=10),
            types.SimpleNamespace(name="world/good.zip", time_created=ts, size=42),
        ]
        mock_bucket = MagicMock()
        mock_bucket.list_blobs.return_value = blobs
        mock_client = MagicMock()
        mock_client.get_bucket.return_value = mock_bucket

        with patch("src.cloud_services.gcloud_service.storage.Client", return_value=mock_client):
            result = service.list_backups("my-bucket")

        self.assertEqual([b.full_path for b in result.root], ["world/good.zip"])


if __name__ == "__main__":
    unittest.main()
