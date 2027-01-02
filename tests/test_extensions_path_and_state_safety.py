import json
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

# Minimal stubs for optional dependencies not installed in the offline audit venv.
if "sanic" not in sys.modules:
    sanic_mod = types.ModuleType("sanic")
    sanic_log = types.ModuleType("sanic.log")
    sanic_log.logger = MagicMock()
    sanic_log.Colors = types.SimpleNamespace(BOLD="", BLUE="", END="")
    sanic_mod.log = sanic_log
    sys.modules["sanic"] = sanic_mod
    sys.modules["sanic.log"] = sanic_log
for mod_name in ("sanic_ext", "pydantic", "httpx", "jproperties", "packaging", "packaging.utils", "packaging.version"):
    if mod_name not in sys.modules:
        m = types.ModuleType(mod_name)
        if mod_name == "jproperties":
            m.Properties = MagicMock
        elif mod_name == "pydantic":
            m.BaseModel = object
            m.ConfigDict = lambda **kw: kw
            m.Field = lambda *a, **kw: None
            m.model_validator = lambda *a, **kw: (lambda fn: fn)
            m.field_validator = lambda *a, **kw: (lambda fn: fn)
        elif mod_name == "packaging.utils":
            m.canonicalize_name = lambda s: s.lower()
        elif mod_name == "packaging.version":
            m.Version = str
            m.InvalidVersion = ValueError
        sys.modules[mod_name] = m

from src.extensions.addons import AddonWorld, Pack
from src.extensions.manager import ExtensionManager


class _FakeRuntime:
    def __init__(self, server_dir: Path):
        self.server_dir = server_dir
        self.supports_plugins = False

    def version(self) -> str:
        return "1.21.0"


class ExtensionsPathAndStateSafetyTests(unittest.TestCase):
    def test_manager_state_rejects_non_dict_json_and_symlink_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            srv = root / "server"
            srv.mkdir()
            mgr = ExtensionManager([], _FakeRuntime(srv))

            for bad in ("[]", '"hello"', "42", "null", "true"):
                mgr.state_file.write_text(bad, encoding="utf-8")
                self.assertEqual(mgr._state(), {})

            real_dir = root / "real"
            real_dir.mkdir()
            (real_dir / mgr.state_file.name).write_text('{"ok": true}', encoding="utf-8")
            sym_dir = root / "sym"
            sym_dir.symlink_to(real_dir)
            mgr_sym = ExtensionManager([], _FakeRuntime(sym_dir))
            self.assertEqual(mgr_sym._state(), {})

    def test_addons_install_rejects_traversal_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            world_dir = root / "worlds" / "Bedrock level"
            world_dir.mkdir(parents=True)
            world = AddonWorld(root, level="Bedrock level")
            archive = root / "pack.zip"
            manifest = {
                "format_version": 2,
                "header": {"name": "Test", "uuid": "00000000-0000-0000-0000-000000000001", "version": [1, 0, 0]},
                "modules": [{"type": "resources", "uuid": "00000000-0000-0000-0000-000000000002", "version": [1, 0, 0]}],
            }
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("pack/manifest.json", json.dumps(manifest))
            with self.assertRaises(ValueError):
                world.install("../escape", "1.0.0", archive, "1.21.0")

    def test_addons_remove_unlinks_symlink_without_deleting_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            world_dir = root / "worlds" / "Bedrock level"
            world_dir.mkdir(parents=True)
            outside = root / "outside"
            outside.mkdir()
            marker = outside / "keep.txt"
            marker.write_text("safe", encoding="utf-8")
            link = world_dir / "resource_packs" / "demo"
            link.parent.mkdir(parents=True)
            link.symlink_to(outside)

            world = AddonWorld(root, level="Bedrock level")
            fake_pack = Pack(link, "resource", "u1", "demo", [1, 0, 0], None, {"name": "demo", "version": "1.0"})
            with patch.object(world, "managed", return_value=[fake_pack]), patch.object(world, "enabled", return_value=[]):
                world.remove("demo")

            self.assertFalse(link.is_symlink())
            self.assertTrue(marker.exists())


if __name__ == "__main__":
    unittest.main()
