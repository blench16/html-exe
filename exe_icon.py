"""Set the Windows executable icon while retaining the PyInstaller archive."""

from __future__ import annotations

import ctypes
import os
import struct
import tempfile
from pathlib import Path


def icon_images(path: str | os.PathLike[str]) -> list[tuple[bytes, bytes]]:
    """Return ICO directory entries (first 12 bytes) and their image data."""
    data = Path(path).read_bytes()
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        if len(data) < 33 or data[12:16] != b"IHDR":
            raise ValueError("PNG 图标格式无效。")
        width, height, depth, color = struct.unpack_from(">IIBB", data, 16)
        if not (1 <= width == height <= 256) or depth != 8 or color not in (2, 6):
            raise ValueError("PNG 图标须为不超过 256×256 的正方形 RGB/RGBA 8 位图片。")
        entry = struct.pack("<BBBBHHI", width % 256, height % 256, 0, 0, 1, 32, len(data))
        return [(entry, data)]
    if len(data) < 6:
        raise ValueError("请选择有效的 ICO 或 PNG 图标。")
    reserved, kind, count = struct.unpack_from("<HHH", data)
    if reserved or kind != 1 or not 1 <= count <= 256 or len(data) < 6 + 16 * count:
        raise ValueError("ICO 图标目录无效。")
    images = []
    for index in range(count):
        pos = 6 + 16 * index
        size, offset = struct.unpack_from("<II", data, pos + 8)
        if not size or offset < 6 + 16 * count or offset + size > len(data):
            raise ValueError("ICO 图标数据不完整。")
        images.append((data[pos:pos + 12], data[offset:offset + size]))
    return images


def split_archive(data: bytes) -> tuple[bytes, bytes]:
    """Separate an unsigned PyInstaller one-file executable and its CArchive."""
    cookie = struct.Struct("!8sIIII64s")
    magic = b"MEI\x0c\x0b\x0a\x0b\x0e"
    pos = data.rfind(magic)
    if pos < 0 or pos + cookie.size != len(data):
        raise ValueError("启动器不是受支持的 PyInstaller 单文件格式。")
    _, length, toc_offset, toc_length, _, _ = cookie.unpack_from(data, pos)
    start = pos + cookie.size - length
    if start <= 0 or toc_offset + toc_length > length - cookie.size:
        raise ValueError("启动器归档格式无效。")
    return data[:start], data[start:]


def _write_resources(path: Path, images: list[tuple[bytes, bytes]]) -> None:
    if os.name != "nt":
        raise OSError("设置 EXE 图标需要 Windows。")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    begin = kernel.BeginUpdateResourceW
    begin.argtypes = [ctypes.c_wchar_p, ctypes.c_int]
    begin.restype = ctypes.c_void_p
    update = kernel.UpdateResourceW
    update.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                       ctypes.c_ushort, ctypes.c_void_p, ctypes.c_uint32]
    update.restype = ctypes.c_int
    end = kernel.EndUpdateResourceW
    end.argtypes = [ctypes.c_void_p, ctypes.c_int]
    end.restype = ctypes.c_int
    handle = begin(str(path), False)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        group = bytearray(struct.pack("<HHH", 0, 1, len(images)))
        for index, (entry, image) in enumerate(images, 1):
            group.extend(entry + struct.pack("<H", index))
            buffer = ctypes.create_string_buffer(image)
            if not update(handle, 3, index, 0, buffer, len(image)):
                raise ctypes.WinError(ctypes.get_last_error())
        buffer = ctypes.create_string_buffer(bytes(group))
        if not update(handle, 14, 1, 0, buffer, len(group)):
            raise ctypes.WinError(ctypes.get_last_error())
    except BaseException:
        end(handle, True)
        raise
    if not end(handle, False):
        raise ctypes.WinError(ctypes.get_last_error())


def make_icon_stub(stub: str | os.PathLike[str], icon: str | os.PathLike[str], directory: str) -> Path:
    images = icon_images(icon)
    executable, archive = split_archive(Path(stub).read_bytes())
    target = Path(directory) / "custom-stub.exe"
    target.write_bytes(executable)
    _write_resources(target, images)
    with target.open("ab") as stream:
        stream.write(archive)
    return target
