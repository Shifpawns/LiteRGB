import io
import json
import os
import threading
import time
import tkinter as tk
import urllib.parse
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from tkinter import ttk

from PIL import Image, ImageDraw, ImageSequence, ImageTk

import theme
from i18n import t as T

API = "https://api.giphy.com/v1/gifs/search"
KEY_URL = "https://developers.giphy.com/dashboard/"
PROXY = "https://gif.vanbommel.org"
TILE = 160
GAP = 8
RADIUS = 8
PAGE = 25
MAX_OFFSET = 4999
MAX_THUMB_FRAMES = 60
TICK = 40
MARGIN = 200


class Tile:
    def __init__(self, gif_id, full, thumb, image):
        self.gif_id = gif_id
        self.full = full
        self.thumb = thumb
        self.image = image
        self.width, self.height = image.size
        self.x = 0
        self.y = 0
        self.photo = None
        self.item = None
        self.data = None
        self.frames = []
        self.index = 0
        self.due = 0
        self.state = "idle"
        self.visible = False


def animated_url(still):
    return still.replace("_s.gif", ".gif")


def larger_url(still):
    return still.replace("100w_s.gif", "200w_s.gif")


@lru_cache(maxsize=256)
def corner_mask(size):
    scale = 4
    mask = Image.new("L", (size[0] * scale, size[1] * scale), 0)
    box = (0, 0, mask.width - 1, mask.height - 1)
    ImageDraw.Draw(mask).rounded_rectangle(box, RADIUS * scale, fill=255)
    return mask.resize(size, Image.LANCZOS)


def tile_image(source, background):
    size = (TILE, max(1, round(source.height * TILE / source.width)))
    image = source.convert("RGB").resize(size, Image.BILINEAR)
    return Image.composite(image, Image.new("RGB", size, background), corner_mask(size))


def tile_frames(data, background):
    source = Image.open(io.BytesIO(data))
    frames = []
    for frame in ImageSequence.Iterator(source):
        delay = max(TICK, frame.info.get("duration", source.info.get("duration", 100)) or 100)
        frames.append((tile_image(frame, background), delay))
        if len(frames) >= MAX_THUMB_FRAMES:
            break
    return frames


def load_tile(result, background):
    gif_id, thumb, full = result
    for url in dict.fromkeys((larger_url(thumb), thumb)):
        try:
            return Tile(gif_id, full, url, tile_image(Image.open(io.BytesIO(fetch(url))), background))
        except Exception:
            continue
    return None


