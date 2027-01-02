from pathlib import Path, PurePosixPath, PureWindowsPath
import stat
import zipfile


def resolve_within(base_dir: Path, relative_path: str | Path) -> Path:
    """Resolve `relative_path` under `base_dir` and reject absolute paths or traversal outside it."""
    if not isinstance(relative_path, (str, Path)):
        raise ValueError("Invalid path")
    raw = str(relative_path)
    if not raw or not raw.strip() or "\x00" in raw:
        raise ValueError("Invalid path")
    if PurePosixPath(raw).is_absolute() or PureWindowsPath(raw).is_absolute() or PureWindowsPath(raw).drive:
        raise ValueError(f"Absolute path is not allowed: {raw}")
    if ".." in PureWindowsPath(raw).parts or ".." in PurePosixPath(raw).parts:
        raise ValueError(f"Path traversal is not allowed: {raw}")

    base_resolved = base_dir.resolve()
    candidate = (base_resolved / raw).resolve()
    if not candidate.is_relative_to(base_resolved):
        raise ValueError(f"Path escapes base directory: {raw}")
    return candidate


def safe_extract_zip(zip_file: zipfile.ZipFile, dest_dir: Path) -> None:
    """Extract a ZipFile into `dest_dir` while rejecting Zip Slip paths and symlink entries."""
    dest_resolved = dest_dir.resolve()

    to_extract = []
    for info in zip_file.infolist():
        mode = info.external_attr >> 16
        if stat.S_ISLNK(mode):
            raise ValueError(f"Symlink entry is not allowed in archive: {info.filename}")
        file_type = stat.S_IFMT(mode)
        if file_type not in (0, stat.S_IFREG, stat.S_IFDIR):
            raise ValueError(f"Special file entry is not allowed in archive: {info.filename}")
        target = resolve_within(dest_resolved, info.filename)
        if target == dest_resolved:
            continue
        raw_target = dest_resolved / info.filename
        probe = raw_target
        while probe != dest_resolved:
            if probe.is_symlink():
                raise ValueError(f"Symlink target is not allowed during extraction: {info.filename}")
            parent = probe.parent
            if parent == probe:
                break
            probe = parent
        to_extract.append(info)

    dest_resolved.mkdir(parents=True, exist_ok=True)
    for info in to_extract:
        zip_file.extract(info, path=dest_resolved)
