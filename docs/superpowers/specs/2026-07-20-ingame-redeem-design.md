# In-Game Redeem Mode Design

> 请注意本文档由LLM AI生成
>
> **已废弃：** 双模式后端设计已由端内定点点击取代。现行说明见 `2026-07-21-ingame-click-redeem-design.md` 与 `2026-07-21-collect-confirm-uncollected-design.md`。

## 概述
现有工具只支持官网兑换页（浏览器 + 图像模板）。需要在同一应用内增加「游戏内兑换」模式：用户打开 PTCG Live（Unity）并停留在 `SHOP → REDEEM` 后，脚本自动输入 code、提交并领取奖励。网页模式保留；默认进入游戏内模式。游戏内模式需尽量减少分辨率/缩放变化时重截模板的成本。

## 目标与非目标
### 目标
- UI 可在「网页兑换 / 游戏内兑换」间切换，默认 **游戏内兑换**
- 共用 code 列表、运行循环、结果表、日志
- 游戏内：OCR 锚点 + 相对坐标为主，少量多尺度模板为辅
- 游戏内状态：先匹配可配置提示文案 → 再看 REWARDS / COLLECT ALL → 超时
- 网页：现有模板流程基本不变（含失败 F5 刷新）
### 非目标
- 不自动导航到 `SHOP → REDEEM`
- 不对网页模式做分辨率自适应重构
- 不使用内存注入 / 协议破解
- 第一版不做完整 OCR 调试 UI（图像调试菜单可后续扩展）

## 架构
采用 **RedeemBackend 策略接口 + 共用运行循环**：

```
┌─────────────────────────────────────────────────────┐
│ RedeemApp (Tkinter)                                 │
│  mode selector | code list | start/stop | log/table │
└──────────────────────────┬──────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────┐
│ Shared run loop                                     │
│  backend.find_window → region → process_code loop   │
└──────────────────────────┬──────────────────────────┘
                           │
            ┌──────────────┴──────────────┐
            ▼                             ▼
┌─────────────────────┐         ┌─────────────────────┐
│ WebRedeemBackend    │         │ GameRedeemBackend   │
│ existing templates  │         │ OCR + relative +    │
│ + F5 on failure     │         │ multi-scale templates│
└─────────────────────┘         └─────────────────────┘
```

### Backend 接口（约定）
每个 backend 提供：
- `name: str` — `"web"` / `"game"`
- `default_window_keyword: str`
- `find_window(keyword: str)` — 返回可激活窗口对象
- `get_search_region(window) -> tuple[int,int,int,int]`
- `process_code(code: str, region) -> tuple[str, str]` — `(status, detail)`
- `on_non_success(code: str, status: str, region) -> None` — 网页 F5；游戏截图等待、不刷新

共用状态字符串：`SUCCESS` / `FAILED` / `DUPLICATE` / `TIMEOUT` / `ERROR` / `STOPPED` / `RECAPTCHA`（仅网页可能出现）。

## UI 与模式切换
- 顶部增加模式下拉：`游戏内兑换` / `网页兑换`，**默认游戏内兑换**
- 切换模式时自动填入该模式默认窗口标题关键字，仍允许手动修改
- 运行中禁止切换模式（按钮/下拉 disabled，或切换时提示先停止）
- 开始游戏模式时写日志提示：请确认已停在 `SHOP → REDEEM`
- 图像调试、结果统计、失败写入逻辑保持共用

默认窗口关键字建议：
- 网页：`Redeem Pokémon TCG Live Codes`（现有）
- 游戏：`Pokémon TCG Live`（可配置）

## 游戏内流程
前置：用户已在 `SHOP → REDEEM`。

单条 code：
1. 激活游戏窗口，计算搜索区域
2. 定位输入区：OCR `ENTER YOUR CODE` 优先；失败则用相对窗口比例坐标；再失败则用多尺度输入框模板
3. 清空输入 → 粘贴 code
4. 点击 `SUBMIT CODE`（OCR 优先，多尺度模板兜底）
5. 状态检测（见下）
6. 若成功且 `COLLECT ALL` 可点：点击领取，确认后返回 `SUCCESS`

