from pathlib import PurePosixPath, PureWindowsPath

import sanic
from sanic import Blueprint
from sanic.exceptions import SanicException

from sanic_ext import validate, openapi
from sanic_ext.extensions.openapi.definitions import RequestBody, Response

from src.cloud_services.base import get_cloud_service
from src.geode import Geode
from src.handlers.config import ConfigHandler
from src.models.backups import BackupsList, RestoreBackup

backups_blueprint = Blueprint('backups', '/backups')

@backups_blueprint.get('/')
@openapi.definition(response=[
    Response(BackupsList.doc_schema(), status=200)
])
async def list_backups(request, geode: Geode):
    backup_cfg = ConfigHandler().get('backup')
    bucket_name = backup_cfg.get('bucket_name') if isinstance(backup_cfg, dict) else None
    if not isinstance(bucket_name, str) or not bucket_name.strip():
        raise SanicException('Backup bucket_name is not configured.', status_code=503)
    backups = get_cloud_service().list_backups(bucket_name.strip())

    return sanic.json(backups.model_dump(), default=str)

@backups_blueprint.post('/')
@openapi.definition(
    response=Response(status=201, description="Backup Initiated"),
    summary="Initiate a backup"
)
async def initiate_backup(request, geode: Geode):
    geode.ensure_not_updating()
    await geode.initiate_save('backup')

    return sanic.empty(status=201)

@backups_blueprint.post('/restore')
@openapi.definition(
    body=RequestBody(RestoreBackup, required=True),
    response=Response(status=201, description="Backup Restored"),
    summary="Restore a backup"
)
@validate(json=RestoreBackup)
async def restore_backup(request, geode: Geode, body: RestoreBackup):
    geode.ensure_not_updating()
    if not isinstance(body.full_path, str) or not body.full_path.strip() or '\x00' in body.full_path:
        raise SanicException('Backup full_path must be a non-empty string.', status_code=400)
    full_path = body.full_path.strip()
    posix_path = PurePosixPath(full_path)
    win_path = PureWindowsPath(full_path)
    if (
        posix_path.is_absolute()
        or win_path.is_absolute()
        or win_path.drive
        or '..' in posix_path.parts
        or '..' in win_path.parts
    ):
        raise SanicException('Backup full_path must be a relative path without parent traversal.', status_code=400)
    await geode.restore_backup(full_path)

    return sanic.empty(status=201)
