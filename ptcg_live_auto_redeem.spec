# -*- mode: python ; coding: utf-8 -*-
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

block_cipher = None
ROOT = Path(SPECPATH).resolve()
HOME = Path.home()
DET = HOME / ".paddlex" / "official_models" / "PP-OCRv6_tiny_det_onnx"
REC = HOME / ".paddlex" / "official_models" / "PP-OCRv6_tiny_rec_onnx"

datas = []
for src_dir, dest_name in (
    (DET, "PP-OCRv6_tiny_det_onnx"),
    (REC, "PP-OCRv6_tiny_rec_onnx"),
):
    for name in ("inference.onnx", "inference.json", "inference.yml"):
        f = src_dir / name
        if f.is_file():
            datas.append(
                (str(f), os.path.join(".paddlex", "official_models", dest_name))
            )

binaries = []
hiddenimports = [
    "onnxruntime",
    "numpy",
    "PIL",
    "pyautogui",
    "pygetwindow",
    "pyperclip",
    "tkinter",
]

for pkg in ("paddleocr", "paddlex", "onnxruntime"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

excludes = [
    "pytest",
    "_pytest",
    "py",
    "backends",
    "vision.multiscale",
    "matplotlib",
    "scipy",
    "torch",
    "paddle",
    "IPython",
    "notebook",
]

a = Analysis(
    [str(ROOT / "app.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PTCG-Live-Auto-Redeem",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="PTCG-Live-Auto-Redeem",
)
