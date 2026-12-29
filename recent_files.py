import os
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageOps, ImageTk

import theme
from i18n import t as T

LIMIT = 5
SIZE = 44


def add(config, path):
    others = [p for p in config.get("recent_images", [])
              if os.path.normcase(p) != os.path.normcase(path) and os.path.exists(p)]
    config["recent_images"] = [path] + others[:LIMIT - 1]


def thumbnail(path):
    with Image.open(path) as image:
        return ImageOps.fit(image.convert("RGB"), (SIZE, SIZE))


class RecentFiles(ttk.Frame):
    def __init__(self, parent, config, on_pick):
        super().__init__(parent)
        self.config_data = config
        self.on_pick = on_pick
        self.refresh()

    def refresh(self):
        for child in self.winfo_children():
            child.destroy()
        for path in self.config_data.get("recent_images", []):
            try:
                photo = ImageTk.PhotoImage(thumbnail(path))
            except Exception:
                continue
            tile = tk.Label(self, image=photo, bd=0, cursor="hand2", highlightthickness=2,
                            highlightbackground=theme.BORDER if theme.DARK else "#c8c8c8")
            tile.photo = photo
            tile.default_border = tile["highlightbackground"]
            tile.bind("<Enter>", lambda e: e.widget.configure(highlightbackground=theme.ACCENT))
            tile.bind("<Leave>", lambda e: e.widget.configure(highlightbackground=e.widget.default_border))
            tile.bind("<ButtonRelease-1>", lambda e, p=path: self.after_idle(self.on_pick, p))
            tile.pack(side="left", padx=(0, 6))
        if not self.winfo_children():
            ttk.Label(self, text=T("Nog niets gekozen"), foreground=theme.MUTED).pack(side="left")
