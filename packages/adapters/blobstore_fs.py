"""Private filesystem BlobStore. Keys are server-generated; uploaded filenames never become paths."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO

from domain.errors import PayloadTooLarge, ValidationFailed
from domain.models import BlobRef
from domain.ports import StagedBlob

_KEY = re.compile(r"^[a-z0-9][a-z0-9/_.-]{0,300}$")
_CHUNK = 1024 * 1024


class FilesystemBlobStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        # Staging lives on the same filesystem as the blobs so finalization is an atomic rename.
        self.staging = root / ".staging"
        self.root.mkdir(parents=True, exist_ok=True)
        self.staging.mkdir(mode=0o700, exist_ok=True)

    def _path(self, key: str) -> Path:
        if not _KEY.match(key) or ".." in key or key.startswith("/"):
            raise ValidationFailed("invalid blob key")
        path = (self.root / key).resolve()
        if self.root.resolve() not in path.parents:
            raise ValidationFailed("invalid blob key")
        return path

    def stage(self, stream: BinaryIO, *, max_bytes: int) -> StagedBlob:
        token = uuid.uuid4().hex
        path = self.staging / f"{token}.part"
        digest = hashlib.sha256()
        size = 0
        head = b""
        try:
            with open(path, "xb") as out:
                os.chmod(path, 0o600)
                while True:
                    chunk = stream.read(_CHUNK)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > max_bytes:
                        raise PayloadTooLarge()
                    if len(head) < 8192:
                        head += chunk[: 8192 - len(head)]
                    digest.update(chunk)
                    out.write(chunk)
                out.flush()
                os.fsync(out.fileno())
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return StagedBlob(token=token, path=str(path), size_bytes=size, sha256=digest.hexdigest(), head=head)

    def commit(self, staged: StagedBlob, key: str) -> BlobRef:
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            Path(staged.path).unlink(missing_ok=True)  # content-addressed: identical bytes already stored
        else:
            os.replace(staged.path, target)  # atomic within the same filesystem
        return BlobRef(key=key, size_bytes=staged.size_bytes, sha256=staged.sha256)

    def discard(self, staged: StagedBlob) -> None:
        Path(staged.path).unlink(missing_ok=True)

    def open(self, key: str) -> BinaryIO:
        return open(self._path(key), "rb")

    def local_path(self, key: str) -> str:
        return str(self._path(key))

    def put_bytes(self, key: str, data: bytes) -> BlobRef:
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(target.suffix + f".{uuid.uuid4().hex}.tmp")
        with open(tmp, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, target)
        return BlobRef(key=key, size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest())

    def exists(self, key: str) -> bool:
        return self._path(key).exists()

    def delete(self, key: str) -> None:
        path = self._path(key)
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            path.unlink(missing_ok=True)

    def iter_keys(self, prefix: str = "") -> Iterator[tuple[str, datetime]]:
        base = self.root.resolve()
        for dirpath, _dirs, files in os.walk(base):
            for name in files:
                full = Path(dirpath) / name
                key = str(full.relative_to(base))
                if key.startswith(prefix) and not name.endswith(".tmp"):
                    yield key, datetime.fromtimestamp(full.stat().st_mtime, UTC)

    def cleanup_staging(self, older_than_seconds: int) -> int:
        cutoff = time.time() - older_than_seconds
        removed = 0
        for entry in self.staging.iterdir():
            if entry.is_file() and entry.stat().st_mtime < cutoff:
                entry.unlink(missing_ok=True)
                removed += 1
        return removed