### 状态检测顺序
1. **提示文案**（可配置列表，英文为主）：匹配到 invalid 类 → `FAILED`；already redeemed / duplicate 类 → `DUPLICATE`；可用 OCR 子串或小模板
2. **奖励面板**：检测到可领取奖励或 `COLLECT ALL` 从不可用变为可用 → 点击 → `SUCCESS`
3. **超时** → `TIMEOUT`

初始可配置文案示例（实机可增补，不要求第一版穷尽）：
- failed-like: `invalid`, `not valid`, `unable to redeem`
- duplicate-like: `already`, `already redeemed`, `previously redeemed`

## 分辨率与缩放策略（仅游戏模式）
- OCR 定位固定英文按钮/占位文案
- 锚点找到后，相关点击点用相对窗口宽高的比例偏移（配置项）
- 模板匹配用 OpenCV 多尺度搜索（例如 0.75–1.25，步长 0.05）
- OCR 不可用或失败时回退模板，不导致进程崩溃

网页模式不引入上述自适应，继续现有 `pyautogui.locate*` 流程。

## 配置与目录
### 模板目录
- `templates/web/` — 迁入现有网页模板，保持逻辑键名
- `templates/game/` — 游戏少量模板：`input_box`、`submit_button`、`collect_all`、可选状态图

### 配置项（`config.py` 或拆分的 mode 配置）
- 模式默认值、各模式窗口关键字
- 游戏：OCR 开关、Tesseract 路径（可选）、多尺度范围、相对坐标比例、状态文案列表、提交后等待、领取后等待、非成功等待
- 网页：保持现有常量；路径指向 `templates/web/`

### 依赖
- 现有：`pyautogui`、`pygetwindow`、`pyperclip`、`Pillow`
- 新增：`opencv-python`（多尺度匹配）；`pytesseract`（OCR，需本机安装 Tesseract；缺失时回退模板）

## 错误处理
- 找不到窗口：与现网一致，明确报错
- 定位失败：该 code `ERROR`/`TIMEOUT`，debug 截图，继续或按停止请求中止
- 游戏模式 `on_non_success`：不按 F5；保存截图；可配置短等待后下一条
- PyAutoGUI failsafe（鼠标移到角落）：终止任务，标记 `STOPPED`
- OCR/Tesseract 未安装：日志警告一次，全程模板回退

## 测试要点
### 自动化（纯逻辑）
- 文案分类：输入 OCR/提示字符串 → `FAILED` / `DUPLICATE` / 未知
- 相对坐标：给定 window/region 与比例 → 像素点在预期范围
- Backend 选择：默认 mode 为 game；切换后 default keyword 正确

### 手工
- 游戏：已在 REDEEM 页，批量成功 / 无效码 / 重复码 / 停止
- 不同窗口大小或 DPI 下，尽量不换模板仍能点到 Submit/Collect
- 网页：回归现有成功与失败刷新流程
- 运行中切换模式被阻止

## 文件职责（实现时）
- `backends/base.py` — 协议/基类
- `backends/web.py` — 现有 `automation.process_code` 迁入
- `backends/game.py` — 游戏流程
- `vision/ocr.py` — OCR 封装
- `vision/multiscale.py` — OpenCV 多尺度定位
- `vision/layout.py` — 相对坐标
- `automation.py` — 保留共用窗口/点击/粘贴工具，或薄封装转发
- `config.py` — 模式与路径
- `main_window.py` — 模式 UI + 共用循环调 backend
- `template_manager.py` — 支持按模式列出模板路径

## 决策记录
- 自动化方式：图像/OCR，不用 UI Automation / 注入
- 开始前：用户自行进入 REDEEM 页
- 状态：文案优先 + COLLECT ALL 回退 + 超时
- 自适应范围：仅游戏模式
- 结构：方案 2（Backend 策略）
- 默认模式：游戏内兑换
