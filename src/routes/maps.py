import math
from pathlib import Path

import sanic
from sanic import Blueprint, Request
from sanic_ext import openapi
from sanic_ext.extensions.openapi.definitions import Response

from src.geode import Geode
from src.utils.safety import resolve_within

maps_blueprint = Blueprint('maps', '/maps')

# For serving the default Unmined Web HTML, if wanted
maps_blueprint.static("/webpage/", "../unmined/", index="index.html", name="webpage")

@maps_blueprint.get("/webpage")
@openapi.definition(
    summary="Default Unmined Web UI",
    description="Serves the default Unmined generated HTML (and related static assets).",
    response=[
        Response(
            status=200,
            content={"text/html": {"schema": {"type": "string"}}},
            description="Unmined Web HTML"
        ),
        Response(status=404, description="Not found")
    ]
)
async def webpage_placeholder(_):
    # This is just so OpenAPI sees it — Sanic's static handler will actually serve the content
    return sanic.text("This route is served statically, see ../unmined/")


@maps_blueprint.get('/<layer:str>/<zoomlevel:int>/<x:int>/<z:int>')
@openapi.definition(
    response=[
        Response(
            content={"image/png": {"schema": {"type": "string", "format": "binary"}}},
            status=200,
            description="Map Tile"
        ),
        Response(status=404, description="Not found"),
    ]
)
async def get_map(request: Request, layer: str, zoomlevel: int, x: int, z: int):
    if not isinstance(layer, str) or not layer.strip() or layer != layer.strip() or '/' in layer or '\\' in layer or any(ord(c) < 32 or ord(c) == 127 for c in layer) or layer in ('.', '..'):
        return sanic.empty(404)

    regionx = math.floor(x // 10)
    regionz = math.floor(z // 10)

    zoomlevel -= 6

    try:
        tile_path = resolve_within(
            Path('../unmined'),
            f'{layer}/tiles/zoom.{zoomlevel}/{regionx}/{regionz}/tile.{x}.{z}.png',
        )
    except ValueError:
        return sanic.empty(404)

    if tile_path.is_file():
        return await sanic.file(str(tile_path), mime_type='image/png')

    return sanic.empty(404)

@maps_blueprint.post('/')
@openapi.definition(
    response=Response(status=201, description="Map Render Initiated"),
    summary="Initiate a map render"
)
async def initiate_map_render(request, geode: Geode):
    geode.ensure_not_updating()
    await geode.initiate_save('map_update')

    return sanic.empty(status=201)
