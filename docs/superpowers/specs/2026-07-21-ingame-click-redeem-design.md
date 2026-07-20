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
| input | (384, 580) | (0.300, 0.806) |
| submit | (384, 650) | (0.300, 0.903) |
| collect_all_sidebar | (1056, 670) | (0.825, 0.931) |
| collect_all_fullscreen | (640, 685) | (0.500, 0.951) |
| done | (640, 640) | (0.500, 0.889) |

OCR ROI（相对矩形 left, top, right, bottom）：
- `error_band`: (0.172, 0.694)–(0.430, 0.757)
- `wait_band`: (0.250, 0.500)–(0.750, 0.850)
- `anomaly_band`: (0.150, 0.200)–(0.850, 0.900)

## 流程
前置：用户已停在 SHOP → REDEEM。

单码：点击 input → 清空粘贴 → submit → OCR error_band → FAILED / DUPLICATE / 记入 pending。
批量：pending ≥ BATCH_SIZE（默认 10）或列表结束且 pending>0 → 侧栏 COLLECT ALL → 等待 REDEEMING/Loading 消失 → 全屏 COLLECT ALL → DONE → pending 全部记 SUCCESS。

流程外：未知 OCR 文案或等待超时 → `anomaly_log.txt` + 截图，短等后继续；仅 Stop / Failsafe 中断。

## 调试
主窗口：步骤、pending/N、当前 code、最近 OCR、anomaly 计数；可选详细调试日志。
调试窗：抓客户区截图、叠加点击点与 ROI、探针移动/点击、单 ROI OCR 试跑、打开 debug 目录。

## 实现与使用
配置见 `config.py` 的 `CLICK_POINTS` / `OCR_ROIS`。运行时打开游戏并停在 REDEEM，粘贴 code 列表后点「开始兑换」。标定偏差时改配置中的相对值，并用调试窗探针确认。
