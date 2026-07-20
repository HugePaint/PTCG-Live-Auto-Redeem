# 领取确认与 UNCOLLECTED 冲刷设计

> 请注意本文档由LLM AI生成

## 概述
端内定点点击兑换已能提交并批量领取，但领取链在点完 DONE 后直接把整批标为 `SUCCESS`，缺少「是否回到 REDEEM」的确认；Stop / Failsafe 时已入队的 `pending` 既不领取也不落成明确终态。本文在不改变点击顺序与 16:9 相对坐标前提的情况下，补上领取后的 UI 确认，并用新状态 `UNCOLLECTED` 表达「已提交未确认领完」；同时把已脱离主路径的双模式代码迁入可追踪的 `deprecated/`，补最短 README。

## 设计思路
核心矛盾是「点击跑完」与「业务成功」不等价，以及「立刻停止」与「队列半成品」的张力。领取确认只复用提交侧已有的英文文案信号（回到 REDEEM：`ENTER YOUR CODE` 或仅为 `SCANNED`），不重新引入模板匹配。停止策略选立即停、不自动领取：已入队码统一冲刷为 `UNCOLLECTED`，与领取确认失败共用同一终态，避免 `STOPPED` / `ERROR` 语义分裂。游戏客户区固定 16:9，分辨率问题仅通过建议 1280×720 标定解决，不做宽高比自适应。

```
┌──────────────────────────────────────────────────────┐
│ RedeemApp                                            │
│  Stop/Failsafe → flush_pending_uncollected()         │
└──────────────────────────┬───────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────┐
│ GameRedeemFlow                                       │
│  submit_one → pending[]                              │
│       │                                              │
│       ▼                                              │
│  collect_batch: clicks → confirm back on REDEEM      │
│       │ yes → SUCCESS     │ no/timeout → UNCOLLECTED │
└──────────────────────────────────────────────────────┘
```

## 领取确认
点击顺序保持不变：侧栏 COLLECT ALL → 等待 redeeming 消失 → 全屏 COLLECT ALL → DONE。
DONE 之后新增确认轮询，超时默认 `COLLECT_CONFIRM_TIMEOUT = 8s`，间隔复用 `STATUS_POLL_INTERVAL`。
确认成功（任一即可）：
- `input_band` 满足 `is_input_cleared`（含 `ENTER YOUR CODE` 等现有 hints）
- `error_band` 满足 `is_scanned_only`
确认成功 → 整批 `SUCCESS`；超时未确认 → 整批 `UNCOLLECTED`，写 anomaly + 截图，不标成功。
领取链点击异常仍记 anomaly；验证失败与用户停止统一用 `UNCOLLECTED`，不引入第二套「半领完」状态。

## 停止与 UNCOLLECTED
`STOPPED` 仅表示该码尚未 submit / 未入队即停。
凡已在 `pending` 中的码：
- 用户 Stop 或 Failsafe：立刻停，不跑领取；调用 `flush_pending_uncollected()`，detail 区分「用户停止」/「failsafe」
- 领取中途 Stop：整批 `UNCOLLECTED`（不再对已点领取批次使用 `STOPPED`）
- 领取确认超时：整批 `UNCOLLECTED`
`UNCOLLECTED` 写入 `results.txt` 与 `failed_codes.txt`，状态栏单独计数；**不**从输入框删除，便于人工领取或重跑。`PENDING` 行通过现有 `update_result_row` 升级为终态。

## 废弃代码与文档
主路径继续只用 `GameRedeemFlow`。下列内容迁入 `deprecated/`（并附 `deprecated/README.md` 标明应用不加载）：
- `backends/`
- `templates/web/`
- `vision/multiscale.py`
- `tests/test_multiscale.py`、`tests/test_backend_factory.py`
调整 `.gitignore`：取消对整棵 `deprecated/` 的忽略，使归档可进版本库。
根目录新增短 `README.md`：安装运行、英文客户端、已在 REDEEM、建议 1280×720（固定 16:9）、调试窗标定、failsafe、状态含 `UNCOLLECTED`、`deprecated/` 勿用、一句自用风险提示。
`2026-07-20` 设计/计划文首加「已废弃」引用，指向 `2026-07-21-ingame-click-redeem-design.md` 与本文；`2026-07-21` 点击兑换设计中批量领取一句改为「DONE 后确认回到 REDEEM 再标 SUCCESS」。

## 测试
TDD 覆盖：
- `collect_batch` 确认成功 → `SUCCESS`
- `collect_batch` 超时无确认 → `UNCOLLECTED`
- `flush_pending_uncollected` 清空 pending 且状态正确
- 主循环 Stop：有 pending 时不调用 collect，只 flush

## 非目标
不改宽高比/多分辨率自适应；不恢复网页兑换；不改变领取点击坐标本身。
