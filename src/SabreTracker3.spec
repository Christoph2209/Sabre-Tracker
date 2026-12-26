# -*- mode: python ; coding: utf-8 -*-
# Build from src/ with: pyinstaller SabreTracker3.spec
# No API key file is bundled: the app reads it at runtime from a file next to the .exe.


a = Analysis(
    ['sabre_tracker/__main__.py'],
    pathex=['.'],
    binaries=[],
    datas=[('icon.png', 'src')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='SabreTracker3',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['favicon.ico'],
)
