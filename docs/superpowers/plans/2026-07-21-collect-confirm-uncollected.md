# Collect Confirm + UNCOLLECTED Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After DONE, confirm return to REDEEM before SUCCESS; flush pending as UNCOLLECTED on stop/confirm failure; archive dead dual-mode code and add a short README.

**Architecture:** Extend `GameRedeemFlow.collect_batch` with a post-DONE OCR confirm loop; add `flush_pending_uncollected()` for Stop/Failsafe; wire `main_window` status counts and terminal handling; move unused backends/templates/multiscale under tracked `deprecated/`.

**Tech Stack:** Python, pytest, existing PaddleOCR helpers (`is_input_cleared`, `is_scanned_only`), Tkinter UI.

## Global Constraints

- Fixed 16:9 client; no aspect-ratio adaptation work.
- Collect confirm uses English REDEEM signals only (ENTER YOUR CODE / SCANNED).
- Stop does not auto-collect; pending → `UNCOLLECTED`.
- Confirm timeout default 8s (`COLLECT_CONFIRM_TIMEOUT`).
- Spec: `docs/superpowers/specs/2026-07-21-collect-confirm-uncollected-design.md`.

---

### Task 1: Collect confirm + flush_pending_uncollected

**Files:**
- Modify: `config.py` — add `COLLECT_CONFIRM_TIMEOUT = 8.0`
- Modify: `game_flow.py` — confirm loop, UNCOLLECTED on stop/timeout, `flush_pending_uncollected`
- Test: `tests/test_collect_confirm.py`

**Interfaces:**
- Consumes: `is_input_cleared`, `is_scanned_only`, `INPUT_CLEARED_HINTS`, existing click/OCR helpers
- Produces:
  - `GameRedeemFlow.flush_pending_uncollected(reason: str) -> list[tuple[str, str, str]]`
  - `collect_batch()` returns `SUCCESS` or `UNCOLLECTED` (never SUCCESS without confirm; mid-collect stop → UNCOLLECTED)

- [ ] **Step 1: Write failing tests**

Create `tests/test_collect_confirm.py`:

```python
from __future__ import annotations

from game_flow import GameRedeemFlow


def _patch_collect(monkeypatch, flow: GameRedeemFlow, ocr_seq: list[str]):
    monkeypatch.setattr(flow, "click_named", lambda _n: (0, 0))
    monkeypatch.setattr(flow, "_wait_redeeming_clear", lambda: None)
    monkeypatch.setattr("game_flow.time.sleep", lambda _t: None)
    monkeypatch.setattr("game_flow.save_debug_screenshot", lambda *_a, **_k: "shot.png")
    monkeypatch.setattr("game_flow.append_anomaly", lambda *_a, **_k: None)
    seq = list(ocr_seq)

    def fake_ocr(name: str) -> str:
        if not seq:
            return ""
        text = seq.pop(0)
        flow.last_ocr_text = " ".join(text.split())
        return text

    monkeypatch.setattr(flow, "ocr_named", fake_ocr)


def test_collect_batch_success_when_back_on_redeem(monkeypatch):
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False)
    flow.pending_codes = ["A", "B"]
    # confirm loop: input_band then error_band each poll
    _patch_collect(monkeypatch, flow, ["ENTER YOUR CODE", "SCANNED"])
    results = flow.collect_batch()
    assert results == [
        ("A", "SUCCESS", "batch collect (2)"),
        ("B", "SUCCESS", "batch collect (2)"),
    ]
    assert flow.pending_codes == []


def test_collect_batch_uncollected_on_confirm_timeout(monkeypatch):
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False)
    flow.pending_codes = ["A"]
    monkeypatch.setattr("game_flow.COLLECT_CONFIRM_TIMEOUT", 0.01)
    monkeypatch.setattr("game_flow.STATUS_POLL_INTERVAL", 0)
    _patch_collect(monkeypatch, flow, ["", ""] * 20)
    results = flow.collect_batch()
    assert len(results) == 1
    assert results[0][0] == "A"
    assert results[0][1] == "UNCOLLECTED"
    assert flow.pending_codes == []


def test_collect_batch_stop_mid_chain_uncollected(monkeypatch):
    flow = GameRedeemFlow(
        (0, 0, 1280, 720),
        verbose=False,
        should_stop=lambda: True,
    )
    flow.pending_codes = ["A", "B"]
    _patch_collect(monkeypatch, flow, [])
    results = flow.collect_batch()
    assert all(s == "UNCOLLECTED" for _, s, _ in results)
    assert flow.pending_codes == []


def test_flush_pending_uncollected():
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False)
    flow.pending_codes = ["X", "Y"]
    results = flow.flush_pending_uncollected("用户停止")
    assert results == [
        ("X", "UNCOLLECTED", "用户停止"),
        ("Y", "UNCOLLECTED", "用户停止"),
    ]
    assert flow.pending_codes == []
```

- [ ] **Step 2: Run tests — expect FAIL**

