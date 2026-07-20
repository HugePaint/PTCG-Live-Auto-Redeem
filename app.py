import tkinter as tk

from automation import ensure_dpi_awareness
from main_window import RedeemApp


def main():
    ensure_dpi_awareness()
    root = tk.Tk()
    RedeemApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
