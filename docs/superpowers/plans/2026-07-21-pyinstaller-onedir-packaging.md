# PyInstaller onedir Packaging Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce a folder distributable `dist/PTCG-Live-Auto-Redeem/` with full PaddleOCR tiny OCR, minimized by excluding unused stacks and bundling only tiny ONNX models.

**Architecture:** PyInstaller onedir entry `app.py`. Before any PaddleX import, set `PADDLE_PDX_CACHE_HOME` to a bundled `.paddlex` under `_MEIPASS` so offline OCR works. Spec excludes pytest/backends/docs/tests/screenshots; OpenCV stays because PaddleOCR imports it.

**Tech Stack:** Python 3.11, PyInstaller, paddleocr + onnxruntime (CPU), PP-OCRv6 tiny det/rec, PowerShell `build.ps1`, optional UPX.

## Global Constraints

- Deliverable: onedir folder `dist/PTCG-Live-Auto-Redeem/` (not onefile)
- OCR: full, `engine=onnxruntime`, models `PP-OCRv6_tiny_det` / `PP-OCRv6_tiny_rec`, CPU
- Do not bundle: `tests/`, `docs/`, `In-game screenshots*`, `templates/`, `backends/` as app code
- User-writable files stay relative to cwd: `results.txt`, `failed_codes.txt`, `layout_override.json`, `debug_screenshots/`
- `console=False` for the exe
- Prefer small size; UPX only if present on PATH
- Platform: Windows

---

### Task 1: Frozen OCR cache bootstrap

**Files:**
- Modify: `app.py`
- Modify: `config.py` (only if a shared helper is cleaner; prefer `app.py` early bootstrap)
- Test: `tests/test_packaging_bootstrap.py`

**Interfaces:**
- Consumes: `sys.frozen`, `sys._MEIPASS` (PyInstaller)
- Produces: `configure_runtime_env()` — sets `PADDLE_PDX_CACHE_HOME` when frozen to `Path(sys._MEIPASS) / ".paddlex"` before OCR imports; no-op when not frozen if env already set

- [ ] **Step 1: Write the failing test**

```python
# tests/test_packaging_bootstrap.py
from __future__ import annotations

import os
from pathlib import Path


def test_configure_runtime_env_sets_paddlex_cache(monkeypatch, tmp_path: Path):
    meipass = tmp_path / "meipass"
    meipass.mkdir()
    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setattr("sys._MEIPASS", str(meipass), raising=False)
    monkeypatch.delenv("PADDLE_PDX_CACHE_HOME", raising=False)

    from app import configure_runtime_env

    configure_runtime_env()
    assert Path(os.environ["PADDLE_PDX_CACHE_HOME"]) == meipass / ".paddlex"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_packaging_bootstrap.py -v`
Expected: FAIL — `configure_runtime_env` not defined / import error

- [ ] **Step 3: Minimal implementation**

In `app.py`, add at top (after stdlib imports, before local OCR-touching imports if any) and call from `main()` first line:

```python
import os
import sys
from pathlib import Path


def configure_runtime_env() -> None:
    """Point PaddleX model cache at bundled models when frozen."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        cache = Path(sys._MEIPASS) / ".paddlex"
        os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(cache))


def main():
    configure_runtime_env()
    ensure_dpi_awareness()
    ...
```

Keep existing imports; ensure `configure_runtime_env()` runs before any code path that imports `paddleocr` / `paddlex` (current `vision.ocr` lazy-import is fine if bootstrap runs first in `main`).

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_packaging_bootstrap.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add app.py tests/test_packaging_bootstrap.py
git commit -m "feat: set PaddleX cache home when frozen for packaging"
```

---

### Task 2: PyInstaller spec + build script

**Files:**
- Create: `ptcg_live_auto_redeem.spec`
- Create: `build.ps1`
- Create: `packaging/README-运行说明.txt` (short Chinese run notes copied next to exe)

**Interfaces:**
- Consumes: `app.py` entry; builder machine cache `%USERPROFILE%\.paddlex\official_models\PP-OCRv6_tiny_det_onnx` and `PP-OCRv6_tiny_rec_onnx`
- Produces: onedir under `dist/PTCG-Live-Auto-Redeem/`; datas map models to `.paddlex/official_models/...` inside `_MEIPASS`

- [ ] **Step 1: Ensure models exist on build machine**

Run (PowerShell):

```powershell
python -c "from paddleocr import PaddleOCR; PaddleOCR(text_detection_model_name='PP-OCRv6_tiny_det', text_recognition_model_name='PP-OCRv6_tiny_rec', engine='onnxruntime', device='cpu', use_doc_orientation_classify=False, use_doc_unwarping=False, use_textline_orientation=False); print('ok')"
Test-Path "$env:USERPROFILE\.paddlex\official_models\PP-OCRv6_tiny_det_onnx\inference.onnx"
Test-Path "$env:USERPROFILE\.paddlex\official_models\PP-OCRv6_tiny_rec_onnx\inference.onnx"
```

Expected: `ok` and both `True`. If missing, the PaddleOCR init downloads them.

- [ ] **Step 2: Write `ptcg_live_auto_redeem.spec`**

```python
# -*- mode: python ; coding: utf-8 -*-
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files

