import os
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_local_service():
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

    from src.cloud_services.local_service import LocalService

    return LocalService


class TestLocalListBackupsControlChars(unittest.TestCase):
    def test_skips_entries_with_control_chars_in_path(self):
        service = _load_local_service()()
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            work_dir = Path(tmp) / "geode"
            backups_dir = Path(tmp) / "server" / "backups" / "world"
            work_dir.mkdir(parents=True)
            backups_dir.mkdir(parents=True)

            good_file = backups_dir / "good.zip"
            good_file.write_bytes(b"ok")
            for name in ("bad\n.zip", "bad\r.zip", "bad\x1b.zip", "bad\x7f.zip"):
                (backups_dir / name).write_bytes(b"bad")

            try:
                os.chdir(work_dir)
                result = service.list_backups("unused")
            finally:
                os.chdir(orig_cwd)

        self.assertEqual([b.name for b in result.root], ["good.zip"])


if __name__ == "__main__":
    unittest.main()
