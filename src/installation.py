import os
import shutil
import tarfile
import tempfile
from pathlib import Path

import httpx
from sanic.log import logger, Colors

UNMINED_DIR = Path('../unmined/')


def copy_if_not_exists(src, dst):
    if not os.path.exists(dst):
        shutil.copy2(src, dst)


def _parse_filesize_mb(header: str | None) -> float:
    if not header:
        return 0.0
    try:
        return round(int(header) / 1000 / 1000, 1)
    except ValueError:
        return 0.0


def _safe_extract_archive(archive_path: str, extraction_dir: Path) -> Path:
    dest_root = extraction_dir.resolve()
    with tarfile.open(archive_path, 'r:gz') as tar_file:
        names = tar_file.getnames()
        if not names:
            raise ValueError('Downloaded Unmined archive is empty')

        first_path = Path(names[0])
        if first_path.is_absolute() or not first_path.parts or first_path.parts[0] in ('', '.', '..'):
            raise ValueError(f'Unsafe archive root path: {names[0]!r}')

        root_dir = (dest_root / first_path.parts[0]).resolve()
        if root_dir == dest_root or not root_dir.is_relative_to(dest_root):
            raise ValueError(f'Archive root escapes extraction directory: {names[0]!r}')

        tar_file.extractall(dest_root, filter='data')

    if not root_dir.is_dir():
        raise ValueError(f'Expected directory at archive root: {root_dir.name!r}')
    return root_dir


async def ensure_unmined():
    if (UNMINED_DIR / 'unmined-cli').exists():
        logger.debug('Unmined CLI already installed')
        return

    async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, read=120.0)) as client:
        await install_unmined(client, UNMINED_DIR)


async def install_unmined(client: httpx.AsyncClient, unmined_dir: Path, extraction_dir: Path = Path('../')):
    data_url = "https://unmined.net/download/unmined-cli-linux-x64-dev/"
    extraction_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(dir=extraction_dir) as file:
        logger.debug(f'Installing Unmined CLI...')

        async with client.stream('GET', data_url, headers={'User-Agent': 'Geode/1.0 (Minecraft)'}) as response:
            response.raise_for_status()
            size_in_MB = f'{Colors.GREY}{_parse_filesize_mb(response.headers.get("x-dlm-filesize"))}MB{Colors.END}'
            logger.info(f'{Colors.BOLD}{Colors.BLUE}Downloading Unmined CLI...{Colors.END} | {size_in_MB}')

            async for chunk in response.aiter_bytes(1024):
                file.write(chunk)

        file.flush()

        root_dir = _safe_extract_archive(file.name, extraction_dir)
        try:
            shutil.copytree(root_dir, unmined_dir, dirs_exist_ok=True, copy_function=copy_if_not_exists)
        finally:
            shutil.rmtree(root_dir, ignore_errors=True)

        logger.info(f'{Colors.BOLD}{Colors.CYAN}Unmined CLI Installed!{Colors.END} | {size_in_MB}')