block_cipher = None
ROOT = Path(SPECPATH).resolve()
HOME = Path.home()
DET = HOME / ".paddlex" / "official_models" / "PP-OCRv6_tiny_det_onnx"
REC = HOME / ".paddlex" / "official_models" / "PP-OCRv6_tiny_rec_onnx"

datas = []
# Bundle only inference artifacts (skip .cache / README)
for src_dir, dest_name in (
    (DET, "PP-OCRv6_tiny_det_onnx"),
    (REC, "PP-OCRv6_tiny_rec_onnx"),
):
    for name in ("inference.onnx", "inference.json", "inference.yml"):
        f = src_dir / name
        if f.is_file():
            datas.append((str(f), os.path.join(".paddlex", "official_models", dest_name)))

# paddlex/paddleocr package data (configs, ymls, etc.)
for pkg in ("paddleocr", "paddlex"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas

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

# Merge collect_all binaries/hidden for OCR pkgs
for pkg in ("paddleocr", "paddlex", "onnxruntime"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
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
    "paddle",  # full PaddlePaddle if present; we use onnxruntime engine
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
```

If `collect_all` duplicates model datas excessively, trim after first successful build — do not leave placeholders; fix in the same task by removing duplicate `collect_all` for packages already covered if Analysis warns, preferring functional OCR over theoretical minimum on the first green build, then prune in Task 3.

- [ ] **Step 3: Write `packaging/README-运行说明.txt`**

```
PTCG Live Auto Redeem — 运行说明

1. 打开游戏，停在 SHOP → REDEEM（英文 UI，建议客户区 1280×720，16:9）
2. 双击 PTCG-Live-Auto-Redeem.exe
3. 粘贴兑换码（每行一个），点「开始兑换」
4. 紧急停止：鼠标移到屏幕左上角，或点「停止」

结果文件写在本程序所在目录：results.txt / failed_codes.txt
标定文件 layout_override.json 也写在本目录（可用菜单调试窗调整）
```

- [ ] **Step 4: Write `build.ps1`**

```powershell
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

python -m pip install -U pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller

# Warm OCR models into %USERPROFILE%\.paddlex
python -c "from paddleocr import PaddleOCR; PaddleOCR(text_detection_model_name='PP-OCRv6_tiny_det', text_recognition_model_name='PP-OCRv6_tiny_rec', engine='onnxruntime', device='cpu', use_doc_orientation_classify=False, use_doc_unwarping=False, use_textline_orientation=False); print('models ready')"

if (Get-Command upx -ErrorAction SilentlyContinue) {
    Write-Host "UPX found — compression enabled in spec"
} else {
    Write-Host "UPX not on PATH — PyInstaller will skip compression if UPX missing"
}

if (Test-Path dist) { Remove-Item -Recurse -Force dist }
if (Test-Path build) { Remove-Item -Recurse -Force build }

python -m PyInstaller --noconfirm ptcg_live_auto_redeem.spec

$out = Join-Path $PSScriptRoot "dist\PTCG-Live-Auto-Redeem"
Copy-Item "packaging\README-运行说明.txt" $out -Force
if (Test-Path "layout_override.json") {
    Copy-Item "layout_override.json" $out -Force
}

$bytes = (Get-ChildItem $out -Recurse -File | Measure-Object Length -Sum).Sum
Write-Host ("Output: {0}" -f $out)
Write-Host ("Size: {0:N1} MB" -f ($bytes / 1MB))

# Sanity: no pytest tree; models present
$models = Join-Path $out "_internal\.paddlex\official_models"
if (-not (Test-Path (Join-Path $models "PP-OCRv6_tiny_det_onnx\inference.onnx"))) {
    throw "Missing bundled det model"
}
if (-not (Test-Path (Join-Path $models "PP-OCRv6_tiny_rec_onnx\inference.onnx"))) {
    throw "Missing bundled rec model"
}
Write-Host "Bundle checks OK"
```

- [ ] **Step 5: Commit**

```bash
git add ptcg_live_auto_redeem.spec build.ps1 packaging/README-运行说明.txt
git commit -m "chore: add PyInstaller onedir spec and build script"
```

---

### Task 3: Build, prune, verify size

**Files:**
- Modify: `ptcg_live_auto_redeem.spec` (only if first build fails or is bloated by obvious unused trees)
- Optional create: `dist/PTCG-Live-Auto-Redeem.zip` (artifact; do not commit zip)

**Interfaces:**
- Consumes: Task 2 artifacts
- Produces: working `dist/PTCG-Live-Auto-Redeem/PTCG-Live-Auto-Redeem.exe`

- [ ] **Step 1: Run build**

Run: `powershell -ExecutionPolicy Bypass -File .\build.ps1`
Expected: finishes without throw; prints size; Bundle checks OK

- [ ] **Step 2: Verify exclusions and launch**

```powershell
$out = "dist\PTCG-Live-Auto-Redeem"
# pytest should not appear as a top-level package dir
Get-ChildItem "$out\_internal" -Directory | Where-Object { $_.Name -match 'pytest|_pytest' }
# launch smoke (GUI)
Start-Process "$out\PTCG-Live-Auto-Redeem.exe"
```

Expected: no pytest dirs (or empty filter); window opens. Close window manually.

If Analysis pulled huge unused trees (e.g. full `paddle` GPU wheel), add them to `excludes` and rebuild once. Do **not** exclude `cv2` — PaddleOCR imports it.

- [ ] **Step 3: Zip for copy (optional local artifact)**

```powershell
Compress-Archive -Path "dist\PTCG-Live-Auto-Redeem\*" -DestinationPath "dist\PTCG-Live-Auto-Redeem.zip" -Force
(Get-Item "dist\PTCG-Live-Auto-Redeem.zip").Length / 1MB
```

- [ ] **Step 4: Commit only source/script fixes from pruning**

If spec/build.ps1 changed:

```bash
git add ptcg_live_auto_redeem.spec build.ps1
git commit -m "chore: prune PyInstaller bundle for smaller onedir"
```

Do not commit `dist/`, `build/`, or `.zip`. Ensure `.gitignore` already covers `build/` and `dist/` (it does).

---

### Task 4: Manual OCR smoke checklist

**Files:** none (manual)

- [ ] **Step 1: Run packaged exe against game**

1. Copy/use `dist/PTCG-Live-Auto-Redeem/`
2. Open PTCG Live at SHOP → REDEEM
3. Paste one known-bad or already-used code if available
4. Start redeem; confirm UI status becomes DUPLICATE / FAILED / SUCCESS / PENDING path observable
5. Confirm `results.txt` appears beside exe

Expected: OCR path works offline (no model download prompt / network required for models).

- [ ] **Step 2: Record final size in commit message or leave in build log**

No code commit required if Task 3 already committed. If README should mention build:

- Modify: `README.md` — add short section:

```markdown
## 打包（Windows）

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

产物在 `dist/PTCG-Live-Auto-Redeem/`（含完整 OCR tiny 模型）。
```

```bash
git add README.md
git commit -m "docs: note Windows onedir build command"
```

---

## Spec coverage

| Spec item | Task |
|-----------|------|
| onedir folder layout | Task 2–3 |
| Full OCR tiny + onnxruntime | Task 2 model warm + datas |
| Exclude backends/opencv-as-app-path/tests/docs/screenshots | Task 2 excludes + no datas for those |
| User files beside exe | unchanged relative paths; Task 4 verify |
| `get_base_dir` / frozen | existing + Task 1 cache env |
| UPX optional | Task 2 build.ps1 note + spec `upx=True` |
| Size report | Task 2–3 build.ps1 |
| Acceptance launch + OCR | Task 3–4 |

## Note on OpenCV size

PaddleOCR imports `cv2` (~150MB). Spec excludes unused *app* OpenCV usage (`vision.multiscale`) but cannot drop `cv2` from the OCR runtime without replacing the OCR engine. Size wins come from tiny models, excluding pytest/torch/paddle/matplotlib, onedir vs onefile, and optional UPX.
