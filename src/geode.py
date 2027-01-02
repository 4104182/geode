import asyncio
from datetime import datetime, timedelta
from pathlib import PurePosixPath, PureWindowsPath

from typing_extensions import Literal

from src.handlers.loop import LoopHandler
from src.handlers.restoration import RestorationHandler
from src.models.messages import DiscordMessage, Message
from src.server import BedrockServer
from src.updates import UpdateManager
from src.handlers.config import ConfigHandler

from sanic.exceptions import SanicException
from sanic.log import logger, Colors

EMPTY_CHECK_INTERVAL = 300  # seconds between checks for an empty server
EMPTY_UPDATE_AFTER = timedelta(minutes=20)  # how long the server must be empty before updating


class Geode:
    config: ConfigHandler = ConfigHandler()
    looper: LoopHandler = LoopHandler()
    server: BedrockServer

    def __init__(self, server: BedrockServer | None = None):
        self.version = 'v1.0'
        self.start_time = datetime.now()

        logger.info(f'Running Geode {Colors.PURPLE}{self.version}{Colors.END}')
        self.server = server if server is not None else BedrockServer()
        self.empty_since: datetime | None = None
        self.updates = UpdateManager(self)
        self._looper_task = asyncio.create_task(self.looper.start_looper(self), name='Looper')

        updates_cfg = self.config.get('updates')
        if isinstance(updates_cfg, dict) and updates_cfg.get('auto_update_if_empty', False):
            self.looper.add_loop(Geode.update_if_empty_loop, 'Update If Empty Loop', EMPTY_CHECK_INTERVAL, 120)

    async def schedule_message(self, message: Message):
        if not isinstance(message.content, str) or not message.content.strip():
            raise ValueError('message content must be a non-empty string')
        if message.type not in ('message', 'announcement'):
            raise ValueError(f'Invalid message type: {message.type!r}')
        async def send(geode: Geode):
            geode.server.emit(f'broadcast.{message.type}', message.content)

        message_id = f"{message.content[:40].strip()}... ({message.interval_seconds} seconds) ({message.repetitions} reps)"
        self.looper.add_loop(send, f'Message {message_id}', message.interval_seconds, repetitions=message.repetitions)

    async def relay_discord_message(self, message: DiscordMessage):
        if not isinstance(message.content, str) or not message.content.strip():
            raise ValueError('message content must be a non-empty string')
        if (
            not isinstance(message.sender, str)
            or not message.sender.strip()
            or '\n' in message.sender
            or '\r' in message.sender
            or '\x00' in message.sender
        ):
            raise ValueError('message sender must be a non-empty single-line string')
        if self.server.running:
            self.server.emit(f'broadcast.discord', sender=message.sender, content=message.content)

    async def restart_server(self):
        await self.server.stop()

        while self.server.status != 'stopped':
            await asyncio.sleep(1)

        await self.server.start()

    def ensure_not_updating(self):
        """
        For API actions that would interfere with an update (start, stop, restart, backup, restore).
        """
        if self.updates.in_progress:
            raise SanicException('An update is in progress. Try again when it has finished (GET /updates).', status_code=409)

    async def start_server(self):
        """
        Start the server when Geode starts. With updates.auto_update_on_start, a pending update is applied first,
        through the update flow (backup first, roll back on failure). A server that cannot start is logged, not
        raised, so the API stays up to diagnose it.
        """
        updates_cfg = self.config.get('updates')
        if not isinstance(updates_cfg, dict) or updates_cfg.get('auto_update_on_start', True):
            try:
                if await self.updates.available_update():
                    await self.updates.apply()
            except Exception as e:
                logger.error(f'Could not check for or apply updates on start: {e}')

        if self.server.running:
            return

        try:
            await self.server.start()
        except Exception as e:
            logger.error(f'Could not start the server: {e}')

    async def update_if_empty_loop(self):
        """
        Applies an available update once nobody has been online for EMPTY_UPDATE_AFTER.
        """
        if self.server.status != 'started':
            self.empty_since = None
            return

        if await self.server.online_players():
            self.empty_since = None
            return

        now = datetime.now()
        if self.empty_since is None:
            self.empty_since = now
            return

        if now - self.empty_since < EMPTY_UPDATE_AFTER:
            return

        update = await self.updates.available_update()
        if update and not self.updates.in_progress:
            logger.info(f'Server has been empty since {self.empty_since:%H:%M}. Updating {Colors.YELLOW}{update}{Colors.END}')
            self.empty_since = None
            await self.updates.apply()

    async def initiate_save(self, save_type: Literal['backup', 'map_update']):
        if save_type not in ('backup', 'map_update'):
            raise ValueError(f'Invalid save_type: {save_type!r}')
        if self.server.status != 'started':
            raise Exception(f'Server cannot launch a {save_type}. Current state: {self.server.status}. Expected: started')

        # Set the status first: the backup parsers only run while it is backup or map_update
        previous_status = self.server.status
        self.server.status = save_type
        try:
            await self.server.send_command('save hold')
        except BaseException:
            self.server.status = previous_status
            raise

    async def restore_backup(self, backup_path: str):
        if not isinstance(backup_path, str) or not backup_path.strip() or '\x00' in backup_path:
            raise ValueError('backup_path must be a non-empty string')
        backup_path = backup_path.strip()
        posix_path = PurePosixPath(backup_path)
        win_path = PureWindowsPath(backup_path)
        if (
            posix_path.is_absolute()
            or win_path.is_absolute()
            or win_path.drive
            or '..' in posix_path.parts
            or '..' in win_path.parts
        ):
            raise ValueError('backup_path must be a relative path without parent traversal')
        logger.info(f'Restoring backup {Colors.YELLOW}{backup_path}{Colors.END}')
        logger.info('Backing up current save...')
        await self.initiate_save('backup')

        while self.server.status != 'started':
            await asyncio.sleep(1)

        logger.info('Backup complete. Stopping server...')
        await self.server.stop()

        while self.server.status != 'stopped':
            await asyncio.sleep(1)

        logger.info('Downloading and applying the restored backup...')
        restoration_handler = RestorationHandler(backup_path)
        await restoration_handler.restore_backup()

        logger.info('Backup restoration complete.')
        await self.server.start()

    @looper.loop('Backup Loop', 3600, 60)
    async def backup_loop(self):
        await self.initiate_save('backup')

    # Temporary change - map Updates to happen every 2.5 hours
    @looper.loop('Map Render Loop', 3600*2.5)
    async def map_render_loop(self):
        await self.initiate_save('map_update')
