"""Two-key Morse decoder, shortcut expansion, and press-log replay.

The decoder takes every time as an argument and never reads a clock.
"""
import json
import math
import re

# ITU-R M.1677-1 characters (subset used here).
CODE = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.", "G": "--.", "H": "....",
    "I": "..", "J": ".---", "K": "-.-", "L": ".-..", "M": "--", "N": "-.", "O": "---", "P": ".--.",
    "Q": "--.-", "R": ".-.", "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-",
    "Y": "-.--", "Z": "--..",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-", "5": ".....",
    "6": "-....", "7": "--...", "8": "---..", "9": "----.",
    ".": ".-.-.-", ",": "--..--", ":": "---...", "?": "..--..", "'": ".----.",
    "-": "-....-", "/": "-..-.", "(": "-.--.", ")": "-.--.-", '"': ".-..-.",
    "=": "-...-", "+": ".-.-.", "@": ".--.-.",
}
DECODE = {code: ch for ch, code in CODE.items()}

# Command codes are not ITU characters.
COMMANDS = {"..--": "SPEAK", ".-.-": "CLEAR", "----": "UNDO_WORD", "---.": "NEWLINE"}
ERROR_CODE = "........"
MAX_ELEMENTS = 8
HISTORY_MAX = 20

DEFAULT_SETTINGS = {
    "schema": 1, "unitMs": 400, "debounceMs": 60,
    "dotKeys": ["Digit1", "ArrowLeft"],
    "dashKeys": ["Digit2", "ArrowRight"],
    "speechRate": 1.0, "voice": "", "autoSpeak": False,
}

DEFAULT_SHORTCUTS = {
    "schema": 1,
    "shortcuts": [
        {"key": "YES", "phrase": "Yes."},
        {"key": "NO", "phrase": "No."},
        {"key": "HLP", "phrase": "Please help me."},
        {"key": "WTR", "phrase": "I would like some water, please."},
        {"key": "PAIN", "phrase": "I am in pain."},
        {"key": "TY", "phrase": "Thank you."},
        {"key": "BR", "phrase": "I need the bathroom."},
        {"key": "TIRD", "phrase": "I am tired."},
        {"key": "COLD", "phrase": "I am cold."},
        {"key": "HOT", "phrase": "I am hot."},
        {"key": "WAIT", "phrase": "Please wait, I am typing."},
        {"key": "AGN", "phrase": "Please say that again."},
    ],
}


# JSON numbers: an integral float such as 400.0 counts as the integer 400.
def _number(text):
    value = float(text)
    return int(value) if value.is_integer() else value


def _reject_constant(name):
    raise ValueError("invalid JSON constant " + name)


def parse_json(text):
    """Parse strict JSON (no NaN or Infinity); integral floats become ints."""
    return json.loads(text, parse_float=_number, parse_constant=_reject_constant)


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def is_integer(v):
    return is_number(v) and float(v).is_integer()


def _in_range(v, lo, hi):
    return is_number(v) and lo <= v <= hi


def encode(text):
    unknown = []
    words = []
    for word in str(text).upper().split():
        parts = []
        for ch in word:
            if ch in CODE:
                parts.append(CODE[ch])
            else:
                if ch not in unknown:
                    unknown.append(ch)
                parts.append("#")
        words.append(" ".join(parts))
    return {"code": " / ".join(words), "unknown": unknown}


def unit_from_wpm(wpm):
    return 1200 / wpm


def timing(unit_ms):
    return {"unitMs": unit_ms, "letterGapMs": 3 * unit_ms, "wordGapMs": 7 * unit_ms}


def speech_text(text):
    """Text to speak: lower case except a single "I"; newline becomes ". "."""
    s = str(text).lower()
    s = re.sub(r"([.?!,])?[ \t]*\n\s*", lambda m: m.group(1) + " " if m.group(1) else ". ", s)
    s = re.sub(r"\bi\b", "I", s)
    return re.sub(r"\s+", " ", s).strip()


def _finding(rule, message, level="error"):
    return {"rule": rule, "level": level, "message": message}


def _result(findings):
    return {"ok": not any(f["level"] == "error" for f in findings), "findings": findings}


