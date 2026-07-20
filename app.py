import os
import sys
from pathlib import Path

import tkinter as tk

from automation import ensure_dpi_awareness
from main_window import RedeemApp


def configure_runtime_env() -> None:
    """Point PaddleX model cache at bundled models when frozen."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        cache = Path(sys._MEIPASS) / ".paddlex"
        os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(cache))


def main():
    configure_runtime_env()
    ensure_dpi_awareness()
    root = tk.Tk()
    RedeemApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
