"""Windows known folders and desktop shortcuts for generated applications."""

from __future__ import annotations

import ctypes
import os
import subprocess
import uuid
from pathlib import Path


FOLDERS = {
    "downloads": "374DE290-123F-4565-9164-39C4925E467B",
    "desktop": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641",
}


def known_folder(kind: str) -> Path:
    folder_id = FOLDERS[kind]
    fallback = Path.home() / ("Downloads" if kind == "downloads" else "Desktop")
    if os.name != "nt":
        return fallback
    try:
        shell = ctypes.WinDLL("shell32", use_last_error=True)
        ole = ctypes.WinDLL("ole32")
        shell.SHGetKnownFolderPath.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p,
                                               ctypes.POINTER(ctypes.c_void_p)]
        shell.SHGetKnownFolderPath.restype = ctypes.c_long
        ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole.CoTaskMemFree.restype = None
        guid = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(folder_id).bytes_le)
        result = ctypes.c_void_p()
        if shell.SHGetKnownFolderPath(guid, 0, None, ctypes.byref(result)) == 0 and result.value:
            try:
                return Path(ctypes.wstring_at(result))
            finally:
                ole.CoTaskMemFree(result)
    except OSError:
        pass
    return fallback


def create_shortcut(executable: str | os.PathLike[str], desktop: Path | None = None) -> Path:
    if os.name != "nt":
        raise OSError("创建快捷方式需要 Windows。")
    target = Path(executable).resolve(strict=True)
    folder = Path(desktop) if desktop is not None else known_folder("desktop")
    if not folder.is_dir():
        raise OSError(f"找不到桌面目录：{folder}")
    link = folder / (target.stem + ".lnk")
    index = 2
    while link.exists():
        link = folder / f"{target.stem} ({index}).lnk"
        index += 1
    env = os.environ.copy()
    env.update(HTML2EXE_LINK_TARGET=str(target), HTML2EXE_LINK_PATH=str(link))
    script = (
        "$ErrorActionPreference='Stop'; "
        "$shell=New-Object -ComObject WScript.Shell; "
        "$shortcut=$shell.CreateShortcut($env:HTML2EXE_LINK_PATH); "
        "$shortcut.TargetPath=$env:HTML2EXE_LINK_TARGET; "
        "$shortcut.WorkingDirectory=[IO.Path]::GetDirectoryName($env:HTML2EXE_LINK_TARGET); "
        "$shortcut.IconLocation=$env:HTML2EXE_LINK_TARGET + ',0'; $shortcut.Save()"
    )
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                            env=env, capture_output=True, timeout=30, creationflags=0x08000000)
    if result.returncode or not link.is_file():
        raise OSError(f"无法创建桌面快捷方式：{link}")
    return link
