import os
import stat
import yaml
from pathlib import Path
from collections import UserDict


def _open_regular_text(path: Path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise OSError(f"Refusing to read non-regular config file: {path}")
        return os.fdopen(fd, "r", encoding="utf-8")
    except Exception:
        os.close(fd)
        raise


class ConfigHandler(UserDict):
    def __init__(self):
        super().__init__()
        self.path = Path('./config.yml')
        self.default_path = Path('./config.default.yml')
        self._load_config()

    def _load_config(self):
        config_file = self.path if self.path.exists() else self.default_path
        if config_file.is_symlink():
            raise OSError(f"Refusing to read symlink config file: {config_file}")
        with _open_regular_text(config_file) as file:
            loaded = yaml.safe_load(file)
        if loaded is None:
            self.data = {}
        elif isinstance(loaded, dict):
            self.data = loaded
        else:
            raise ValueError(f'Config file {config_file} must contain a YAML mapping, got {type(loaded).__name__}')
