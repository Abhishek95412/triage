"""Read-only, chunked hashing helpers."""

from __future__ import annotations

import hashlib
from pathlib import Path


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    """Return the SHA-256 digest of a file without loading it all into memory."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero.")
    digest = hashlib.sha256()
    with Path(path).open("rb") as evidence_file:
        while chunk := evidence_file.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()
