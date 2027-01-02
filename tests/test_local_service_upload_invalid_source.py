import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_local_service():
    pkg_src = types.ModuleType("src")
    pkg_src.__path__ = [str(Path("src").resolve())]
    pkg_cs = types.ModuleType("src.cloud_services")
    pkg_cs.__path__ = [str(Path("src/cloud_services").resolve())]
    pkg_models = types.ModuleType("src.models")
    pkg_models.__path__ = [str(Path("src/models").resolve())]
    pkg_utils = types.ModuleType("src.utils")
    pkg_utils.__path__ = [str(Path("src/utils").resolve())]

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

    safety_spec = importlib.util.spec_from_file_location("src.utils.safety", Path("src/utils/safety.py"))
    safety_mod = importlib.util.module_from_spec(safety_spec)
    safety_spec.loader.exec_module(safety_mod)

    overrides = {
        "src": pkg_src,
        "src.cloud_services": pkg_cs,
        "src.cloud_services.base": base_mod,
        "src.models": pkg_models,
        "src.models.backups": backups_mod,
        "src.utils": pkg_utils,
        "src.utils.safety": safety_mod,
    }
    saved = {k: sys.modules.get(k) for k in overrides}
    sys.modules.update(overrides)
    try:
        spec = importlib.util.spec_from_file_location(
            "src.cloud_services.local_service",
            Path("src/cloud_services/local_service.py"),
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.LocalService()
    finally:
        for k, old in saved.items():
            if old is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = old


class TestLocalServiceUploadInvalidSource(unittest.TestCase):
    def test_rejects_invalid_backup_path_with_value_error(self):
        service = _load_local_service()
        for bad_source in ("", "   ", "src\x00.zip", None, 123):
            with self.subTest(backup_path=bad_source):
                with self.assertRaisesRegex(ValueError, "Invalid backup source path"):
                    service.upload_backup("local", bad_source, "world/backup.zip")


if __name__ == "__main__":
    unittest.main()
