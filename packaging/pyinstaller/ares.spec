# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules, copy_metadata

block_cipher = None
root = Path(SPECPATH).resolve().parents[1]

datas = []
try:
    datas += copy_metadata('ares-devtool')
except Exception:
    try:
        datas += copy_metadata('ares_devtool')
    except Exception:
        pass

hiddenimports = []
hiddenimports += collect_submodules('ares_devtool.commands')
hiddenimports += collect_submodules('ares_devtool.core')
hiddenimports += collect_submodules('ares_devtool.utils')

a = Analysis(
    [str(Path(SPECPATH) / 'entry.py')],
    pathex=[str(root / 'src')],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='ares',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)
