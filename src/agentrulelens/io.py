"""Bounded reads of regular repository files; never open link targets."""
import os
import stat
from pathlib import Path

MAX_READ = 256 * 1024


def linked(st):
    return stat.S_ISLNK(st.st_mode) or bool(
        getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def get_root(path: Path) -> Path:
    if linked(path.lstat()) or not path.is_dir():
        raise ValueError("Expected an ordinary repository directory, not a link")
    return path.resolve(strict=True)


def read_file(root: Path, rel: Path, limit: int = MAX_READ) -> bytes:
    current = root
    if not rel.parts or rel.is_absolute() or ".." in rel.parts:
        raise ValueError("Expected a repository-relative file")
    for n, part in enumerate(rel.parts):
        current = current / part
        meta = current.lstat()
        expected = stat.S_ISREG if n == len(rel.parts) - 1 else stat.S_ISDIR
        if linked(meta) or not expected(meta.st_mode):
            raise ValueError("Link, reparse point, or special file skipped")
    if not current.resolve(strict=True).is_relative_to(root):
        raise ValueError("Path escapes repository")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_BINARY", 0)
    descriptor = os.open(current, flags)
    with os.fdopen(descriptor, "rb") as stream:
        actual = os.fstat(stream.fileno())
        if not stat.S_ISREG(actual.st_mode) or not os.path.samestat(meta, actual):
            raise ValueError("File changed during inspection")
        return stream.read(limit + 1)
