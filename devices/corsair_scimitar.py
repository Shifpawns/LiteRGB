import ctypes
import logging
import threading
import time

from .base import Device, HidHandle, find_hid

VID = 0x1B1C
SCIMITAR = 0x2B22
DONGLES = {0x1B65, 0x1B66, 0x1B7F, 0x1B81, 0x1BA6, 0x1BDC, 0x2B00}
BUTTON_FLAGS = [1, 1, 1, 1, 1] + [0] * 12
DPI_BUTTON = 0x08
SIDE_FIRST = 0x20
SIDE_KEYS = [0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D]
DPI_STAGES = [400, 800, 1200, 1600, 3200]
RETRY = 3.0
CHECK = 5.0


class KeyboardInput(ctypes.Structure):
    _fields_ = [("vk", ctypes.c_ushort), ("scan", ctypes.c_ushort), ("flags", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("extra", ctypes.c_size_t)]


class MouseInput(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("data", ctypes.c_ulong),
                ("flags", ctypes.c_ulong), ("time", ctypes.c_ulong), ("extra", ctypes.c_size_t)]


class InputUnion(ctypes.Union):
    _fields_ = [("ki", KeyboardInput), ("mi", MouseInput)]


class Input(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("u", InputUnion)]


def press(scan, down):
    event = Input(type=1)
    event.u.ki = KeyboardInput(0, scan, 0x0008 if down else 0x000A, 0, 0)
    ctypes.windll.user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(Input))


def find_links():
    return find_hid(VID, DONGLES | {SCIMITAR}, interface=1, usage_page=0xFF42)


class Buttons:
    def __init__(self, link, info):
        self.link = link
        self.buttons = 0
        self.running = True
        self.handles = []
        serial = info.get("serial_number")
        for other in find_hid(VID, {info["product_id"]}, interface=2):
            if serial and other.get("serial_number") and other["serial_number"] != serial:
                continue
            try:
                self.handles.append(HidHandle(other["path"]))
            except OSError:
                pass
        for handle in self.handles:
            threading.Thread(target=self.listen, args=(handle,), daemon=True).start()

    def listen(self, handle):
        while self.running:
            try:
                data = handle.read(64, 200)
            except (OSError, ValueError):
                break
            if data:
                self.handle(data)
        handle.close()

    def handle(self, data):
        if len(data) < 6 or data[0] == 3 or data[1] not in (0x02, 0x09):
            return
        buttons = data[2] | data[3] << 8 | data[4] << 16 | data[5] << 24
        changed = buttons ^ self.buttons
        self.buttons = buttons
        if not self.link.ready:
            return
        for index, scan in enumerate(SIDE_KEYS):
            bit = SIDE_FIRST << index
            if changed & bit:
                press(scan, bool(buttons & bit))
        if changed & buttons & DPI_BUTTON:
            self.link.next_dpi()

    def stop(self):
        self.running = False
        for index, scan in enumerate(SIDE_KEYS):
            if self.buttons & (SIDE_FIRST << index):
                press(scan, False)
        self.buttons = 0


class Link:
    def __init__(self, info):
        self.path = info["path"]
        self.wired = info["product_id"] == SCIMITAR
        self.endpoint = 0x08 if self.wired else 0x09
        self.dev = HidHandle(info["path"])
        self.lock = threading.Lock()
        self.ready = False
        self.other = False
        self.fresh = False
        self.last_try = 0.0
        self.last_check = 0.0
        self.dpi = 1
        self.buttons = Buttons(self, info)

    def command(self, data, timeout=50):
        with self.lock:
            self.dev.drain()
            self.dev.write([0x00, self.endpoint] + data, 65)
            return self.dev.read(64, timeout)

    def get(self, prop):
        reply = self.command([0x02, prop])
        if len(reply) < 5 or reply[2] != 0:
            return None
        return reply[3] | reply[4] << 8

    def start(self):
        if not self.wired:
            product = self.get(0x12)
            if product is None:
                return False
            if product != SCIMITAR:
                logging.info("Corsair dongle is paired with %04X, not a Scimitar Elite Wireless SE", product)
                self.other = True
                return False
        if not self.command([0x01, 0x03, 0x00, 0x02]):
            return False
        self.command([0x0D, 0x00, 0x01])
        self.command([0x0D, 0x01, 0x02])
        self.command([0x06, 0x01, len(BUTTON_FLAGS), 0x00, 0x00, 0x00] + BUTTON_FLAGS)
        self.command([0x05, 0x01, 0x01])
        current = self.get(0x20)
        if current:
            self.dpi = min(range(len(DPI_STAGES)), key=lambda i: abs(DPI_STAGES[i] - current))
        self.fresh = True
        logging.info("Scimitar Elite Wireless SE ready (%s)", "cable" if self.wired else "wireless")
        return True

    def still_ready(self):
        mode = self.get(0x03)
        if mode is None:
            return bool(self.command([0x12]))
        return mode == 2 or self.start()

    def next_dpi(self):
        self.dpi = (self.dpi + 1) % len(DPI_STAGES)
        value = DPI_STAGES[self.dpi]
        try:
            self.command([0x01, 0x20, 0x00, value & 0xFF, value >> 8])
        except (OSError, ValueError):
            pass

    def colors(self, data):
        return bool(self.command([0x06, 0x00, len(data), 0x00, 0x00, 0x00] + data, 20))

    def close(self):
        self.buttons.stop()
        if self.ready:
            try:
                self.command([0x01, 0x03, 0x00, 0x01])
            except Exception:
                pass
        self.ready = False
        with self.lock:
            self.dev.close()


class CorsairScimitarSE(Device):
    key = "corsair_scimitar_se"
    name = "Corsair Scimitar Elite Wireless SE"
    refresh_seconds = 4.0

    def __init__(self, links):
        super().__init__()
        self.links = links
        self.positions = [0.0, 0.5, 1.0]

    @classmethod
    def detect(cls, config):
        links = []
        for info in find_links():
            try:
                link = Link(info)
            except OSError:
                continue
            try:
                link.ready = link.start()
            except OSError:
                link.close()
                continue
            link.last_try = link.last_check = time.time()
            if link.other:
                link.close()
            else:
                links.append(link)
        return [cls(links)] if links else []

    def refresh(self):
        paths = {link.path for link in self.links}
        for info in find_links():
            if info["path"] not in paths:
                try:
                    self.links.append(Link(info))
                except OSError:
                    pass

    def send(self, colors):
        logo, side, dpi = colors[:3]
        leds = [logo, side, dpi, dpi]
        data = [c[0] for c in leds] + [c[1] for c in leds] + [c[2] for c in leds]
        for link in list(self.links):
            if link.ready:
                self.run(link, lambda: link.colors(data))

    def tick(self, engine):
        now = time.time()
        for link in list(self.links):
            if link.other:
                continue
            if not link.ready and now - link.last_try > RETRY:
                link.last_try = now
                self.run(link, link.start)
            elif link.ready and now - link.last_check > CHECK:
                link.last_check = now
                self.run(link, link.still_ready)
            if link.fresh:
                link.fresh = False
                self.last_colors = None

    def run(self, link, action):
        try:
            link.ready = action()
        except OSError:
            link.close()
            self.links.remove(link)
            if not self.links:
                raise
        return link.ready

    def close(self):
        for link in self.links:
            link.close()
