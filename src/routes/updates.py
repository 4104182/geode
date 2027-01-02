import asyncio
from dataclasses import asdict, is_dataclass

import sanic
from sanic import Blueprint
from sanic.exceptions import SanicException
from sanic_ext import openapi
from sanic_ext.extensions.openapi.definitions import Response

from src.geode import Geode
from src.models.updates import UpdateStatus

updates_blueprint = Blueprint('updates', '/updates')
_active_update_task: asyncio.Task | None = None


@updates_blueprint.get('/')
@openapi.definition(
    response=[Response(UpdateStatus.doc_schema(), status=200)],
    summary="Installed, available and pinned versions, and the last update's result"
)
async def update_status(request, geode: Geode):
    status = await geode.updates.status()
    if not isinstance(status, dict):
        raise SanicException('Invalid update status payload.', status_code=500)
    last_result = status.get('last_result')
    if is_dataclass(last_result) and not isinstance(last_result, type):
        status = {**status, 'last_result': asdict(last_result)}

    return sanic.json(UpdateStatus(**status).model_dump(), default=str)


@updates_blueprint.post('/apply')
@openapi.definition(
    response=[
        Response(status=202, description="Update started; follow it with GET /updates"),
        Response(status=409, description="An update is already in progress"),
    ],
    summary="Apply the available update: back up, install, start, and roll back if the server does not start"
)
async def apply_update(request, geode: Geode):
    global _active_update_task
    if geode.updates.in_progress or (_active_update_task is not None and not _active_update_task.done()):
        raise SanicException('An update is already in progress', status_code=409)

    task = asyncio.create_task(geode.updates.apply(), name='Server Update')
    _active_update_task = task

    def _clear_task(done_task: asyncio.Task):
        global _active_update_task
        if _active_update_task is done_task:
            _active_update_task = None
        if not done_task.cancelled():
            done_task.exception()

    task.add_done_callback(_clear_task)

    return sanic.empty(status=202)
