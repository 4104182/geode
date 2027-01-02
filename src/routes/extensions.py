import sanic
from sanic import Blueprint
from sanic.exceptions import SanicException
from sanic_ext import openapi
from sanic_ext.extensions.openapi.definitions import Response

from src.geode import Geode
from src.models.extensions import ExtensionList

extensions_blueprint = Blueprint('extensions', '/extensions')


@extensions_blueprint.get('/')
@openapi.definition(
    response=[Response(ExtensionList.doc_schema(), status=200)],
    summary="Extensions: the managed ones from server.extensions, and the plugins and addons installed by hand",
    description="Managed extensions are installed, pinned and removed by Geode on each start, and updated through "
                "/updates. `load_problems` comes from the server's startup log, once it is complete (shortly after "
                "the server started). Unmanaged ones are listed and never changed."
)
async def list_extensions(request, geode: Geode):
    extensions = await geode.server.extensions.describe()
    if not isinstance(extensions, dict):
        raise SanicException('Invalid extensions payload.', status_code=500)

    problems = None
    if geode.server.running and geode.server.startup_log_complete():
        problems = await geode.server.extensions.load_problems(geode.server.startup_log)
    managed = []
    for extension in extensions.get('managed', []):
        active = extension.get('state') in ('installed', 'missing')
        load_problems = (
            problems.get(extension['name'], [])
            if problems is not None and active
            else None
        )
        managed.append({**extension, 'load_problems': load_problems})
    extensions = {**extensions, 'managed': managed}

    return sanic.json(ExtensionList(**extensions).model_dump())