def validate_settings(obj):
    findings = []
    if not isinstance(obj, dict):
        return {"ok": False, "findings": [_finding("SET001", "Settings must be a JSON object with schema 1.")]}
    s = dict(DEFAULT_SETTINGS)
    s.update(obj)
    if not (is_number(s["schema"]) and s["schema"] == 1):
        findings.append(_finding("SET001", "schema must be 1."))
    if not (is_integer(s["unitMs"]) and _in_range(s["unitMs"], 100, 2000)):
        findings.append(_finding("SET002", "unitMs must be an integer from 100 to 2000."))
    if not (is_integer(s["debounceMs"]) and _in_range(s["debounceMs"], 0, 300)):
        findings.append(_finding("SET003", "debounceMs must be an integer from 0 to 300."))

    def key_list(v):
        return isinstance(v, list) and all(isinstance(k, str) and k for k in v)

    if not (key_list(s["dotKeys"]) and key_list(s["dashKeys"])):
        findings.append(_finding("SET005", "dotKeys and dashKeys must be lists of key codes."))
    else:
        both = [k for k in s["dotKeys"] if k in s["dashKeys"]]
        if both:
            findings.append(_finding("SET004", "Key code in both lists: " + ", ".join(both) + "."))
    if not _in_range(s["speechRate"], 0.5, 2.0):
        findings.append(_finding("SET005", "speechRate must be from 0.5 to 2.0."))
    if not isinstance(s["voice"], str):
        findings.append(_finding("SET005", "voice must be a string."))
    if not isinstance(s["autoSpeak"], bool):
        findings.append(_finding("SET005", "autoSpeak must be true or false."))
    return _result(findings)


def validate_shortcuts(obj):
    findings = []
    if not (isinstance(obj, dict) and is_number(obj.get("schema")) and obj["schema"] == 1
            and isinstance(obj.get("shortcuts"), list)):
        return {"ok": False, "findings": [_finding("SHC005", 'Shortcuts must be {"schema":1,"shortcuts":[...]}.')]}
    seen = set()
    for i, sc in enumerate(obj["shortcuts"]):
        where = "Shortcut %d: " % (i + 1)
        sc = sc if isinstance(sc, dict) else {}
        key = sc.get("key")
        if not (isinstance(key, str) and re.fullmatch(r"[A-Z0-9]{1,6}", key)):
            findings.append(_finding("SHC001", where + "key must be 1 to 6 characters of A-Z and 0-9."))
        else:
            if key in seen:
                findings.append(_finding("SHC002", where + "duplicate key " + key + "."))
            seen.add(key)
            if len(key) == 1:
                findings.append(_finding(
                    "SHC004", where + "one-character key " + key + " replaces every single-letter word.", "warning"))
        phrase = sc.get("phrase")
        if not (isinstance(phrase, str) and 1 <= len(phrase) <= 200):
            findings.append(_finding("SHC003", where + "phrase must be 1 to 200 characters."))
    return _result(findings)


def shortcut_map(shortcuts):
    if isinstance(shortcuts, list):
        items = shortcuts
    elif isinstance(shortcuts, dict) and isinstance(shortcuts.get("shortcuts"), list):
        items = shortcuts["shortcuts"]
    else:
        items = []
    return {sc["key"].upper(): sc["phrase"] for sc in items
            if isinstance(sc, dict) and isinstance(sc.get("key"), str) and isinstance(sc.get("phrase"), str)}


