import logging
import threading
import time

from . import keys
from .base import Device, HidHandle, find_hid

VID = 0x1B1C
SCIMITAR = 0x2B22
DONGLES = {0x1B65, 0x1B66, 0x1B7F, 0x1B81, 0x1BA6, 0x1BDC, 0x2B00}
SIDE_FIRST = 0x20
SIDE_COUNT = 12
BUTTON_BITS = [SIDE_FIRST << index for index in range(SIDE_COUNT)] + [0x08]
CYCLE_DPI = "dpi"
DEFAULT_KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "="]
DEFAULT_DPI = [400, 800, 1200, 1600, 3200]
RETRY = 3.0
CHECK = 5.0


def button_names(config):
    settings = config.get("scimitar", {})
    names = (list(settings.get("buttons", DEFAULT_KEYS)) + [""] * SIDE_COUNT)[:SIDE_COUNT]
    return names + [settings.get("dpi_button", CYCLE_DPI)]


def parse_button(name):
    return [] if name == CYCLE_DPI else keys.parse(name)


def dpi_stages(config):
    try:
        stages = [int(v) for v in config.get("scimitar", {}).get("dpi", DEFAULT_DPI)]
    except (TypeError, ValueError):
        stages = []
    return [v for v in stages if 100 <= v <= 33000] or DEFAULT_DPI


def find_links():
    return find_hid(VID, DONGLES | {SCIMITAR}, interface=1, usage_page=0xFF42)


class Buttons:
    def __init__(self, link, info, config):
        self.link = link
        self.config = config
        self.buttons = 0
        self.held = {}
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
        names = button_names(self.config)
        for bit, name in zip(BUTTON_BITS, names):
            if not changed & bit:
                continue
            if not buttons & bit:
                keys.send(self.held.pop(bit, []), False)
                continue
            if name == CYCLE_DPI:
                self.link.next_dpi()
            try:
                actions = parse_button(name)
            except ValueError:
                actions = []
            keys.send(actions, True)
            self.held[bit] = actions

    def stop(self):
        self.running = False
        for actions in self.held.values():
            keys.send(actions, False)
        self.held = {}
        self.buttons = 0


class Link:
    def __init__(self, info, config):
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
        self.config = config
        self.dpi = 1
        self.buttons = Buttons(self, info, config)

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
        self.write_buttons()
        current = self.get(0x20)
        if current:
            stages = dpi_stages(self.config)
            self.dpi = min(range(len(stages)), key=lambda i: abs(stages[i] - current))
        self.fresh = True
        logging.info("Scimitar Elite Wireless SE ready (%s)", "cable" if self.wired else "wireless")
        return True

    def still_ready(self):
        mode = self.get(0x03)
        if mode is None:
            return bool(self.command([0x12]))
        return mode == 2 or self.start()

    def write_buttons(self):
        cycles = button_names(self.config)[-1] == CYCLE_DPI
        flags = [1, 1, 1, int(cycles), 1] + [0] * SIDE_COUNT
        self.command([0x0D, 0x01, 0x02])
        self.command([0x06, 0x01, len(flags), 0x00, 0x00, 0x00] + flags)
        self.command([0x05, 0x01, 0x01])

    def next_dpi(self):
        stages = dpi_stages(self.config)
        self.dpi = (self.dpi + 1) % len(stages)
        self.set_dpi(stages[self.dpi])

    def set_dpi(self, value):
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

    def __init__(self, links, config):
        super().__init__()
        self.links = links
        self.config = config
        self.positions = [0.0, 0.5, 1.0]

    @classmethod
    def detect(cls, config):
        links = []
        for info in find_links():
            try:
                link = Link(info, config)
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
        return [cls(links, config)] if links else []

    def refresh(self):
        paths = {link.path for link in self.links}
        for info in find_links():
            if info["path"] not in paths:
                try:
                    self.links.append(Link(info, self.config))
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

    def apply_settings(self):
        stages = dpi_stages(self.config)
        for link in list(self.links):
            link.dpi = min(link.dpi, len(stages) - 1)
            if not link.ready:
                continue
            try:
                link.write_buttons()
            except (OSError, ValueError):
                continue
            link.set_dpi(stages[link.dpi])

    def close(self):
        for link in self.links:
            link.close()
