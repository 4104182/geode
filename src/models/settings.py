import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator


class BdsSettings(BaseModel):
    model_config = ConfigDict(extra='forbid')

    # Pin. None follows the latest stable BDS through Geode's update flow; a version holds it on purpose.
    version: str | None = None


class EndstoneSettings(BaseModel):
    model_config = ConfigDict(extra='forbid')

    # Pin. None follows the latest Endstone release through Geode's update flow; a version holds it on purpose.
    # Endstone installs the BDS version it supports.
    version: str | None = None
    path: str = '/endstone'  # Holds the Endstone virtual environment, apart from Geode's and from server/


class PypiSource(BaseModel):
    model_config = ConfigDict(extra='forbid')

    pypi: str  # Package name, e.g. endstone-endweave

    @field_validator('pypi')
    @classmethod
    def check_pypi(cls, value: str) -> str:
        if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?', value):
            raise ValueError(f'Invalid PyPI package name: {value!r}')
        return value


class GithubSource(BaseModel):
    model_config = ConfigDict(extra='forbid')

    github: str  # owner/repo
    asset: str  # File name pattern of the release asset, e.g. "*manylinux*.whl" or "amethyst-v*.zip"

    @field_validator('github')
    @classmethod
    def check_repo(cls, value: str) -> str:
        if not re.fullmatch(r'[\w.-]+/[\w.-]+', value):
            raise ValueError(f'github must be owner/repo, not {value!r}')
        owner, repo = value.split('/', 1)
        if owner in {'.', '..'} or repo in {'.', '..'}:
            raise ValueError(f'github must be owner/repo, not {value!r}')
        return value

    @field_validator('asset')
    @classmethod
    def check_asset(cls, value: str) -> str:
        if not value or not value.strip() or value.strip() in {'.', '..'} or '/' in value or '\\' in value or '\x00' in value:
            raise ValueError(f'Invalid GitHub asset pattern: {value!r}')
        return value


class LoadCheck(BaseModel):
    """Log patterns (regular expressions) that tell whether an extension loaded, beyond Geode's own checks."""
    model_config = ConfigDict(extra='forbid')

    expect: str | None = None  # A line that must appear, e.g. "\\[Amethyst\\] Loaded"
    errors: str | None = None  # Lines that mean it failed, e.g. "\\[Amethyst\\] Error loading"

    @field_validator('expect', 'errors')
    @classmethod
    def check_pattern(cls, value: str | None) -> str | None:
        if value is not None:
            if not value.strip():
                raise ValueError(f'{value!r} is not a valid regular expression: pattern must not be blank')
            try:
                re.compile(value)
            except re.error as e:
                raise ValueError(f'{value!r} is not a valid regular expression: {e}')
        return value


RESERVED_NAMES = {'minecraft', 'endstone', 'bds'}  # Version-set keys of the runtimes


class ExtensionSettings(BaseModel):
    """
    One managed extension: an Endstone plugin (installed into Endstone's environment) or an addon (behaviour and
    resource packs, installed into the world and enabled in its world_*_packs.json).
    """
    model_config = ConfigDict(extra='forbid')

    name: str  # Geode's name for it; the key in GET /updates
    kind: Literal['plugin', 'addon']
    source: PypiSource | GithubSource
    version: str | None = None  # Pin. None follows the latest release through the update flow
    enabled: bool = True  # false removes it on the next start
    strict: bool = False  # A failed load after an update rolls the update back, instead of only being reported
    load_check: LoadCheck | None = None  # Extra log patterns for the load check after a start

    @field_validator('name')
    @classmethod
    def check_name(cls, value: str) -> str:
        if not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', value):
            raise ValueError(f'Extension names are lowercase letters, digits, - and _, not {value!r}')
        if value in RESERVED_NAMES:
            raise ValueError(f'{value!r} is reserved')
        return value

    @model_validator(mode='after')
    def check_source(self):
        if self.kind == 'addon' and not isinstance(self.source, GithubSource):
            raise ValueError(f'Addon {self.name}: addons come from a GitHub release')
        if self.kind == 'plugin' and isinstance(self.source, GithubSource) and (not self.source.asset.endswith('.whl') or self.source.asset.strip() == '.whl'):
            raise ValueError(f'Plugin {self.name}: a GitHub plugin asset must be a wheel (*.whl)')
        return self


class ServerSettings(BaseModel):
    model_config = ConfigDict(extra='forbid')

    runtime: Literal['bds', 'endstone'] = 'bds'
    bds: BdsSettings = BdsSettings()
    endstone: EndstoneSettings = EndstoneSettings()
    extensions: list[ExtensionSettings] = []

    @field_validator('extensions')
    @classmethod
    def unique_names(cls, value: list[ExtensionSettings]) -> list[ExtensionSettings]:
        if not isinstance(value, list):
            raise ValueError(f'Extensions must be a list, got {type(value).__name__}')
        names = []
        for extension in value:
            name = getattr(extension, 'name', None)
            if not isinstance(name, str):
                raise ValueError(f'Invalid extension entry: {extension!r}')
            names.append(name)
        duplicates = {name for name in names if names.count(name) > 1}
        if duplicates:
            raise ValueError(f'Extension names must be unique: {", ".join(sorted(duplicates))}')
        return value


def server_settings(config) -> ServerSettings:
    """
    The `server:` section of the config, validated. A typo in a key or the runtime name fails loudly.
    """
    raw = config.get('server')
    return ServerSettings.model_validate({} if raw is None else raw)
