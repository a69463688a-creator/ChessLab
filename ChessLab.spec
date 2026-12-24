# -*- mode: python ; coding: utf-8 -*-
from datetime import date
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable,
    VarFileInfo, VarStruct, VSVersionInfo,
)

app_name = 'ChessLab'
today = date.today()
build_version = (today.year, today.month, today.day, 0)
windows_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=build_version, prodvers=build_version),
    kids=[
        StringFileInfo([StringTable('080404B0', [
            StringStruct('FileDescription', app_name + ' · 国际象棋分析'),
            StringStruct('FileVersion', '.'.join(map(str, build_version))),
            StringStruct('InternalName', app_name),
            StringStruct('OriginalFilename', app_name + '.exe'),
            StringStruct('ProductName', app_name),
            StringStruct('ProductVersion', '.'.join(map(str, build_version))),
        ])]),
        VarFileInfo([VarStruct('Translation', [2052, 1200])]),
    ],
)


a = Analysis(
    ['studio.py'],
    pathex=[],
    binaries=[],
    datas=[],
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
    name=app_name,
    version=windows_info,
    icon='web/logo.ico',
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
)
