from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RedeemBackend(Protocol):
    name: str
    default_window_keyword: str

    def find_window(self, keyword: str) -> Any: ...

    def get_search_region(self, window: Any) -> tuple[int, int, int, int]: ...

    def process_code(self, code: str, region: tuple[int, int, int, int]) -> tuple[str, str]: ...

    def on_non_success(self, code: str, status: str, region: tuple[int, int, int, int]) -> None: ...
