# Unity 端内定点点击兑换设计

> 请注意本文档由LLM AI生成

## 概述
现有实现同时保留网页兑换与游戏内兑换，游戏路径依赖 OCR 找按钮、多尺度模板与逐条领取，标定成本高且流程与实机「最多攒 10 码再 COLLECT」不一致。本设计将工具收窄为 **仅 Unity 端内兑换**：以 1280×720 客户区相对坐标定点点击为主，轻量 OCR 只做错误/状态识别与查错落盘；按可配置批量领取，流程外异常记录后不中断。

## 设计思路
核心矛盾是「分辨率与 UI 漂移」和「实现复杂度」。端内按钮位置在固定分辨率下稳定，用相对坐标点击比模板匹配更直接；错误文案出现在输入框上方固定带状区域，局部 OCR 即可分类。领取是独立状态链（侧栏 COLLECT ALL → REDEEMING 等待 → 全屏 COLLECT ALL → DONE），应与「提交单码」分离，用 pending 计数驱动批量。

```
┌─────────────────────────────────────────────────────┐
│ RedeemApp (Tk)                                      │
│  codes | start/stop | status panel | log | results  │
└──────────────────────────┬──────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────┐
│ GameRedeemFlow                                      │
│  submit_one → classify → pending[] → collect_batch  │
└───────┬─────────────────────────────┬───────────────┘
        │                             │
        ▼                             ▼
┌───────────────────┐       ┌─────────────────────────┐
│ click_at(rel)     │       │ ocr_roi + classify      │
│ anomaly log/shot  │       │ DebugWindow overlay     │
└───────────────────┘       └─────────────────────────┘
```

## 相对坐标（基准 client 1280×720）

| 元素 | 像素约值 | 相对 (x,y) |
|------|----------|------------|
| input | (376, 553) | (0.294, 0.768) |
| submit | (384, 609) | (0.300, 0.846) |
| collect_all_sidebar | (1052, 652) | (0.822, 0.905) |
| collect_all_fullscreen | (640, 685) | (0.500, 0.951) |
| done | (640, 640) | (0.500, 0.889) |

OCR ROI（相对矩形 left, top, right, bottom）：
- `error_band`: (0.122, 0.694)–(0.483, 0.743) — status/error，成功时应仅为 SCANNED
- `input_band`: (0.122, 0.745)–(0.483, 0.795)
- `rewards_band`: (0.687, 0.279)–(0.790, 0.399)
- `wait_band`: (0.250, 0.500)–(0.750, 0.850)
- `anomaly_band`: (0.150, 0.200)–(0.850, 0.900)

## 流程
前置：用户已停在 SHOP → REDEEM。

单码：点击 input → 清空粘贴 → 记录 rewards OCR 基线 → submit → 轮询 error_band。空 OCR 记 anomaly 并重试，不视为成功；`FAILED` / `DUPLICATE` 直接返回。入队（`PENDING`）需 UI 确认（任一即可）：输入已清空且 status 区仅为 `SCANNED`，或 REWARDS 区 OCR 相对基线发生变化。超时无确认则 anomaly + `ERROR`，不入队。
批量：pending ≥ BATCH_SIZE（默认 10）或列表结束且 pending>0 → 侧栏 COLLECT ALL → 等待 REDEEMING/Loading 消失 → 全屏 COLLECT ALL → DONE → 确认回到 REDEEM（`ENTER YOUR CODE` / `SCANNED`）后再整批记 SUCCESS，否则记 `UNCOLLECTED`。详见 `2026-07-21-collect-confirm-uncollected-design.md`。
流程外：未知 OCR 文案、空 OCR 重试或等待/入队超时 → `anomaly_log.txt` + 截图，短等后继续；Stop / Failsafe 立刻停，已入队 pending 冲刷为 `UNCOLLECTED`（不自动领取）。

## 调试
主窗口：步骤、pending/N、当前 code、最近 OCR、anomaly 计数；可选详细调试日志。
调试窗：抓客户区截图、叠加点击点与 ROI、探针移动/点击、单 ROI OCR 试跑、打开 debug 目录。

## 实现与使用
配置见 `config.py` 的 `CLICK_POINTS` / `OCR_ROIS`。运行时打开游戏并停在 REDEEM，粘贴 code 列表后点「开始兑换」。标定偏差时改配置中的相对值，并用调试窗探针确认。
