"""Replay press logs and print a report. Exit 0 ok, 1 error event, 2 bad file."""
import os
import sys

from . import core

SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples")
DEFAULT_FILES = ["hello.json", "shortcut.json", "edits.json", "defects.json"]


def load(path):
    """Return the parsed JSON, or None when the file cannot be read or parsed."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return core.parse_json(f.read())
    except (OSError, ValueError):
        return None


def _empty(v):
    # JSON values that are false in a truth test: null, false, 0, empty string.
    return v is None or v is False or v == 0 or v == ""


def report_line(name, log):
    r = core.replay(log, core.DEFAULT_SETTINGS, core.DEFAULT_SHORTCUTS)
    events = r["events"]
    errors = [e for e in events if e["type"] == "error"]
    bounces = [e for e in events if e["type"] == "bounce"]
    base = name.ljust(15)
    if errors or bounces:
        parts = ["MRS001 bounce at %s ms" % e["dtMs"] for e in bounces]
        for e in errors:
            if e["rule"] == "MRS010":
                parts.append('%s "%s" at %s ms' % (e["rule"], e["code"], e["t"]))
            else:
                parts.append("%s at %s ms" % (e["rule"], e["t"]))
        return r, "%s%s   errors %d" % (base, "; ".join(parts), len(errors))
    count = lambda kind: sum(1 for e in events if e["type"] == kind)
    expands = [e["key"] for e in events if e["type"] == "expand"]
    if expands:
        what = "expand " + " ".join(expands)
    elif count("undo_word") or count("delete"):
        what = "undo %d  delete %d" % (count("undo_word"), count("delete"))
    elif r["spoken"]:
        what = 'spoken "%s"' % " ".join(r["spoken"])
    else:
        what = ""
    col2 = ('text "%s"' % r["text"]).ljust(41)
    return r, "%s%s%serrors 0" % (base, col2, what.ljust(23))


def main(args):
    arg = args[0] if args else None
    here = [os.path.join(SAMPLES, f) for f in DEFAULT_FILES]
    files = [arg] if arg else here
    logs = [(f, load(f)) for f in files]
    for f, log in logs:
        if _empty(log):
            print("demo: cannot read %s" % f, file=sys.stderr)
            return 2
    first = logs[0][1]
    unit = first.get("unitMs") if isinstance(first, dict) else None
    if not core.is_integer(unit):
        unit = core.DEFAULT_SETTINGS["unitMs"]
    tm = core.timing(unit)
    print("morse-board replay  unit %s ms  letter gap %s ms  word gap %s ms"
          % (tm["unitMs"], tm["letterGapMs"], tm["wordGapMs"]))
    code = 0
    for f, log in logs:
        r, text = report_line(os.path.basename(f), log)
        print(text)
        if r["error"]:
            print("demo: %s %s" % (r["error"]["rule"], r["error"]["message"]), file=sys.stderr)
            return 2
        # With no argument the defects file is reported, not counted.
        if arg and any(e["type"] == "error" for e in r["events"]):
            code = 1
    return code
