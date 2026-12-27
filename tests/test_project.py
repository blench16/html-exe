import ctypes
import io
import json
import os
import struct
import tempfile
import time
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest.mock import patch

import builder
import exe_icon
import payload
import stub
import windows_shell
import web_assets


class RetryTemporaryDirectory(tempfile.TemporaryDirectory):
    def cleanup(self):
        for attempt in range(10):
            try:
                return super().cleanup()
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(0.3)


def png_icon(size=32):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    pixels = (b"\0" + b"\x20\x80\xff\xff" * size) * size
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))


class ProjectTests(unittest.TestCase):
    def test_automatic_assets_and_folder_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / "assets").mkdir()
            (root / "page.html").write_text('<link rel="stylesheet" href="assets/main.css"><script src="app.js"></script>', encoding="utf-8")
            (root / "assets/main.css").write_text('@import "more.css"; body{background:url(pic.png)}', encoding="utf-8")
            (root / "assets/more.css").write_text('body{}', encoding="utf-8")
            (root / "assets/pic.png").write_bytes(b"image")
            (root / "app.js").write_text('import "./module.js";', encoding="utf-8")
            (root / "module.js").write_text('export {};', encoding="utf-8")
            (root / "unrelated.bin").write_bytes(b"x" * 4096)
            files = web_assets.collect(root / "page.html", False, max_bytes=1000)
            self.assertEqual({p.relative_to(root).as_posix() for p in files},
                             {"page.html", "assets/main.css", "assets/more.css", "assets/pic.png", "app.js", "module.js"})
            with self.assertRaisesRegex(RuntimeError, "unrelated.bin"):
                web_assets.collect(root / "page.html", True, max_bytes=1000)
            data = builder.build_zip(root / "page.html", False, False, "示例", 800, 600, lambda _: None)
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                self.assertNotIn("unrelated.bin", archive.namelist())
                self.assertIn("assets/pic.png", archive.namelist())
            data = builder.build_zip(root / "page.html", False, False, "示例", 800, 600,
                                     lambda _: None, additional_paths=[root / "unrelated.bin"])
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                self.assertIn("unrelated.bin", archive.namelist())

    @unittest.skipUnless(os.name == "nt" and Path("dist/stub_browser.exe").is_file(), "需要 Windows 轻量启动器")
    def test_default_application_icon(self):
        with RetryTemporaryDirectory() as temp, patch.dict(os.environ, {"LOCALAPPDATA": temp}):
            root = Path(temp)
            html, output = root / "page.html", root / "demo.exe"
            html.write_text("<p>Hello</p>", encoding="utf-8")
            self.assertTrue(builder.do_build(str(html), str(output), "示例", 800, 600, False, False, lambda _: None))
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.LoadLibraryExW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
            kernel.LoadLibraryExW.restype = ctypes.c_void_p
            kernel.FindResourceW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
            kernel.FindResourceW.restype = ctypes.c_void_p
            kernel.LoadResource.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            kernel.LoadResource.restype = ctypes.c_void_p
            kernel.LockResource.argtypes = [ctypes.c_void_p]
            kernel.LockResource.restype = ctypes.c_void_p
            kernel.SizeofResource.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            kernel.SizeofResource.restype = ctypes.c_uint32
            kernel.FreeLibrary.argtypes = [ctypes.c_void_p]
            handle = kernel.LoadLibraryExW(str(output), None, 2)
            self.assertTrue(handle)
            try:
                resource = kernel.FindResourceW(handle, 1, 3)
                self.assertTrue(resource)
                address = kernel.LockResource(kernel.LoadResource(handle, resource))
                image = ctypes.string_at(address, kernel.SizeofResource(handle, resource))
                self.assertIn(image, [data for _, data in exe_icon.icon_images("assets/app-default.ico")])
                self.assertNotIn(image, [data for _, data in exe_icon.icon_images("assets/html2exe.ico")])
            finally:
                kernel.FreeLibrary(handle)

    @unittest.skipUnless(os.name == "nt", "需要 Windows")
    def test_desktop_shortcut(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "示例.exe"
            target.write_bytes(b"test")
            first = windows_shell.create_shortcut(target, root)
            second = windows_shell.create_shortcut(target, root)
            self.assertTrue(first.is_file())
            self.assertTrue(second.is_file())
            self.assertNotEqual(first, second)
            self.assertGreater(first.stat().st_size, 76)
            self.assertTrue(windows_shell.known_folder("downloads").is_absolute())

    def test_zip_title_and_assets(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "page.html").write_text("<h1>Hello</h1>", encoding="utf-8")
            (root / "style.css").write_text("body{}", encoding="utf-8")
            data = builder.build_zip(root / "page.html", True, False, "示例", 800, 600, lambda _: None)
            cfg, entry = stub.inspect_package(data)
            self.assertEqual((cfg["title"], entry), ("示例", "page.html"))
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                self.assertEqual(archive.read("style.css"), b"body{}")

    def test_png_and_ico(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            png = png_icon()
            (root / "icon.png").write_bytes(png)
            entry, image = exe_icon.icon_images(root / "icon.png")[0]
            self.assertEqual(image, png)
            ico = struct.pack("<HHH", 0, 1, 1) + entry + struct.pack("<I", 22) + png
            (root / "icon.ico").write_bytes(ico)
            self.assertEqual(exe_icon.icon_images(root / "icon.ico"), [(entry, png)])
            (root / "bad.ico").write_bytes(b"invalid")
            with self.assertRaises(ValueError):
                exe_icon.icon_images(root / "bad.ico")

    @unittest.skipUnless(Path("dist/stub.exe").is_file(), "需要先构建 WebView 启动器")
    def test_webview_package_selftest(self):
        with RetryTemporaryDirectory() as temp, patch.dict(os.environ, {"LOCALAPPDATA": temp}):
            root = Path(temp)
            html, output = root / "page.html", root / "demo.exe"
            html.write_text("<h1>Hello</h1>", encoding="utf-8")
            self.assertTrue(builder.do_build(str(html), str(output), "示例", 800, 600,
                                             False, False, lambda _: None, lightweight=False))
            self.assertEqual(stub.inspect_package(payload.read(output))[0]["title"], "示例")

    @unittest.skipUnless(Path("dist/HTML2EXE.exe").is_file(), "需要先构建图形打包器")
    def test_builder_contains_both_runtimes(self):
        from PyInstaller.archive.readers import CArchiveReader
        archive = CArchiveReader("dist/HTML2EXE.exe")
        self.assertIn("stub.exe", archive.toc)
        self.assertIn("stub_browser.exe", archive.toc)

    @unittest.skipUnless(os.name == "nt" and Path("dist/stub_browser.exe").is_file(),
                         "需要先构建轻量启动器")
    def test_windows_build_with_icon(self):
        with RetryTemporaryDirectory() as temp, patch.dict(os.environ, {"LOCALAPPDATA": temp}):
            root = Path(temp)
            html, icon, output = root / "page.html", root / "icon.png", root / "demo.exe"
            html.write_text("<h1>Hello</h1>", encoding="utf-8")
            icon.write_bytes(png_icon())
            self.assertTrue(builder.do_build(str(html), str(output), "示例", 800, 600,
                                             False, False, lambda _: None, str(icon), True))
            cfg, _ = stub.inspect_package(payload.read(output))
            self.assertEqual(cfg["title"], "示例")
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.LoadLibraryExW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
            kernel.LoadLibraryExW.restype = ctypes.c_void_p
            kernel.FindResourceW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
            kernel.FindResourceW.restype = ctypes.c_void_p
            kernel.FindResourceExW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ushort]
            kernel.FindResourceExW.restype = ctypes.c_void_p
            kernel.LoadResource.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            kernel.LoadResource.restype = ctypes.c_void_p
            kernel.LockResource.argtypes = [ctypes.c_void_p]
            kernel.LockResource.restype = ctypes.c_void_p
            kernel.SizeofResource.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            kernel.SizeofResource.restype = ctypes.c_uint32
            kernel.FreeLibrary.argtypes = [ctypes.c_void_p]
            handle = kernel.LoadLibraryExW(str(output), None, 2)
            self.assertTrue(handle)
            try:
                self.assertTrue(kernel.FindResourceW(handle, 1, 14))
                resource = kernel.FindResourceExW(handle, 3, 1, 0)
                self.assertTrue(resource)
                address = kernel.LockResource(kernel.LoadResource(handle, resource))
                self.assertEqual(ctypes.string_at(address, kernel.SizeofResource(handle, resource)), png_icon())
            finally:
                kernel.FreeLibrary(handle)


if __name__ == "__main__":
    unittest.main()
