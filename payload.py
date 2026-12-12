"""Append and safely read an HTML2EXE payload from a Windows executable."""

from __future__ import annotations

import hashlib
import os
import struct
import tempfile
from pathlib import Path


MAGIC = b"HTML2EXE-PAYLOAD"
FOOTER = struct.Struct("<16sQQ32s")
CHUNK_SIZE = 1024 * 1024


def pack(stub_path: str | os.PathLike[str], data: bytes, output_path: str | os.PathLike[str]) -> None:
    """Create an executable by appending data and a verifiable fixed-size footer."""
    stub = Path(stub_path)
    output = Path(output_path)
    if not stub.is_file():
        raise FileNotFoundError(f"Executable template not found: {stub}")
    if stub.resolve() == output.resolve():
        raise ValueError("Output path must be different from the executable template.")
    if not isinstance(data, bytes) or not data:
        raise ValueError("Payload must be a non-empty bytes object.")

    output.parent.mkdir(parents=True, exist_ok=True)
    stub_size = stub.stat().st_size
    digest = hashlib.sha256(data).digest()
    fd, temp_name = tempfile.mkstemp(prefix=f".{output.name}.", suffix=".tmp", dir=output.parent)
    try:
        with os.fdopen(fd, "wb") as target, stub.open("rb") as source:
            while True:
                chunk = source.read(CHUNK_SIZE)
                if not chunk:
                    break
                target.write(chunk)
            target.write(data)
            target.write(FOOTER.pack(MAGIC, stub_size, len(data), digest))
            target.flush()
            os.fsync(target.fileno())
        os.replace(temp_name, output)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def read(executable_path: str | os.PathLike[str]) -> bytes | None:
    """Return a verified payload; return None when the file is not an HTML2EXE app."""
    path = Path(executable_path)
    try:
        file_size = path.stat().st_size
        if file_size < FOOTER.size:
            return None
        with path.open("rb") as stream:
            stream.seek(-FOOTER.size, os.SEEK_END)
            footer = stream.read(FOOTER.size)
            magic, stub_size, data_size, expected_digest = FOOTER.unpack(footer)
            if magic != MAGIC:
                return None
            data_start = file_size - FOOTER.size - data_size
            if stub_size <= 0 or data_size <= 0 or data_start != stub_size:
                return None
            digest = hashlib.sha256()
            stream.seek(data_start)
            remaining = data_size
            while remaining:
                chunk = stream.read(min(CHUNK_SIZE, remaining))
                if not chunk:
                    return None
                digest.update(chunk)
                remaining -= len(chunk)
            if digest.digest() != expected_digest:
                return None
            stream.seek(data_start)
            return stream.read(data_size)
    except (OSError, OverflowError, struct.error):
        return None
