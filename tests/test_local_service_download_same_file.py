import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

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

from src.cloud_services.local_service import LocalService


class TestLocalServiceDownloadSameFile(unittest.TestCase):
    def test_download_same_file_is_noop(self):
        with tempfile.TemporaryDirectory() as td:
            cwd = os.getcwd()
            try:
                sub = Path(td) / "geode"
                backups = Path(td) / "server" / "backups" / "hourly"
                sub.mkdir(parents=True)
                backups.mkdir(parents=True)
                src = backups / "world.zip"
                src.write_bytes(b"zipdata")
                os.chdir(sub)

                svc = LocalService()
                svc.download_backup("unused", src, "hourly/world.zip")
                self.assertEqual(src.read_bytes(), b"zipdata")
            finally:
                os.chdir(cwd)

    def test_download_different_file_copies_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            cwd = os.getcwd()
            try:
                sub = Path(td) / "geode"
                backups = Path(td) / "server" / "backups" / "hourly"
                sub.mkdir(parents=True)
                backups.mkdir(parents=True)
                src = backups / "world.zip"
                src.write_bytes(b"fresh")
                dest = Path(td) / "restore" / "world.zip"
                os.chdir(sub)

                svc = LocalService()
                svc.download_backup("unused", dest, "hourly/world.zip")
                self.assertEqual(dest.read_bytes(), b"fresh")
            finally:
                os.chdir(cwd)


if __name__ == "__main__":
    unittest.main()