def fetch(url, timeout=15):
    request = urllib.request.Request(url, headers={"User-Agent": "LiteRGB"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def search_proxy(proxy, query, offset=0):
    params = urllib.parse.urlencode({"q": query, "offset": offset})
    data = json.loads(fetch(f"{proxy.rstrip('/')}/search?{params}"))
    if "error" in data:
        raise OSError(data["error"])
    return [(item["id"], item["thumb"], item["url"]) for item in data.get("data", [])], data.get("next")


def search(key, query, offset=0):
    params = urllib.parse.urlencode({"api_key": key, "q": query, "limit": PAGE, "offset": offset, "rating": "pg-13"})
    data = json.loads(fetch(f"{API}?{params}"))
    results = []
    for item in data.get("data", []):
        images = item.get("images", {})
        thumb = images.get("fixed_width_small_still", {}).get("url") or images.get("fixed_width_still", {}).get("url")
        full = images.get("downsized_large", {}).get("url") or images.get("original", {}).get("url")
        if thumb and full:
            results.append((item["id"], thumb, full))
    following = offset + PAGE
    total = data.get("pagination", {}).get("total_count", 0)
    return results, following if following < total and following <= MAX_OFFSET else None


class GifSearch(tk.Toplevel):
    def __init__(self, app, on_pick):
        super().__init__(app.root)
        self.app = app
        self.on_pick = on_pick
        self.tiles = []
        self.seen = set()
        self.column_heights = []
        self.left = 0
        self.generation = 0
        self.source = None
        self.next_offset = None
        self.loading = False
        self.picking = False
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.title(T("GIF zoeken"))
        self.geometry("720x720")
        self.minsize(400, 360)
        if theme.DARK:
            self.configure(bg=theme.BG)
            theme.dark_title_bar(self)

        frame = ttk.Frame(self, padding=10)
        frame.pack(fill="both", expand=True)

        top = ttk.Frame(frame)
        top.pack(fill="x")
        self.query = tk.StringVar()
        entry = ttk.Entry(top, textvariable=self.query, font=("Segoe UI", 11))
        entry.pack(side="left", fill="x", expand=True, ipady=3)
        entry.bind("<Return>", lambda e: self.run_search())
        ttk.Button(top, text=T("Zoeken"), command=self.run_search).pack(side="left", fill="y", padx=(8, 0))

        self.key_row = ttk.Frame(frame)
        self.key = tk.StringVar(value=app.config.get("giphy_key", ""))
        ttk.Label(self.key_row, text=T("GIPHY API-sleutel")).pack(side="left")
        ttk.Entry(self.key_row, textvariable=self.key, width=36).pack(side="left", padx=8)
        ttk.Button(self.key_row, text=T("Sleutel aanmaken"), command=lambda: webbrowser.open(KEY_URL)).pack(side="left")

        self.status = ttk.Label(frame, foreground=theme.MUTED)
        self.status.pack(anchor="w", pady=6)

        bottom = ttk.Frame(frame)
        bottom.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Label(bottom, text="Powered by GIPHY", foreground=theme.MUTED).pack(side="right")
        ttk.Button(bottom, text=T("API-sleutel"), command=lambda: self.key_row.pack(fill="x", pady=(8, 0),
                                                                                  before=self.status)).pack(side="left")

        area = ttk.Frame(frame)
        area.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(area, highlightthickness=0, bd=0, yscrollincrement=1)
        if theme.DARK:
            self.canvas.configure(bg=theme.BG)
        self.scrollbar = ttk.Scrollbar(area, orient="vertical", command=self.canvas.yview)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.configure(yscrollcommand=self.scrolled)
        self.canvas.bind("<Configure>", lambda e: self.layout())
        self.bind("<MouseWheel>", self.wheel)
        self.background = tuple(value // 256 for value in self.canvas.winfo_rgb(self.canvas["bg"]))

        entry.focus_set()
        self.timer = self.after(TICK, self.tick)

    def destroy(self):
        self.generation += 1
        self.after_cancel(self.timer)
        self.pool.shutdown(wait=False, cancel_futures=True)
        super().destroy()

    def post(self, callback):
        try:
            self.after(0, callback)
        except (RuntimeError, tk.TclError):
            pass

    def run_search(self):
        key = self.key.get().strip()
        query = self.query.get().strip()
        if not query:
            return
        if key != self.app.config.get("giphy_key", ""):
            self.app.config["giphy_key"] = key
            self.app.save()
        proxy = self.app.config.get("gif_proxy") or PROXY
        self.source = (lambda offset: search(key, query, offset)) if key else (
            lambda offset: search_proxy(proxy, query, offset))
        for tile in self.tiles:
            tile.visible = False
        self.next_offset = None
        self.tiles = []
        self.seen = set()
        self.canvas.delete("all")
        self.canvas.configure(cursor="")
        self.canvas.yview_moveto(0)
        self.layout()
        self.generation += 1
        self.next_offset = 0
        self.loading = False
        self.load_page()

    def load_page(self):
        if self.loading or self.next_offset is None:
            return
        self.loading = True
        self.status.configure(text=T("Meer laden...") if self.tiles else T("GIF's zoeken..."))
        generation = self.generation
        offset = self.next_offset
        source = self.source

        def work():
            try:
                results, following = source(offset)
            except Exception as error:
                self.post(lambda e=error: self.page_failed(e, generation))
                return
            with ThreadPoolExecutor(max_workers=8) as stills:
                for tile in stills.map(lambda result: load_tile(result, self.background), results):
                    if tile:
                        self.post(lambda t=tile: self.add_tile(t, generation))
            self.post(lambda: self.page_done(following, generation))

        threading.Thread(target=work, daemon=True).start()

    def page_failed(self, error, generation):
        if generation != self.generation:
            return
        self.loading = False
        self.status.configure(text=T("Zoeken mislukt: {error}", error=error))

    def page_done(self, following, generation):
        if generation != self.generation:
            return
        self.loading = False
        self.next_offset = following
        self.status.configure(text=T("Klik op een GIF om hem te gebruiken.") if self.tiles else T("Niets gevonden."))
        self.load_if_needed()

    def load_if_needed(self):
        bottom = self.canvas.canvasy(self.canvas.winfo_height())
        if max(self.column_heights, default=0) - bottom < self.canvas.winfo_height():
            self.load_page()

    def scrolled(self, first, last):
        self.scrollbar.set(first, last)
        self.load_if_needed()

    def wheel(self, event):
        self.canvas.yview_scroll(round(-event.delta * 0.8), "units")
        self.load_if_needed()

    def add_tile(self, tile, generation):
        if generation != self.generation or tile.gif_id in self.seen:
            return
        self.seen.add(tile.gif_id)
        self.tiles.append(tile)
        tile.photo = ImageTk.PhotoImage(tile.image)
        tile.item = self.canvas.create_image(0, 0, anchor="nw", image=tile.photo)
        self.canvas.tag_bind(tile.item, "<Enter>", lambda e: self.hover(tile))
        self.canvas.tag_bind(tile.item, "<Leave>", lambda e: self.hover(None))
        self.canvas.tag_bind(tile.item, "<Button-1>", lambda e: self.pick(tile.gif_id, tile.full))
        self.place(tile)
        self.update_region()

    def layout(self):
        width = self.canvas.winfo_width()
        columns = max(1, (width + GAP) // (TILE + GAP))
        self.left = max(0, (width - columns * (TILE + GAP) + GAP) // 2)
        self.column_heights = [0] * columns
        self.canvas.delete("hover")
        for tile in self.tiles:
            self.place(tile)
        self.update_region()

    def place(self, tile):
        column = self.column_heights.index(min(self.column_heights))
        tile.x = self.left + column * (TILE + GAP)
        tile.y = self.column_heights[column]
        self.column_heights[column] += tile.height + GAP
        self.canvas.coords(tile.item, tile.x, tile.y)

    def update_region(self):
        height = max(max(self.column_heights), self.canvas.winfo_height())
        self.canvas.configure(scrollregion=(0, 0, self.canvas.winfo_width(), height))

    def hover(self, tile):
        self.canvas.delete("hover")
        self.canvas.configure(cursor="hand2" if tile else "")
        if not tile:
            return
        x1, y1, x2, y2 = tile.x + 1, tile.y + 1, tile.x + tile.width - 1, tile.y + tile.height - 1
        r = RADIUS
        points = (x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y1 + r,
                  x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2,
                  x1, y2, x1, y2 - r, x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1)
        self.canvas.create_polygon(points, smooth=True, fill="", outline=theme.ACCENT, width=2,
                                   state="disabled", tags="hover")

    def load_frames(self, tile):
        tile.state = "loading"

        def work():
            if not tile.visible:
                tile.state = "idle"
                return
            try:
                if tile.data is None:
                    tile.data = fetch(animated_url(tile.thumb))
                tile.frames = tile_frames(tile.data, self.background)
                tile.index = 0
                tile.state = "ready"
            except Exception:
                tile.state = "failed"

        self.pool.submit(work)

    def tick(self):
        now = time.monotonic() * 1000
        top = self.canvas.canvasy(0) - MARGIN
        bottom = self.canvas.canvasy(self.canvas.winfo_height()) + MARGIN
        for tile in self.tiles:
            tile.visible = tile.y < bottom and tile.y + tile.height > top
            if not tile.visible:
                if tile.state == "ready":
                    tile.frames = []
                    tile.state = "idle"
            elif tile.state == "idle":
                self.load_frames(tile)
            elif tile.state == "ready" and len(tile.frames) > 1 and now >= tile.due:
                image, delay = tile.frames[tile.index % len(tile.frames)]
                if image.size == (tile.width, tile.height):
                    tile.photo.paste(image)
                tile.index += 1
                tile.due = now + delay
        self.timer = self.after(TICK, self.tick)

    def pick(self, gif_id, url):
        if self.picking:
            return
        self.picking = True
        self.status.configure(text=T("Downloaden..."))

        def work():
            try:
                folder = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "LiteRGB", "gifs")
                os.makedirs(folder, exist_ok=True)
                path = os.path.join(folder, f"{gif_id}.gif")
                if not os.path.exists(path):
                    data = fetch(url, 60)
                    with open(path, "wb") as f:
                        f.write(data)
                self.post(lambda: self.done(path))
            except Exception as error:
                self.post(lambda e=error: self.pick_failed(e))

        threading.Thread(target=work, daemon=True).start()

    def pick_failed(self, error):
        self.picking = False
        self.status.configure(text=T("Downloaden mislukt: {error}", error=error))

    def done(self, path):
        self.on_pick(path)
        self.destroy()
