"""Collect local files referenced by a static HTML page and its styles/scripts."""

from __future__ import annotations

import os
import re
from collections import deque
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

SKIP_DIRS = {"__pycache__", "node_modules", ".git"}
TEXT_TYPES = {".html", ".htm", ".css", ".js", ".mjs"}
CSS_URL = re.compile(r'''url\(\s*(["']?)(.*?)\1\s*\)|@import\s+(["'])(.*?)\3''', re.I | re.S)
JS_IMPORT = re.compile(r'''(?:\bfrom\s*|\bimport\s*\(?\s*|\bnew\s+URL\s*\(\s*)["']([^"']+)["']''')


class References(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.urls = []
        self.in_style = False
        self.in_script = False

    def handle_starttag(self, tag, attrs):
        if tag == "style":
            self.in_style = True
        if tag == "script":
            self.in_script = True
        for key, value in attrs:
            if not value:
                continue
            if key in {"src", "href", "poster", "data"} and tag != "base":
                self.urls.append(value)
            elif key == "srcset" and not value.lstrip().startswith("data:"):
                self.urls.extend(part.strip().split()[0] for part in value.split(",") if part.strip())
            elif key == "style":
                self.urls.extend(css_urls(value))

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False
        if tag == "script":
            self.in_script = False

    def handle_data(self, data):
        if self.in_style:
            self.urls.extend(css_urls(data))
        if self.in_script:
            self.urls.extend(url for url in JS_IMPORT.findall(data) if url.startswith(("./", "../", "/")))


def css_urls(text):
    return [a or b for _, a, _, b in CSS_URL.findall(text) if a or b]


def read_text(path):
    raw = path.read_bytes()
    charset = re.search(br'''(?:charset\s*=\s*["']?|@charset\s+["'])([\w-]+)''', raw[:2048], re.I)
    encoding = charset.group(1).decode("ascii") if charset else "utf-8-sig"
    try:
        return raw.decode(encoding, errors="replace")
    except LookupError:
        return raw.decode("utf-8-sig", errors="replace")


def collect(entry: Path, whole_folder: bool, skip_paths=(), max_bytes=300 * 1024 * 1024,
            additional_paths=()) -> list[Path]:
    """Return files under the entry folder, including the entry itself."""
    entry = entry.resolve()
    root = entry.parent
    skip = {Path(p).resolve() for p in skip_paths}
    total = 0
    count = 0

    def check(path):
        nonlocal total, count
        total += path.stat().st_size
        count += 1
        if count > 19998:
            raise RuntimeError("网页文件数量超过 19998，请减少打包文件。")
        if total > max_bytes:
            raise RuntimeError(f"资源总量已超过 300 MB，当前文件为 {path.relative_to(root)}。"
                               "请减少资源或取消整个文件夹打包。")

    if whole_folder:
        files = [entry]
        check(entry)
        for directory, dirs, names in os.walk(root, followlinks=False):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")
                       and not (Path(directory) / d).is_symlink()]
            for name in names:
                path = Path(directory) / name
                if name.startswith(".") or path.is_symlink() or not path.is_file():
                    continue
                path = path.resolve()
                if path != entry and path not in skip:
                    check(path)
                    files.append(path)
        return files

    pending = deque([entry])
    for item in additional_paths:
        path = Path(item).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise RuntimeError(f"补充文件必须位于 HTML 所在文件夹内：{item}")
        pending.append(path)
    files, seen = [], set()
    while pending:
        path = pending.popleft()
        if path in seen or path in skip:
            continue
        seen.add(path)
        check(path)
        files.append(path)
        if path.suffix.lower() not in TEXT_TYPES:
            continue
        text = read_text(path)
        if path.suffix.lower() in {".html", ".htm"}:
            parser = References()
            parser.feed(text)
            urls = parser.urls
        elif path.suffix.lower() == ".css":
            urls = css_urls(text)
        else:
            urls = [url for url in JS_IMPORT.findall(text) if url.startswith(("./", "../", "/"))]
        for url in urls:
            try:
                parts = urlsplit(url.strip().replace("\\", "/"))
                if parts.scheme or parts.netloc or not parts.path:
                    continue
                relative = unquote(parts.path)
                candidate = (root / relative.lstrip("/") if relative.startswith("/")
                             else path.parent / relative).resolve()
                candidate.relative_to(root)
                if candidate.is_file() and candidate not in skip:
                    pending.append(candidate)
            except (ValueError, OSError):
                continue
    return files
