import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _load_maps_module():
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    class _DummyBlueprint:
        def __init__(self, *args, **kwargs):
            pass

        def static(self, *args, **kwargs):
            pass

        def get(self, *args, **kwargs):
            return lambda fn: fn

        def post(self, *args, **kwargs):
            return lambda fn: fn

    async def _fake_file(path, mime_type=None):
        return {'status': 200, 'path': path, 'mime_type': mime_type}

    ensure(
        'sanic',
        Blueprint=_DummyBlueprint,
        Request=object,
        empty=lambda status=200: {'status': status},
        text=lambda body: {'status': 200, 'body': body},
        file=_fake_file,
    )
    ensure(
        'sanic_ext',
        openapi=types.SimpleNamespace(definition=lambda **k: (lambda fn: fn)),
    )
    ensure('sanic_ext.extensions')
    ensure('sanic_ext.extensions.openapi')
    ensure(
        'sanic_ext.extensions.openapi.definitions',
        Response=lambda *a, **k: None,
    )
    ensure('src.geode', Geode=object)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'maps.py'
        spec = importlib.util.spec_from_file_location('maps_padded_name_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class MapsLayerPaddedNameTest(unittest.TestCase):
    def setUp(self):
        self.maps = _load_maps_module()

    def test_rejects_whitespace_padded_layer_names_before_resolve(self):
        for bad_layer in (' overworld', 'overworld ', ' overworld ', '\toverworld', 'overworld\n'):
            with self.subTest(layer=bad_layer):
                with patch.object(self.maps, 'resolve_within') as spy:
                    resp = asyncio.run(self.maps.get_map(None, bad_layer, 6, 0, 0))
                    self.assertEqual(resp['status'], 404)
                    spy.assert_not_called()


if __name__ == '__main__':
    unittest.main()
