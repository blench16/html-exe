# -*- mode: python ; coding: utf-8 -*-
import os
a = Analysis(
    ['stub_browser.py'],
    pathex=[], binaries=[], datas=[], hiddenimports=[],
    hookspath=[], hooksconfig={}, runtime_hooks=[],
    excludes=['webview', 'pythonnet', 'clr', 'tkinter', 'PyQt5', 'PyQt6',
              'PySide2', 'PySide6', 'numpy', 'pandas', 'PIL'],
    noarchive=False, optimize=1,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [], name='stub_browser',
    icon=os.path.join(SPECPATH, 'assets', 'app-default.ico'),
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
    console=False,
)
