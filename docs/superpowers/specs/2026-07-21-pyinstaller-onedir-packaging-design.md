# PyInstaller onedir 打包设计

> 请注意本文档由LLM AI生成

## 概述
自用分发需要可双击运行的成品，同时希望体积尽量小。项目主路径依赖 PaddleOCR tiny + ONNX Runtime，OCR 必然占体积大半，因此选择文件夹分发（onedir）而非单文件 exe：总体积通常更小、启动更快，且便于把用户数据写在 exe 旁。本文约定用 PyInstaller 打完整 OCR 包，并靠排除未使用依赖与预置 tiny 模型控制体积。

## 设计思路
核心矛盾是「完整 OCR 可用」与「成品体积」。主窗口只走 `app.py` → `main_window` → `game_flow` → `vision.ocr`，不加载 `backends/`、`vision.multiscale`（OpenCV）与测试栈；打包时显式排除这些路径，避免把 OpenCV / pytest 等拖进 `_internal`。OCR 侧保持现有配置：`engine=onnxruntime`、`PP-OCRv6_tiny_det` / `PP-OCRv6_tiny_rec`、CPU；构建阶段预拉模型进包，避免用户首次运行再下载。UPX 在本机可用时启用，不可用则跳过，不作为硬依赖。

```
┌──────────────────────────────────────────────────────┐
│ build.ps1                                            │
│  pip install pyinstaller (+ optional UPX)            │
│  pyinstaller ptcg_live_auto_redeem.spec              │
└──────────────────────────┬───────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────┐
│ dist/PTCG-Live-Auto-Redeem/                          │
│  PTCG-Live-Auto-Redeem.exe                           │
│  _internal/  (runtime + paddleocr tiny + onnxruntime)│
│  (cwd) results / failed_codes / layout_override      │
└──────────────────────────────────────────────────────┘
```

## 产物形态
输出目录为 `dist/PTCG-Live-Auto-Redeem/`：
- 入口：`PTCG-Live-Auto-Redeem.exe`（`console=False`，无控制台黑窗）
- 依赖与模型：`_internal/`
- 可选：构建后附带简短运行说明；若仓库已有 `layout_override.json`，可复制到 exe 旁作为默认标定
运行时写入的 `results.txt`、`failed_codes.txt`、`anomaly_log.txt`、`debug_screenshots/`、`layout_override.json` 均使用相对路径，落在 **启动时的工作目录**（约定用户从 exe 所在目录启动），不写入 `_internal`。
`config.get_base_dir()` 已支持 `sys.frozen` / `sys._MEIPASS`；打包资源（若后续需要随包只读资源）走 `_MEIPASS`，用户可写数据继续走相对路径。当前主路径兑换不依赖 `templates/`，因此 **不** 把 `templates/`、`In-game screenshots*`、`docs/`、`tests/` 打进包。

## 构建配置
新增：
- `ptcg_live_auto_redeem.spec`：Analysis 入口 `app.py`；`datas` 仅包含 OCR 运行真正需要的 paddleocr/paddlex 模型与资源（以构建机上已安装包内路径为准，或构建脚本预下载后收集）；`excludes` 至少包含 `pytest`、`backends`、相关测试与明显未用的大型库（如 `cv2` / `opencv`、GPU 相关 paddle 栈若被拉入则排除）
- `build.ps1`：安装/确认 `pyinstaller` → 可选检测 UPX → 执行 spec → 打印 `dist/PTCG-Live-Auto-Redeem` 总大小；可选打 zip 便于拷贝
体积控制优先级：
1. 只分析主路径模块，避免无用 import 把 OpenCV 等拉进来
2. excludes + 不收集 docs/tests/screenshots/templates
3. 仅 tiny 检测/识别模型，不附带多余语言包或 GPU 运行时
4. 本机有 UPX 则 `upx=True`，否则关闭

## 验收
- 在干净目录解压/复制成品后，双击 exe 能打开主窗口
- 在游戏停在 `SHOP → REDEEM` 时可跑通至少一次提交与状态 OCR（SUCCESS / DUPLICATE / FAILED 任一可观测即可）
- `layout_override.json` 可在 exe 旁读写；调试窗保存不写进 `_internal`
- 构建日志或脚本输出成品目录体积；排除清单生效后目录中不应出现 `opencv`/`cv2` 与 `pytest` 主体
业务逻辑除为 frozen 路径必要的微调外不做功能改动。
