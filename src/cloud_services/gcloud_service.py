import os
from typing import Iterator

from google.cloud import storage

from .base import CloudService
from pathlib import Path, PurePosixPath, PureWindowsPath

from ..models.backups import Backup, BackupsList

os.environ.setdefault("GOOGLE_APPLICATION_CREDENTIALS", "../google-credentials.json")

def _validate_bucket_name(bucket_name: str) -> str:
    if not isinstance(bucket_name, str) or not bucket_name.strip() or "\x00" in bucket_name:
        raise ValueError(f"Invalid bucket name: {bucket_name!r}")
    return bucket_name.strip()


class GcloudService(CloudService):
    service = "gcloud"

    def upload_backup(self, bucket_name: str, backup_path: Path, cloud_dest_path: str):
        """
        Uploads the backup file specified in backup_path to the path specified in cloud_dest_path.

        :param bucket_name: The name of the bucket to upload to
        :param backup_path: The local path to the file to upload
        :param cloud_dest_path: The storage path to the file in the bucket
        """
        bucket_name = _validate_bucket_name(bucket_name)
        if (
            not isinstance(cloud_dest_path, str)
            or not cloud_dest_path.strip()
            or "\x00" in cloud_dest_path
            or cloud_dest_path.rstrip().endswith("/")
            or PurePosixPath(cloud_dest_path).is_absolute()
            or PureWindowsPath(cloud_dest_path).is_absolute()
            or PureWindowsPath(cloud_dest_path).drive
            or ".." in PurePosixPath(cloud_dest_path).parts
            or ".." in PureWindowsPath(cloud_dest_path).parts
        ):
            raise ValueError(f"Invalid cloud destination path: {cloud_dest_path!r}")
        if (
            not isinstance(backup_path, (str, Path))
            or not str(backup_path).strip()
            or "\x00" in str(backup_path)
        ):
            raise ValueError(f"Invalid backup source path: {backup_path!r}")
        if not Path(backup_path).is_file():
            raise FileNotFoundError(f"Backup file not found: {backup_path}")
        storage_client = storage.Client()
        bucket = storage_client.get_bucket(bucket_name)
        blob = bucket.blob(cloud_dest_path)

        blob.upload_from_filename(backup_path, if_generation_match=0)

    def download_backup(self, bucket_name: str, local_dest_path: Path, cloud_backup_name: str):
        """
        Downloads the backup file from Google Cloud, specified by cloud_backup_name to the local_dest_path.

        :param bucket_name: The name of the bucket to download from
        :param local_dest_path: The local path to the file to download
        :param cloud_backup_name: The storage path to the file in the bucket
        """
        bucket_name = _validate_bucket_name(bucket_name)
        if (
            not isinstance(local_dest_path, (str, Path))
            or not str(local_dest_path).strip()
            or "\x00" in str(local_dest_path)
        ):
            raise ValueError(f"Invalid local destination path: {local_dest_path!r}")
        if (
            not isinstance(cloud_backup_name, str)
            or not cloud_backup_name.strip()
            or "\x00" in cloud_backup_name
            or cloud_backup_name.rstrip().endswith("/")
            or PurePosixPath(cloud_backup_name).is_absolute()
            or PureWindowsPath(cloud_backup_name).is_absolute()
            or PureWindowsPath(cloud_backup_name).drive
            or ".." in PurePosixPath(cloud_backup_name).parts
            or ".." in PureWindowsPath(cloud_backup_name).parts
        ):
            raise ValueError(f"Invalid cloud backup name: {cloud_backup_name!r}")
        storage_client = storage.Client()
        bucket = storage_client.get_bucket(bucket_name)
        blob = bucket.blob(cloud_backup_name)
        blob.download_to_filename(local_dest_path)

    def list_backups(self, bucket_name: str, glob_filter: str = '**/**/*.zip') -> BackupsList:
        """
        Returns a list of blobs in the bucket that match the glob filter

        :param bucket_name: The name of the bucket to upload to
        :param glob_filter: The glob filter to apply to the list of blobs
        """
        bucket_name = _validate_bucket_name(bucket_name)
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
        storage_client = storage.Client()
        bucket = storage_client.get_bucket(bucket_name)
        blobs: Iterator[storage.Blob] = bucket.list_blobs(match_glob=glob_filter)

        backups = []
        for blob in blobs:
            if not blob.name or not blob.name.strip() or blob.name.rstrip().endswith('/'):
                continue
            normalized = blob.name.strip().lstrip('/')
            backups.append(Backup(
                name=normalized.rsplit('/')[-1],
                timestamp=blob.time_created,
                size_bytes=blob.size,
                type=(normalized.split('/', 1)[0].strip() if '/' in normalized else '') or 'unknown',
                full_path=blob.name,
            ))
        return BackupsList(root=backups)
