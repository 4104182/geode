import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_maps_module():
    """Load src/routes/maps.py directly with lightweight stubs for optional runtime deps."""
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
        spec = importlib.util.spec_from_file_location('maps_route_update_guard', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class _FakeConflict(Exception):
    def __init__(self, message, status_code=409):
        super().__init__(message)
        self.status_code = status_code


class _FakeGeode:
    def __init__(self, updating: bool):
        self.updating = updating
        self.checked = False
        self.saved = []

    def ensure_not_updating(self):
        self.checked = True
        if self.updating:
            raise _FakeConflict('An update is in progress.', status_code=409)

    async def initiate_save(self, save_type: str):
        self.saved.append(save_type)


class MapsRouteUpdateGuardTest(unittest.TestCase):
    def setUp(self):
        self.maps = _load_maps_module()

    def test_rejects_map_render_while_updating(self):
        geode = _FakeGeode(updating=True)
        with self.assertRaises(_FakeConflict) as ctx:
            asyncio.run(self.maps.initiate_map_render(None, geode))
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertTrue(geode.checked)
        self.assertEqual(geode.saved, [])

    def test_allows_map_render_when_not_updating(self):
        geode = _FakeGeode(updating=False)
        resp = asyncio.run(self.maps.initiate_map_render(None, geode))
        self.assertEqual(resp['status'], 201)
        self.assertTrue(geode.checked)
        self.assertEqual(geode.saved, ['map_update'])


if __name__ == '__main__':
    unittest.main()