Run: `python -m pytest tests/test_collect_confirm.py -v`
Expected: FAIL (import/attribute/behavior missing)

- [ ] **Step 3: Implement**

In `config.py` add:

```python
COLLECT_CONFIRM_TIMEOUT = 8.0
```

In `game_flow.py`:
- Import `COLLECT_CONFIRM_TIMEOUT`, already has `INPUT_CLEARED_HINTS` / status helpers
- Add:

```python
def flush_pending_uncollected(self, reason: str) -> list[tuple[str, str, str]]:
    batch = list(self.pending_codes)
    self.pending_codes.clear()
    self._set_step("idle")
    return [(code, "UNCOLLECTED", reason) for code in batch]

def _confirm_back_on_redeem(self) -> bool:
    self._set_step("confirm_redeem")
    start = time.time()
    while time.time() - start < COLLECT_CONFIRM_TIMEOUT:
        if self.should_stop():
            return False
        input_text = self.ocr_named("input_band")
        status_text = self.ocr_named("error_band")
        if is_input_cleared(input_text, "", INPUT_CLEARED_HINTS) or is_scanned_only(
            status_text
        ):
            return True
        time.sleep(STATUS_POLL_INTERVAL)
    self.record_anomaly(
        "collect_confirm_timeout",
        f"no REDEEM UI within {COLLECT_CONFIRM_TIMEOUT}s",
        ocr_text=self.last_ocr_text,
    )
    return False
```

- Change mid-collect `should_stop` branch from `STOPPED` to `UNCOLLECTED` with detail `"停止于领取链"`
- After DONE + `AFTER_DONE_WAIT`, call `_confirm_back_on_redeem()`:
  - True → SUCCESS for batch
  - False → UNCOLLECTED for batch (detail includes confirm failed / stop)

Also check `should_stop` before/during confirm; if stop during confirm → UNCOLLECTED.

- [ ] **Step 4: Run tests — expect PASS**

Run: `python -m pytest tests/test_collect_confirm.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add config.py game_flow.py tests/test_collect_confirm.py
git commit -m "feat: confirm collect via REDEEM UI; add UNCOLLECTED flush"
```

---

### Task 2: Wire main_window Stop/Failsafe + status UI

**Files:**
- Modify: `main_window.py`
- Test: `tests/test_main_window_stop_flush.py` (lightweight: extract or call flush path via a small helper if needed; prefer testing a thin `_finalize_uncollected` method)

**Interfaces:**
- Consumes: `flow.flush_pending_uncollected(reason)`
- Produces: UI counts include `UNCOLLECTED`; stop with pending does not call `collect_batch`

- [ ] **Step 1: Write failing test**

```python
from game_flow import GameRedeemFlow


def test_stop_flushes_pending_without_collect(monkeypatch):
    """Simulate the stop branch: flush, do not collect."""
    flow = GameRedeemFlow((0, 0, 1280, 720), verbose=False)
    flow.pending_codes = ["P1"]
    collected = {"n": 0}

    def boom():
        collected["n"] += 1
        return []

    monkeypatch.setattr(flow, "collect_batch", boom)
    # Mimic main_window stop handling for pending
    results = flow.flush_pending_uncollected("用户停止")
    assert results[0][1] == "UNCOLLECTED"
    assert collected["n"] == 0
    assert flow.pending_codes == []
```

(If this is redundant with Task 1 flush test, instead add an integration-style unit that imports a small helper from `main_window`, e.g. extract `apply_batch_results(app_or_callbacks, results)` — prefer minimal: document that main_window changes are covered by manual checklist + Task 1, and add UI count key test only if cheap.)

Prefer concrete main_window changes with a focused test of terminal status rules:

```python
def test_uncollected_goes_to_failed_not_removed_from_policy():
    # Document expected policy used by _handle_terminal_status / _finalize_batch:
    # UNCOLLECTED: append_failed, do not remove_code
    status = "UNCOLLECTED"
    remove = status in ("SUCCESS", "FAILED")
    failed = status not in ("SUCCESS", "PENDING", "STOPPED")
    assert not remove
    assert failed
```

Put policy assertions in `tests/test_status_policy.py` OR update `_handle_terminal_status` and test via a tiny pure function:

```python
# logger_utils or main_window
def should_remove_code(status: str) -> bool:
    return status in ("SUCCESS", "FAILED")

def should_append_failed(status: str) -> bool:
    return status not in ("SUCCESS", "PENDING", "STOPPED")
```

Keep YAGNI: inline the same conditions in main_window; test only flush+collect behavior from Task 1; Task 2 steps are implementation + manual UI string check.

- [ ] **Step 2: Implement main_window**

