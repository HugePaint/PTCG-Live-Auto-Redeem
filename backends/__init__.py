from backends.base import RedeemBackend
from backends.game import GameRedeemBackend
from backends.web import WebRedeemBackend


def get_backend(mode: str) -> RedeemBackend:
    if mode == "web":
        return WebRedeemBackend()
    if mode == "game":
        return GameRedeemBackend()
    raise ValueError(f"Unknown redeem mode: {mode}")
