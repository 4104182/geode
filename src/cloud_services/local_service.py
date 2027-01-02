import os.path
import shutil
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

from .base import CloudService
from ..models.backups import Backup, BackupsList
from ..utils.safety import resolve_within


def _resolve_backup_path(raw_path: str) -> Path:
    """Confine local backup paths strictly within `../server/backups`."""
    if not isinstance(raw_path, str) or not raw_path.strip() or "\x00" in raw_path:
        raise ValueError("Invalid backup path")
    if PurePosixPath(raw_path).is_absolute() or PureWindowsPath(raw_path).is_absolute() or PureWindowsPath(raw_path).drive:
        raise ValueError(f"Absolute backup path is not allowed: {raw_path}")

    backup_root = Path("../server/backups").resolve()
    prefix = "../server/backups/"
    if raw_path.startswith(prefix):
        resolved = resolve_within(backup_root, raw_path[len(prefix):])
        if resolved == backup_root:
            raise ValueError(f"Backup path must reference a file inside backups directory: {raw_path}")
        return resolved
    candidate = Path(raw_path).resolve()
    if candidate.is_relative_to(backup_root) and candidate != backup_root:
        return candidate

    resolved = resolve_within(backup_root, raw_path)
    if resolved == backup_root:
        raise ValueError(f"Backup path must reference a file inside backups directory: {raw_path}")
    return resolved


class LocalService(CloudService):
    service = "local"

    def upload_backup(self, bucket_name: str, backup_path: Path, cloud_dest_path: str):
        """
        Uploads the backup file specified in backup_path to the path specified in cloud_dest_path.

        :param bucket_name: Not used for Local Backup
        :param backup_path: The local path to the file to upload
        :param cloud_dest_path: The storage path to the file in the bucket
        """
        if (
            not isinstance(backup_path, (str, Path))
            or not str(backup_path).strip()
            or "\x00" in str(backup_path)
        ):
            raise ValueError(f"Invalid backup source path: {backup_path!r}")
        dest_path = _resolve_backup_path(cloud_dest_path)
        if not Path(backup_path).is_file():
            raise FileNotFoundError(f"Backup file not found: {backup_path}")
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(backup_path, dest_path)

    def download_backup(self, bucket_name: str, local_dest_path: Path, cloud_backup_name: str):
        """
        Downloads the backup file from the path specified in cloud_backup_name to the local_dest_path.

        :param bucket_name: Not used for Local Backup
        :param local_dest_path: The local path to the file to download
        :param cloud_backup_name: The storage path to the file in the bucket
        """
        if (
            not isinstance(local_dest_path, (str, Path))
            or not str(local_dest_path).strip()
            or "\x00" in str(local_dest_path)
        ):
            raise ValueError(f"Invalid local destination path: {local_dest_path!r}")
        src_path = _resolve_backup_path(cloud_backup_name)
        if not src_path.is_file():
            raise FileNotFoundError(f"Backup file not found: {cloud_backup_name}")
        dest_path = Path(local_dest_path)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src_path, dest_path)

    def list_backups(self, bucket_name: str, glob_filter: str = '**/**/*.zip') -> BackupsList:
        if (
            not isinstance(glob_filter, str)
            or not glob_filter.strip()
            or "\x00" in glob_filter
            or PurePosixPath(glob_filter).is_absolute()
            or PureWindowsPath(glob_filter).is_absolute()
            or PureWindowsPath(glob_filter).drive
            or ".." in PurePosixPath(glob_filter).parts
            or ".." in PureWindowsPath(glob_filter).parts
        ):
            raise ValueError(f"Invalid glob filter: {glob_filter!r}")
        backup_path = Path('../server/backups')
        backup_root = backup_path.resolve()
        backups = []

        for i in list(backup_path.glob(glob_filter)):
            try:
                if i.is_symlink() or not i.is_file():
                    continue
                resolved = i.resolve()
                if not resolved.is_relative_to(backup_root):
                    continue
                st = os.stat(i)
            except FileNotFoundError:
                continue
            rel_parts = resolved.relative_to(backup_root).parts
            backups.append(Backup(
                name=i.name,
                type=rel_parts[0] if len(rel_parts) > 1 else 'unknown',
                full_path=str(i),
                timestamp=datetime.fromtimestamp(st.st_ctime),
                size_bytes=st.st_size,
            )
        )

        return BackupsList(root=backups)
