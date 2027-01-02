import os
import stat
import tempfile
import zipfile
from pathlib import Path

import httpx
from packaging.version import Version
from sanic.log import logger, Colors

from src.models.settings import BdsSettings
from src.runtimes.base import ServerRuntime, SERVER_DIR
from src.utils.safety import resolve_within

VERSIONS_URL = "https://raw.githubusercontent.com/Bedrock-OSS/BDS-Versions/main/versions.json"
DATA_URL = "https://raw.githubusercontent.com/Bedrock-OSS/BDS-Versions/main/linux/{version}.json"
KEEP_FILES = ["allowlist.json", "permissions.json", "server.properties", "config/default/permissions.json"]


class BdsRuntime(ServerRuntime):
    """
    Plain Bedrock Dedicated Server, downloaded from Mojang using the Bedrock-OSS version list.
    Rollback reinstalls the previous version, so it needs no snapshot.
    """
    name = 'bds'

    def __init__(self, settings: BdsSettings = BdsSettings(), server_dir: Path = SERVER_DIR):
        super().__init__(server_dir)
        self.settings = settings

    @property
    def version_file(self) -> Path:
        return self.server_dir / 'version.geode'

    def is_installed(self) -> bool:
        return (self.server_dir / 'bedrock_server').exists()

    def version(self) -> str | None:
        if not self.version_file.exists() or self.version_file.is_symlink():
            return None
        with self.version_file.open(encoding='utf-8') as _fh:
            raw = _fh.read(257)
        return raw.strip() if len(raw) <= 256 else None

    def command(self) -> list[str]:
        return ['./bedrock_server']

    def message(self, raw: str) -> str:
        return '] '.join(raw.split('] ')[1:]) if raw.split('] ')[1:] else raw

    async def installed_versions(self) -> dict[str, str | None]:
        return {'minecraft': self.version() if self.is_installed() else None}

    def pinned_versions(self) -> dict[str, str]:
        return {'minecraft': self.settings.version} if self.settings.version else {}

    @staticmethod
    async def latest_version() -> str:
        async with httpx.AsyncClient() as client:
            latest = await client.get(VERSIONS_URL)
            latest.raise_for_status()
            return latest.json()['linux']['stable']

    async def available_update(self) -> dict[str, str] | None:
        installed = (await self.installed_versions())['minecraft']
        if self.settings.version or installed is None:
            return None

        latest = await self.latest_version()
        return {'minecraft': latest} if Version(latest) > Version(installed) else None

    async def install_versions(self, versions: dict[str, str]) -> None:
        await self.install(versions['minecraft'])

    async def prepare(self) -> None:
        self.server_dir.mkdir(parents=True, exist_ok=True)
        installed = (await self.installed_versions())['minecraft']
        pinned = self.settings.version

        if pinned and installed != pinned:
            if installed and Version(pinned) < Version(installed):
                raise RuntimeError(
                    f'server.bds.version pins BDS {pinned}, older than the installed {installed}. A world opened by '
                    f'{installed} may not load on {pinned}, so Geode will not downgrade it. Pin {installed} or newer; '
                    f'to go back to {pinned}, restore a backup taken on {pinned} and delete server/version.geode.')
            await self.install(pinned)

        elif not self.is_installed():
            await self.install(await self.latest_version())

    async def install(self, version: str):
        self.server_dir.mkdir(parents=True, exist_ok=True)

        server_dir_resolved = self.server_dir.resolve()
        async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, read=60.0)) as client:
            response = await client.get(DATA_URL.format(version=version))
            response.raise_for_status()
            server_data = response.json()

            with tempfile.TemporaryFile(dir=self.server_dir) as file:
                logger.debug(f'Found link: {server_data["download_url"]}')

                async with client.stream('GET', server_data['download_url'], headers={'User-Agent': 'Geode/1.0 (Minecraft)'}) as download:
                    download.raise_for_status()
                    size_in_MB = f'{Colors.GREY}{round(server_data["size_in_bytes"]/1000/1000, 1)}MB{Colors.END}'
                    logger.info(f'{Colors.BOLD}{Colors.BLUE}Downloading Bedrock Server {version}...{Colors.END} | {size_in_MB}')

                    async for chunk in download.aiter_bytes(1024):
                        file.write(chunk)

                with zipfile.ZipFile(file) as zip_file:
                    logger.info(f'{Colors.BOLD}{Colors.BLUE}Installing Bedrock Server {version}...{Colors.END}')

                    for item in zip_file.infolist():
                        mode = item.external_attr >> 16
                        if stat.S_ISLNK(mode):
                            raise ValueError(f'Symlink entry is not allowed in archive: {item.filename}')
                        target = resolve_within(server_dir_resolved, item.filename)
                        if target == server_dir_resolved:
                            continue
                        if item.filename in KEEP_FILES and target.exists():
                            logger.debug(f'Skipping {Colors.BOLD}{item.filename}{Colors.END}')
                        else:
                            zip_file.extract(item, path=server_dir_resolved)

                for i in self.server_dir.iterdir():
                    os.chmod(i, 0o755)

        self.version_file.write_text(version)
        logger.info(f'{Colors.BOLD}{Colors.CYAN}Server Version {version} Installed!{Colors.END}')