class Decoder:
    """Turns timed dot and dash presses into text and events."""

    def __init__(self, settings=None, shortcuts=None):
        self.s = dict(DEFAULT_SETTINGS)
        self.s.update(settings or {})
        self.tm = timing(self.s["unitMs"])
        self.map = shortcut_map(shortcuts)
        self.reset()

    def reset(self):
        self.text = ""
        self.history = []
        self.letter = ""
        self.last = None
        self.last_key = None
        self.pending_word = False
        self.need_space = False
        self.overflow = False
        self.all = []
        self.out = []

    def _emit(self, ev):
        self.all.append(ev)
        self.out.append(ev)

    def _speak_event(self, t):
        self._emit({"type": "speak", "t": t, "text": speech_text(self.text)})

    def _add_char(self, ch, code, t):
        if self.need_space and self.text and not re.search(r"\s\Z", self.text):
            self.text += " "
        self.need_space = False
        self.text += ch
        self.pending_word = True
        self._emit({"type": "letter", "t": t, "char": ch, "code": code})
        if self.s["autoSpeak"] and ch in ".?":
            self._speak_event(t)

    def _end_letter(self, t):
        code, self.letter = self.letter, ""
        if code == ERROR_CODE:
            removed = self.text[-1:]
            self.text = self.text[:-1]
            self.pending_word = True
            self._emit({"type": "delete", "t": t, "removed": removed})
        elif code in DECODE:
            self._add_char(DECODE[code], code, t)
        elif code in COMMANDS:
            self._command(COMMANDS[code], t)
        else:
            self._emit({"type": "error", "rule": "MRS010", "t": t, "code": code,
                        "message": "Unknown code " + code + "."})

    def _command(self, name, t):
        if name == "SPEAK":
            self._speak_event(t)
        elif name == "CLEAR":
            if self.text:
                self.history.append(self.text)
            self.history = self.history[-HISTORY_MAX:]
            self.text = ""
            self.need_space = False
            self.pending_word = False
            self._emit({"type": "clear", "t": t})
        elif name == "UNDO_WORD":
            self.need_space = False
            before = self.text
            self.text = re.sub(r" +\Z", "", self.text)
            self.text = re.sub(r"\S*\Z", "", self.text, count=1)
            self.pending_word = False
            self._emit({"type": "undo_word", "t": t, "removed": before[len(self.text):]})
        elif name == "NEWLINE":
            self.text += "\n"
            self.need_space = False
            self.pending_word = False
            self._emit({"type": "newline", "t": t})

    def _end_word(self, t):
        self.pending_word = False
        if not self.text or re.search(r"\s\Z", self.text):
            return
        self._emit({"type": "word", "t": t})
        m = re.search(r"\S+\Z", self.text)
        key = m.group(0).upper()
        if key in self.map:
            self.text = self.text[:len(self.text) - len(m.group(0))] + self.map[key]
            self._emit({"type": "expand", "t": t, "key": key, "phrase": self.map[key]})
            if self.s["autoSpeak"]:
                self._speak_event(t)
        self.need_space = True

    def _advance(self, t):
        if self.last is None:
            return
        dt = t - self.last
        if self.overflow and dt >= self.tm["letterGapMs"]:
            self.overflow = False
        if self.letter and dt >= self.tm["letterGapMs"]:
            self._end_letter(t)
        if self.pending_word and not self.letter and dt >= self.tm["wordGapMs"]:
            self._end_word(t)

    def press(self, key, t):
        if key not in ("dot", "dash"):
            raise ValueError("key must be dot or dash")
        self.out = []
        self._advance(t)
        if self.last is not None and key == self.last_key and t - self.last < self.s["debounceMs"]:
            self._emit({"type": "bounce", "rule": "MRS001", "t": t, "key": key, "dtMs": t - self.last})
            return self.out
        if self.overflow:
            pass  # Ignore presses of a dropped letter until the next letter gap.
        elif len(self.letter) >= MAX_ELEMENTS:
            self.letter = ""
            self.overflow = True
            self._emit({"type": "error", "rule": "MRS002", "t": t,
                        "message": "Ninth element in one letter; letter dropped."})
        else:
            self.letter += "." if key == "dot" else "-"
        self.last = t
        self.last_key = key
        return self.out

    def tick(self, t):
        self.out = []
        self._advance(t)
        return self.out

    def events(self):
        return list(self.all)


def _spoken(events):
    return [e["text"] for e in events if e["type"] == "speak"]


def _fail(dec, rule, message, t=0):
    events = dec.events() if dec else []
    events.append({"type": "error", "rule": rule, "t": t, "message": message})
    return {"text": dec.text if dec else "", "events": events, "spoken": _spoken(events),
            "error": {"rule": rule, "message": message}}


def replay(log, settings=None, shortcuts=None):
    """Run a press log. Stops at the first bad entry (MRS020)."""
    if not (isinstance(log, dict) and is_number(log.get("schema")) and log["schema"] == 1
            and isinstance(log.get("presses"), list)):
        return _fail(None, "LOG001", 'Press log must be {"schema":1,"presses":[...]}.')
    merged = dict(settings or {})
    if is_integer(log.get("unitMs")):
        merged["unitMs"] = log["unitMs"]
    dec = Decoder(merged, shortcuts)
    prev = -math.inf
    for i, p in enumerate(log["presses"]):
        is_pair = isinstance(p, list) and len(p) > 0
        kind = p[0] if is_pair else None
        t = p[1] if isinstance(p, list) and len(p) > 1 else None
        shown = 0 if t is None or t is False or t == 0 or t == "" else t
        if kind not in ("dot", "dash", "tick"):
            return _fail(dec, "MRS020", "Entry %d: key must be dot, dash, or tick." % i, shown)
        if not is_number(t) or t < prev:
            return _fail(dec, "MRS020", "Entry %d: time decreases or is not a number." % i, shown)
        prev = t
        if kind == "tick":
            dec.tick(t)
        else:
            dec.press(kind, t)
    events = dec.events()
    return {"text": dec.text, "events": events, "spoken": _spoken(events), "error": None}
