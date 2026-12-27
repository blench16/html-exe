"""Runtime embedded in each generated HTML2EXE application."""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

import payload


MAX_ARCHIVE_FILES = 20_000
MAX_UNPACKED_SIZE = 350 * 1024 * 1024


def msg(text: str, title: str = "HTML2EXE") -> None:
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, title, 0x10)
    except Exception:
        print(text)


def data_root() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / "HTMLApps"


def _safe_member(name: str) -> str:
    normalized = name.replace("\\", "/")
    path = PurePosixPath(normalized)
    if path.is_absolute() or not path.parts or ".." in path.parts or ":" in path.parts[0]:
        raise ValueError(f"不安全的资源路径：{name}")
    return normalized


def inspect_package(data: bytes) -> tuple[dict, str]:
    """Validate the embedded ZIP before extraction or opening its entry point."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("程序内的网页包损坏，无法打开。") from exc

    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_ARCHIVE_FILES:
            raise ValueError("网页包中的文件数量超出限制。")
        seen = set()
        unpacked = 0
        for info in infos:
            member = _safe_member(info.filename)
            key = member.rstrip("/").casefold()
            if key in seen:
                raise ValueError(f"网页包中存在重名文件：{info.filename}")
            seen.add(key)
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise ValueError(f"网页包中包含不支持的符号链接：{info.filename}")
            unpacked += info.file_size
            if unpacked > MAX_UNPACKED_SIZE:
                raise ValueError("网页包解压后超过 350MB，已停止打开。")
        if "app.json" not in seen:
            raise ValueError("网页包缺少 app.json 配置。")
        try:
            cfg = json.loads(archive.read("app.json").decode("utf-8"))
            title = str(cfg["title"]).strip()
            width, height = int(cfg["width"]), int(cfg["height"])
            entry = _safe_member(str(cfg["entry"]))
        except (KeyError, TypeError, ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("网页包配置无效或不完整。") from exc
        if not title or len(title) > 100 or not (320 <= width <= 7680) or not (240 <= height <= 4320):
            raise ValueError("网页包中的应用名称或窗口尺寸无效。")
        if entry.casefold() not in seen:
            raise ValueError("网页包找不到入口 HTML 文件。")
        cfg.update(title=title, width=width, height=height, entry=entry)
        return cfg, entry


def extract(data: bytes) -> tuple[Path, dict]:
    cfg, entry = inspect_package(data)
    digest = hashlib.sha256(data).hexdigest()
    cfg["app_id"] = digest[:20]
    root = data_root() / digest[:20]
    app_dir = root / "app"
    marker = app_dir / ".html2exe-ok"
    entry_path = app_dir.joinpath(*PurePosixPath(entry).parts)
    if marker.is_file() and marker.read_text(encoding="ascii", errors="ignore") == digest and entry_path.is_file():
        return entry_path, cfg

    root.mkdir(parents=True, exist_ok=True)
    temp_dir = Path(tempfile.mkdtemp(prefix=".extract-", dir=root))
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            archive.extractall(temp_dir)
        temp_entry = temp_dir.joinpath(*PurePosixPath(entry).parts)
        if not temp_entry.is_file():
            raise ValueError("网页入口文件没有成功解压。")
        (temp_dir / ".html2exe-ok").write_text(digest, encoding="ascii")
        shutil.rmtree(app_dir, ignore_errors=True)
        os.replace(temp_dir, app_dir)
    except BaseException:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
    return app_dir.joinpath(*PurePosixPath(entry).parts), cfg


def _profile_path(cfg: dict, kind: str) -> Path:
    key = hashlib.sha256(cfg["title"].encode("utf-8")).hexdigest()[:12]
    path = data_root() / "_profiles" / f"{kind}-{cfg['app_id']}-{key}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def find_browser() -> str | None:
    roots = [os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""),
             os.environ.get("LOCALAPPDATA", "")]
    for root in roots:
        for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            candidate = Path(root) / rel if root else None
            if candidate and candidate.is_file():
                return str(candidate)
    return shutil.which("msedge") or shutil.which("chrome")


def run_browser(cfg: dict, entry: Path) -> None:
    browser = find_browser()
    if not browser:
        msg("无法启动网页窗口。请安装 Microsoft Edge、Google Chrome 或 WebView2 Runtime。", cfg["title"])
        return
    subprocess.Popen([
        browser,
        f"--app={entry.as_uri()}",
        f"--user-data-dir={_profile_path(cfg, 'browser')}",
        f"--window-size={cfg['width']},{cfg['height']}",
        "--no-first-run",
        "--no-default-browser-check",
    ])


class Api:
    def open_url(self, url: str) -> None:
        import webbrowser
        if str(url).strip().lower().startswith(("http://", "https://")):
            webbrowser.open(url)


def run_webview(cfg: dict, entry: Path) -> None:
    import webview
    try:
        webview.settings["ALLOW_DOWNLOADS"] = True
    except Exception:
        pass
    webview.create_window(cfg["title"], str(entry), width=cfg["width"], height=cfg["height"], js_api=Api())
    webview.start(gui="edgechromium", private_mode=False,
                  storage_path=str(_profile_path(cfg, "webview")))


def main(browser_only: bool = False) -> None:
    selftest = "--selftest" in sys.argv
    data = payload.read(sys.executable)
    if data is None:
        if selftest:
            sys.exit(2)
        msg("未找到有效的 HTML2EXE 网页数据。请重新打包此应用。")
        return
    try:
        entry, cfg = extract(data)
    except Exception as exc:
        if selftest:
            sys.exit(3)
        msg(f"网页程序无法启动：\n{exc}")
        return
    if selftest:
        sys.exit(0)
    if browser_only:
        try:
            run_browser(cfg, entry)
        except Exception as exc:
            msg(f"网页窗口启动失败：\n{exc}", cfg["title"])
        return
    try:
        run_webview(cfg, entry)
    except Exception:
        try:
            run_browser(cfg, entry)
        except Exception as exc:
            msg(f"网页窗口启动失败：\n{exc}", cfg["title"])


if __name__ == "__main__":
    main()