Changes in `main_window.py`:
1. Add `"UNCOLLECTED": 0` to `status_counts`; show in summary label.
2. On stop / failsafe break paths, if `flow.pending_codes`: call `_finalize_uncollected(flow, code_index, reason)` which calls `flush_pending_uncollected` and applies results like `_finalize_batch` (update rows, `append_failed_code`, do **not** `remove_code_from_input`).
3. `_finalize_batch`: treat `UNCOLLECTED` like non-success (failed_codes, keep input).
4. When `stop_requested` after a PENDING submit, break and flush (do not leave PENDING).
5. Failsafe in submit loop: flush pending with reason `"failsafe"` before break.
6. Log lines mention UNCOLLECTED.

```python
def _finalize_uncollected(self, flow, code_index, reason: str):
    results = flow.flush_pending_uncollected(reason)
    for code, status, detail in results:
        idx = code_index.get(code, 0)
        append_result(code, status, detail)
        self.update_result_row(code, status, detail)
        append_failed_code(code)
        self.log(f"{status}: {code} | {detail}")
```

In `run_redeem_task`, after stop/failsafe/`break` that leaves pending, call `_finalize_uncollected`. Also before final "任务完成" if `stop_requested` and pending remain.

Update `_handle_terminal_status` so UNCOLLECTED is not removed from input (already true if only SUCCESS/FAILED remove) and is appended to failed (already true if not in SUCCESS/PENDING/STOPPED).

- [ ] **Step 3: Run full unit suite**

Run: `python -m pytest tests/ -v --ignore=deprecated`
Expected: PASS (after Task 3 ignore path exists; until then `python -m pytest tests/ -v` excluding moved tests)

- [ ] **Step 4: Commit**

```bash
git add main_window.py tests/
git commit -m "feat: flush pending as UNCOLLECTED on stop in UI loop"
```

---

### Task 3: Archive deprecated dual-mode + README/docs

**Files:**
- Move: `backends/` → `deprecated/backends/`
- Move: `templates/web/` → `deprecated/templates/web/`
- Move: `vision/multiscale.py` → `deprecated/vision/multiscale.py`
- Move: `tests/test_multiscale.py`, `tests/test_backend_factory.py` → `deprecated/tests/`
- Create: `deprecated/README.md`
- Modify: `.gitignore` — remove `deprecated/` line
- Create: `README.md`
- Modify: `docs/superpowers/specs/2026-07-20-ingame-redeem-design.md` — deprecated banner
- Modify: `docs/superpowers/plans/2026-07-20-ingame-redeem.md` — deprecated banner
- Modify: `docs/superpowers/specs/2026-07-21-ingame-click-redeem-design.md` — collect sentence

- [ ] **Step 1: Move files and un-ignore**

```powershell
New-Item -ItemType Directory -Force -Path deprecated/backends, deprecated/templates, deprecated/vision, deprecated/tests
git mv backends deprecated/backends
git mv templates/web deprecated/templates/web
git mv vision/multiscale.py deprecated/vision/multiscale.py
git mv tests/test_multiscale.py deprecated/tests/test_multiscale.py
git mv tests/test_backend_factory.py deprecated/tests/test_backend_factory.py
```

Edit `.gitignore`: delete the `deprecated/` line.

- [ ] **Step 2: Write deprecated/README.md and root README.md**

`deprecated/README.md`: state historical dual-mode / template / multiscale code; app does not import.

Root `README.md` (short, Chinese OK to match UI):
- What it does (in-game click redeem)
- Install: `pip install -r requirements.txt`
- Run: `python app.py` or `run.bat`
- Prerequisites: English client, already on SHOP→REDEEM, recommend 1280×720 (fixed 16:9)
- Debug window → `layout_override.json`
- Failsafe: mouse to top-left corner
- Statuses including UNCOLLECTED
- `deprecated/` not used
- One-line use-at-own-risk / ToS note

- [ ] **Step 3: Banner old docs + tweak 07-21 collect line**

Add after title of 2026-07-20 design/plan:

```markdown
> **已废弃：** 双模式后端设计已由端内定点点击取代。现行说明见 `2026-07-21-ingame-click-redeem-design.md` 与 `2026-07-21-collect-confirm-uncollected-design.md`。
```

In `2026-07-21-ingame-click-redeem-design.md` replace the SUCCESS sentence with: DONE 后确认回到 REDEEM（ENTER YOUR CODE / SCANNED）再整批 SUCCESS，否则 UNCOLLECTED。

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/ -v`
Expected: all PASS; no import of `backends`

- [ ] **Step 5: Commit**

```bash
git add -A deprecated README.md .gitignore docs/superpowers
git commit -m "chore: archive dual-mode code under deprecated; add README"
```

---

## Spec coverage

| Spec item | Task |
|-----------|------|
| Collect confirm ENTER YOUR CODE / SCANNED | 1 |
| Confirm fail → UNCOLLECTED | 1 |
| Stop/Failsafe flush UNCOLLECTED | 1+2 |
| Mid-collect stop → UNCOLLECTED | 1 |
| UI counts / failed_codes / keep input | 2 |
| Move backends/web/multiscale + gitignore | 3 |
| README + deprecate banners | 3 |
| Fixed 16:9 non-goal | documented, no task |
