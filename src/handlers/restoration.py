import asyncio
import shutil
import tempfile
import zipfile
from pathlib import Path

from sanic.log import logger

from src.cloud_services.base import get_cloud_service
from src.handlers.config import ConfigHandler
from src.utils.safety import resolve_within, safe_extract_zip

class RestorationHandler:
    def __init__(self, backup_name: str):
        self.server_path = Path('../server/')
        self.world_path = Path('../server/worlds/')
        self.backup_path = Path('../server/backups/')
        self.backup_path.mkdir(parents=True, exist_ok=True)

        self.backup_name = backup_name

        self.config = ConfigHandler()
        self.bucket_name = self.config['backup']['bucket_name']

        self.cloud_service = get_cloud_service()

    def __unzip_backup(self, dst: Path):
        self.cloud_service.download_backup(self.bucket_name, dst / 'download.zip', self.backup_name)

        with zipfile.ZipFile(dst / 'download.zip', 'r') as zip_ref:
            safe_extract_zip(zip_ref, dst / 'restoration')

    def __copy_files(self, src: Path):
        restoration_root = src / 'restoration'
        server_root = self.server_path.resolve()

        def _ignore_symlinks(directory: str, names: list[str]) -> set[str]:
            dir_path = Path(directory)
            return {name for name in names if (dir_path / name).is_symlink()}

        for file in restoration_root.iterdir():
            if file.is_symlink():
                logger.warning(f'Skipping symlink during restoration: {file}')
                continue

            rel = file.relative_to(restoration_root)
            raw_target = self.server_path / rel
            if raw_target.is_symlink():
                logger.debug(f'Removing symlink {raw_target}')
                raw_target.unlink()
            server_path_file = resolve_within(server_root, rel)

            logger.debug(f'Removing {server_path_file}')
            if server_path_file.is_dir():
                shutil.rmtree(server_path_file, ignore_errors=True)
            else:
                server_path_file.unlink(missing_ok=True)

            logger.debug(f'Copying {file} to {server_path_file}')
            if file.is_dir():
                shutil.copytree(file, server_path_file, ignore=_ignore_symlinks)
            else:
                shutil.copy2(file, server_path_file, follow_symlinks=False)

    async def restore_backup(self):
        with tempfile.TemporaryDirectory(dir=self.backup_path) as temp_dir:
            temp_dir_path = Path(temp_dir)

            await asyncio.to_thread(self.__unzip_backup, temp_dir_path)
            await asyncio.to_thread(self.__copy_files, temp_dir_path)