import ctypes

SCAN = {
    "esc": 0x01, "1": 0x02, "2": 0x03, "3": 0x04, "4": 0x05, "5": 0x06, "6": 0x07, "7": 0x08,
    "8": 0x09, "9": 0x0A, "0": 0x0B, "-": 0x0C, "=": 0x0D, "backspace": 0x0E, "tab": 0x0F,
    "q": 0x10, "w": 0x11, "e": 0x12, "r": 0x13, "t": 0x14, "y": 0x15, "u": 0x16, "i": 0x17,
    "o": 0x18, "p": 0x19, "[": 0x1A, "]": 0x1B, "enter": 0x1C, "ctrl": 0x1D, "a": 0x1E,
    "s": 0x1F, "d": 0x20, "f": 0x21, "g": 0x22, "h": 0x23, "j": 0x24, "k": 0x25, "l": 0x26,
    ";": 0x27, "'": 0x28, "`": 0x29, "shift": 0x2A, "\\": 0x2B, "z": 0x2C, "x": 0x2D, "c": 0x2E,
    "v": 0x2F, "b": 0x30, "n": 0x31, "m": 0x32, ",": 0x33, ".": 0x34, "/": 0x35, "rshift": 0x36,
    "alt": 0x38, "space": 0x39, "capslock": 0x3A, "f1": 0x3B, "f2": 0x3C,
    "f3": 0x3D, "f4": 0x3E, "f5": 0x3F, "f6": 0x40, "f7": 0x41, "f8": 0x42, "f9": 0x43,
    "f10": 0x44, "scrolllock": 0x46, "f11": 0x57, "f12": 0x58,
    "f13": 0x64, "f14": 0x65, "f15": 0x66, "f16": 0x67, "f17": 0x68, "f18": 0x69, "f19": 0x6A,
    "f20": 0x6B, "f21": 0x6C, "f22": 0x6D, "f23": 0x6E, "f24": 0x76,
}

EXTENDED = {
    "rctrl": 0x1D, "ralt": 0x38, "win": 0x5B, "rwin": 0x5C, "menu": 0x5D, "insert": 0x52,
    "delete": 0x53, "home": 0x47, "end": 0x4F, "pageup": 0x49, "pagedown": 0x51, "up": 0x48,
    "down": 0x50, "left": 0x4B, "right": 0x4D, "printscreen": 0x37,
}

NUMPAD = {
    "num0": (0x60, 0x52), "num1": (0x61, 0x4F), "num2": (0x62, 0x50), "num3": (0x63, 0x51),
    "num4": (0x64, 0x4B), "num5": (0x65, 0x4C), "num6": (0x66, 0x4D), "num7": (0x67, 0x47),
    "num8": (0x68, 0x48), "num9": (0x69, 0x49), "num+": (0x6B, 0x4E), "num-": (0x6D, 0x4A),
    "num*": (0x6A, 0x37), "num/": (0x6F, 0x35), "num.": (0x6E, 0x53), "numenter": (0x0D, 0x1C),
    "numlock": (0x90, 0x45),
}
NUMPAD_EXTENDED = ("num/", "numenter", "numlock")

MEDIA = {
    "volumeup": 0xAF, "volumedown": 0xAE, "mute": 0xAD, "playpause": 0xB3, "next": 0xB0,
    "prev": 0xB1, "stop": 0xB2,
}

MOUSE = {"mouse4": 1, "mouse5": 2}

ALIASES = {
    "control": "ctrl", "lctrl": "ctrl", "lshift": "shift", "lalt": "alt", "altgr": "ralt",
    "escape": "esc", "return": "enter", "spatie": "space", "del": "delete", "ins": "insert",
    "pgup": "pageup", "pgdn": "pagedown", "windows": "win", "lwin": "win", "minus": "-",
    "equal": "=", "plus": "num+", "*": "num*", "back": "mouse4", "forward": "mouse5",
}

CHOICES = list(dict.fromkeys([*"1234567890-=", *NUMPAD, *MOUSE, *MEDIA, *SCAN, *EXTENDED]))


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


def split(text):
    text = text.lower().replace(" ", "").replace("num+", "plus")
    if text == "+" or text.endswith("++"):
        text = text[:-1] + "plus"
    return [part for part in text.split("+") if part]


def parse(text):
    actions = []
    for part in split(text):
        name = ALIASES.get(part, part)
        if name in NUMPAD:
            actions.append(("numpad", NUMPAD[name], name in NUMPAD_EXTENDED))
        elif name in SCAN:
            actions.append(("scan", SCAN[name], False))
        elif name in EXTENDED:
            actions.append(("scan", EXTENDED[name], True))
        elif name in MEDIA:
            actions.append(("media", MEDIA[name], False))
        elif name in MOUSE:
            actions.append(("mouse", MOUSE[name], False))
        else:
            raise ValueError(part)
    return actions


def event(action, down):
    kind, code, extended = action
    item = Input()
    if kind == "mouse":
        item.type = 0
        item.u.mi = MouseInput(0, 0, code, 0x0080 if down else 0x0100, 0, 0)
    elif kind == "media":
        item.type = 1
        item.u.ki = KeyboardInput(code, 0, 0x0001 | (0 if down else 0x0002), 0, 0)
    elif kind == "numpad":
        item.type = 1
        item.u.ki = KeyboardInput(code[0], code[1], (0x0001 if extended else 0) | (0 if down else 0x0002), 0, 0)
    else:
        item.type = 1
        flags = 0x0008 | (0x0001 if extended else 0) | (0 if down else 0x0002)
        item.u.ki = KeyboardInput(0, code, flags, 0, 0)
    return item


def send(actions, down):
    if not actions:
        return
    ordered = actions if down else list(reversed(actions))
    items = (Input * len(ordered))(*[event(action, down) for action in ordered])
    ctypes.windll.user32.SendInput(len(ordered), items, ctypes.sizeof(Input))
