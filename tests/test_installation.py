import io
import tarfile
from pathlib import Path

import pytest

from src.installation import _parse_filesize_mb, _safe_extract_archive


def _write_tgz(path: Path, entries: list[tuple[str, bytes | None]]) -> None:
    with tarfile.open(path, 'w:gz') as tf:
        for name, data in entries:
            info = tarfile.TarInfo(name=name)
            if data is None:
                info.type = tarfile.DIRTYPE
                tf.addfile(info)
            else:
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))


def test_parse_filesize_mb_handles_valid_and_invalid_headers():
    assert _parse_filesize_mb('12500000') == 12.5
    assert _parse_filesize_mb(None) == 0.0
    assert _parse_filesize_mb('') == 0.0
    assert _parse_filesize_mb('not-a-number') == 0.0


def test_safe_extract_archive_extracts_nested_root(tmp_path: Path):
    archive = tmp_path / 'unmined.tar.gz'
    ext = tmp_path / 'extract'
    ext.mkdir()
    _write_tgz(archive, [('unmined-cli-linux-x64/unmined-cli', b'#!/bin/sh\necho ok\n')])

    root = _safe_extract_archive(str(archive), ext)

    assert root == (ext / 'unmined-cli-linux-x64').resolve()
    assert (root / 'unmined-cli').read_bytes() == b'#!/bin/sh\necho ok\n'


def test_safe_extract_archive_rejects_empty_archive(tmp_path: Path):
    archive = tmp_path / 'empty.tar.gz'
    ext = tmp_path / 'extract'
    ext.mkdir()
    _write_tgz(archive, [])

    with pytest.raises(ValueError, match='empty'):
        _safe_extract_archive(str(archive), ext)


def test_safe_extract_archive_rejects_path_traversal_and_absolute_paths(tmp_path: Path):
    ext = tmp_path / 'extract'
    ext.mkdir()

    trav_first = tmp_path / 'trav_first.tar.gz'
    _write_tgz(trav_first, [('../escaped.txt', b'pwned')])
    with pytest.raises((ValueError, tarfile.FilterError)):
        _safe_extract_archive(str(trav_first), ext)
    assert not (tmp_path / 'escaped.txt').exists()

    trav_second = tmp_path / 'trav_second.tar.gz'
    _write_tgz(trav_second, [('good-dir', None), ('../escaped2.txt', b'pwned')])
    with pytest.raises(tarfile.FilterError):
        _safe_extract_archive(str(trav_second), ext)
    assert not (tmp_path / 'escaped2.txt').exists()

    abs_archive = tmp_path / 'abs.tar.gz'
    abs_target = tmp_path / 'abs_target.txt'
    _write_tgz(abs_archive, [(str(abs_target), b'pwned')])
    with pytest.raises((ValueError, tarfile.FilterError)):
        _safe_extract_archive(str(abs_archive), ext)
    assert not abs_target.exists()


def test_safe_extract_archive_rejects_non_directory_root(tmp_path: Path):
    archive = tmp_path / 'file_only.tar.gz'
    ext = tmp_path / 'extract'
    ext.mkdir()
    _write_tgz(archive, [('just-a-file.txt', b'hello')])

    with pytest.raises(ValueError, match='directory'):
        _safe_extract_archive(str(archive), ext)
