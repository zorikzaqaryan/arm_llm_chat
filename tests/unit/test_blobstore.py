import hashlib
import io

import pytest

from adapters.blobstore_fs import FilesystemBlobStore
from domain.errors import PayloadTooLarge, ValidationFailed


def test_stage_hashes_streams_and_commits_atomically(tmp_path):
    store = FilesystemBlobStore(tmp_path / "blobs")
    data = b"%PDF-1.4 " + b"x" * 3_000_000
    staged = store.stage(io.BytesIO(data), max_bytes=10_000_000)
    assert staged.sha256 == hashlib.sha256(data).hexdigest()
    assert staged.head.startswith(b"%PDF-") and len(staged.head) == 8192
    assert str(store.staging) in staged.path  # same filesystem as blobs => atomic rename
    ref = store.commit(staged, f"ws/abc/{staged.sha256}")
    with store.open(ref.key) as fh:
        assert fh.read() == data
    assert not any(store.staging.iterdir())


def test_oversized_stream_is_rejected_and_cleaned(tmp_path):
    store = FilesystemBlobStore(tmp_path / "blobs")
    with pytest.raises(PayloadTooLarge):
        store.stage(io.BytesIO(b"a" * 5000), max_bytes=1000)
    assert not any(store.staging.iterdir())


@pytest.mark.parametrize("key", ["../etc/passwd", "/abs/path", "ws/../../x", "WS/UPPER", ".staging/x"])
def test_unsafe_keys_rejected(tmp_path, key):
    store = FilesystemBlobStore(tmp_path / "blobs")
    with pytest.raises(ValidationFailed):
        store.local_path(key)


def test_iter_keys_excludes_staging(tmp_path):
    store = FilesystemBlobStore(tmp_path / "blobs")
    store.put_bytes("ws/a/1", b"x")
    store.stage(io.BytesIO(b"pending"), max_bytes=100)
    assert [k for k, _ in store.iter_keys("ws/")] == ["ws/a/1"]
