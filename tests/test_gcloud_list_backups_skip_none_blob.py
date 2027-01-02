import sys
import types
import unittest
from datetime import datetime
from unittest.mock import patch

if "google" not in sys.modules:
    google = types.ModuleType("google")
    cloud = types.ModuleType("google.cloud")
    storage = types.ModuleType("google.cloud.storage")
    storage.Client = object
    storage.Blob = object
    cloud.storage = storage
    google.cloud = cloud
    sys.modules["google"] = google
    sys.modules["google.cloud"] = cloud
    sys.modules["google.cloud.storage"] = storage

if "pydantic" not in sys.modules:
    pydantic = types.ModuleType("pydantic")

    class _BaseModel:
        def __init__(self, **kw):
            for k, v in kw.items():
                setattr(self, k, v)

        @classmethod
        def model_json_schema(cls, **kw):
            return {}

    class _RootModel:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, root=None):
            self.root = root

    pydantic.BaseModel = _BaseModel
    pydantic.RootModel = _RootModel
    pydantic.create_model = lambda name, **kw: type(name, (_BaseModel,), {})
    sys.modules["pydantic"] = pydantic

if "sanic_ext" not in sys.modules:
    se = types.ModuleType("sanic_ext")
    seo = types.ModuleType("sanic_ext.extensions.openapi")

    class _OA:
        def component(self):
            return lambda cls: cls

    seo.openapi = _OA()
    sys.modules["sanic_ext"] = se
    sys.modules["sanic_ext.extensions"] = types.ModuleType("sanic_ext.extensions")
    sys.modules["sanic_ext.extensions.openapi"] = seo

from src.cloud_services import gcloud_service


class TestGcloudListBackupsSkipNoneBlob(unittest.TestCase):
    def test_skips_none_blob_entries(self):
        blob = types.SimpleNamespace(name="hourly/world.zip", size=42, time_created=datetime(2026, 1, 1))

        class FakeBucket:
            def list_blobs(self, match_glob=None):
                return [None, blob, None]

        class FakeClient:
            def get_bucket(self, name):
                return FakeBucket()

        with patch.object(gcloud_service.storage, "Client", FakeClient):
            result = gcloud_service.GcloudService().list_backups("test-bucket")

        self.assertEqual(len(result.root), 1)
        self.assertEqual(result.root[0].name, "world.zip")
        self.assertEqual(result.root[0].type, "hourly")


if __name__ == "__main__":
    unittest.main()
