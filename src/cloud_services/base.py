import os
import importlib
from abc import ABC, abstractmethod
from pathlib import Path

from src.models.backups import BackupsList


class CloudService(ABC):
    service: str

    @abstractmethod
    def upload_backup(self, bucket_name: str, backup_path: Path, cloud_dest_path: str):
        pass

    @abstractmethod
    def download_backup(self, bucket_name: str, local_dest_path: Path, cloud_backup_name: str):
        pass

    @abstractmethod
    def list_backups(self, bucket_name: str, glob_filter: str = '*') -> BackupsList:
        pass


SUPPORTED_CLOUD_SERVICES = {
    "local": ("src.cloud_services.local_service", "LocalService"),
    "gcloud": ("src.cloud_services.gcloud_service", "GcloudService"),
}


def get_cloud_service() -> CloudService:
    provider = os.environ.get("CLOUD_SERVICE", "local").strip().lower()  # default local
    target = SUPPORTED_CLOUD_SERVICES.get(provider)
    if target is None:
        raise ValueError(f"Unsupported CLOUD_SERVICE provider: {provider!r}")
    module_name, class_name = target

    module = importlib.import_module(module_name)
    cloud_service_class = getattr(module, class_name)
    return cloud_service_class()

