import json
import os
import subprocess
import sys
import unittest

from morse_board import core

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLDEN = os.path.join(ROOT, "golden")
with open(os.path.join(GOLDEN, "index.json"), encoding="utf-8") as _f:
    INDEX = json.load(_f)
CASES = [n for n in INDEX if not n.startswith("_")]


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8", newline="") as f:
        return f.read().replace("\r\n", "\n")


def dump(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def run_cli(*args):
    p = subprocess.run([sys.executable, "-m", "morse_board", *args], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout.replace("\r\n", "\n"), p.stderr.replace("\r\n", "\n")


def send(dec, code, t0=0):
    """Send a code string: letters split by space, words by ' / '."""
    t, first, gap = t0, True, 1300
    for tok in code.split(" "):
        if tok == "/":
            gap = 2900
            continue
        if not first:
            t += gap
        gap, first = 1300, False
        for c in tok:
            dec.press("dot" if c == "." else "dash", t)
            t += 200
        t -= 200
    return t


def mk(**settings):
    return core.Decoder(dict(unitMs=400, debounceMs=60, **settings), core.DEFAULT_SHORTCUTS)


def type_text(dec, text):
    t = send(dec, core.encode(text)["code"])
    dec.tick(t + 1200)
    return dec


class GoldenReplay(unittest.TestCase):
    def test_replay_matches_original(self):
        for name in CASES:
            with self.subTest(case=name):
                log = json.loads(read("golden", name, name + ".json"))
                settings = dict(core.DEFAULT_SETTINGS)
                if INDEX[name]["settings"]:
                    settings.update(json.loads(read("golden", name, "settings.json")))
                got = core.replay(log, settings, core.DEFAULT_SHORTCUTS)
                self.assertEqual(dump(got), read("golden", name, "replay.json"))

    def test_golden_has_enough_cases(self):
        self.assertGreaterEqual(len(CASES), 3)
        names = set(CASES)
        self.assertTrue({"hello", "defects", "bad-times"} <= names)


class GoldenDemo(unittest.TestCase):
    def test_demo_file_output_and_exit(self):
        for name in CASES:
            with self.subTest(case=name):
                code, out, err = run_cli("demo", os.path.join("golden", name, name + ".json"))
                self.assertEqual(out, read("golden", name, "demo.txt"))
                self.assertEqual(err, read("golden", name, "demo.err.txt"))
                self.assertEqual(code, INDEX[name]["demoExit"])

    def test_default_demo_matches_original(self):
        code, out, _ = run_cli("demo")
        self.assertEqual(code, 0)
        self.assertEqual(out, read("golden", "demo-default.txt"))

    def test_demo_error_events_exit_one_with_file(self):
        self.assertEqual(run_cli("demo", "samples/defects.json")[0], 1)

    def test_demo_default_reports_defects_without_failing(self):
        code, out, _ = run_cli("demo")
        self.assertIn("errors 2", out)
        self.assertEqual(code, 0)

    def test_sample_files_are_replayed_the_same_way(self):
        for name in ("hello", "shortcut", "edits", "defects", "bad-times"):
            self.assertEqual(read("samples", name + ".json"), read("golden", name, name + ".json"))


class GoldenValidate(unittest.TestCase):
    def check(self, fn, names):
        for n in names:
            with self.subTest(case=n):
                obj = json.loads(read("golden", "validate", n + ".json"))
                self.assertEqual(dump(fn(obj)), read("golden", "validate", n + ".expected.json"))

    def test_settings(self):
        self.check(core.validate_settings,
                   ["settings-default", "settings-bad", "settings-types", "settings-notobj"])

    def test_shortcuts(self):
        self.check(core.validate_shortcuts, ["shortcuts-default", "shortcuts-bad", "shortcuts-notlist"])

    def test_speech_text_and_encode(self):
        for item in json.loads(read("golden", "speech.json")):
            self.assertEqual(core.speech_text(item["input"]), item["output"])
        for item in json.loads(read("golden", "encode.json")):
            self.assertEqual(core.encode(item["input"]), item["output"])


class Table(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(core.CODE), 49)
        self.assertEqual(len(core.DECODE), 49)

    def test_inverse_and_length(self):
        for ch, code in core.CODE.items():
            self.assertEqual(core.DECODE[code], ch)
            self.assertLessEqual(len(code), 8)

    def test_commands_do_not_clash(self):
        for c in core.COMMANDS:
            self.assertNotIn(c, core.DECODE)
        self.assertNotIn(core.ERROR_CODE, core.DECODE)

    def test_timing_and_wpm(self):
        self.assertEqual(core.timing(400), {"unitMs": 400, "letterGapMs": 1200, "wordGapMs": 2800})
        self.assertEqual(core.unit_from_wpm(20), 60)

    def test_encode_sos_and_unknown(self):
        self.assertEqual(core.encode("SOS"), {"code": "... --- ...", "unknown": []})
        self.assertEqual(core.encode("A~B")["unknown"], ["~"])


class DecoderRules(unittest.TestCase):
    def test_hello_world(self):
        self.assertEqual(type_text(mk(), "hello world").text, "HELLO WORLD")

    def test_bounce_mrs001_fires(self):
        dec = mk()
        dec.press("dot", 0)
        ev = dec.press("dot", 30)
        self.assertEqual([e["rule"] for e in ev], ["MRS001"])
        self.assertEqual(ev[0]["dtMs"], 30)

    def test_bounce_mrs001_other_key_or_late_does_not_fire(self):
        dec = mk()
        dec.press("dot", 0)
        self.assertEqual(dec.press("dash", 30), [])
        self.assertEqual(dec.press("dash", 90), [])

    def test_ninth_element_mrs002_fires(self):
        dec = mk()
        for i in range(9):
            dec.press("dot", i * 200)
        dec.tick(9 * 200 + 1300)
        self.assertEqual([e["rule"] for e in dec.events()], ["MRS002"])
        self.assertEqual(dec.text, "")

    def test_eight_elements_do_not_fire_mrs002(self):
        dec = mk()
        for i in range(8):
            dec.press("dot", i * 200)
        dec.tick(8 * 200 + 1300)
        self.assertEqual([e["type"] for e in dec.events()], ["delete"])

    def test_unknown_code_mrs010_fires(self):
        dec = mk()
        send(dec, "..-.-.")
        dec.tick(10000)
        ev = dec.events()
        self.assertEqual(ev[0]["rule"], "MRS010")
        self.assertEqual(ev[0]["code"], "..-.-.")

    def test_known_code_does_not_fire_mrs010(self):
        dec = type_text(mk(), "A")
        self.assertEqual([e["type"] for e in dec.events()], ["letter"])

    def test_error_signal_deletes_last_character(self):
        dec = mk()
        t = send(dec, core.encode("AB")["code"] + " " + core.ERROR_CODE)
        dec.tick(t + 1300)
        self.assertEqual(dec.text, "A")

    def test_undo_word(self):
        dec = mk()
        t = send(dec, core.encode("AB CD")["code"] + " ----")
        dec.tick(t + 1300)
        self.assertEqual(dec.text, "AB ")

    def test_shortcut_expands_after_word_gap(self):
        dec = type_text(mk(), "WTR")
        dec.tick(10 ** 6)
        self.assertEqual(dec.text, "I would like some water, please.")
        self.assertEqual([e["key"] for e in dec.events() if e["type"] == "expand"], ["WTR"])

    def test_clear_moves_text_to_history(self):
        dec = mk()
        t = send(dec, core.encode("AB")["code"] + " .-.-")
        dec.tick(t + 1300)
        self.assertEqual((dec.text, dec.history), ("", ["AB"]))

    def test_press_rejects_bad_key(self):
        with self.assertRaises(ValueError):
            mk().press("up", 0)

    def test_speech_text_single_i(self):
        self.assertEqual(core.speech_text("I AM I\nOK"), "I am I. ok")


class SettingsRules(unittest.TestCase):
    def rules(self, **kw):
        return [f["rule"] for f in core.validate_settings(kw)["findings"]]

    def test_defaults_ok(self):
        self.assertEqual(core.validate_settings(core.DEFAULT_SETTINGS), {"ok": True, "findings": []})

    def test_set001(self):
        self.assertEqual(self.rules(schema=2), ["SET001"])
        self.assertEqual([f["rule"] for f in core.validate_settings([])["findings"]], ["SET001"])

    def test_set002(self):
        self.assertEqual(self.rules(unitMs=50), ["SET002"])
        self.assertEqual(self.rules(unitMs=100), [])

    def test_set003(self):
        self.assertEqual(self.rules(debounceMs=301), ["SET003"])
        self.assertEqual(self.rules(debounceMs=0), [])

    def test_set004(self):
        self.assertEqual(self.rules(dotKeys=["A"], dashKeys=["A"]), ["SET004"])

    def test_set005(self):
        self.assertEqual(self.rules(speechRate=3), ["SET005"])
        self.assertEqual(self.rules(autoSpeak="yes"), ["SET005"])
        self.assertEqual(self.rules(dotKeys=[""]), ["SET005"])


class ShortcutRules(unittest.TestCase):
    def rules(self, items):
        return [f["rule"] for f in core.validate_shortcuts({"schema": 1, "shortcuts": items})["findings"]]

    def test_defaults_ok(self):
        self.assertTrue(core.validate_shortcuts(core.DEFAULT_SHORTCUTS)["ok"])

    def test_shc001(self):
        self.assertEqual(self.rules([{"key": "ab", "phrase": "x"}]), ["SHC001"])

    def test_shc002(self):
        self.assertEqual(self.rules([{"key": "AB", "phrase": "x"}, {"key": "AB", "phrase": "y"}]), ["SHC002"])

    def test_shc003(self):
        self.assertEqual(self.rules([{"key": "AB", "phrase": ""}]), ["SHC003"])
        self.assertEqual(self.rules([{"key": "AB", "phrase": "x" * 200}]), [])

    def test_shc004_is_warning_and_ok_stays_true(self):
        r = core.validate_shortcuts({"schema": 1, "shortcuts": [{"key": "A", "phrase": "x"}]})
        self.assertEqual(r["findings"][0]["rule"], "SHC004")
        self.assertEqual(r["findings"][0]["level"], "warning")
        self.assertTrue(r["ok"])

    def test_shc005(self):
        self.assertEqual([f["rule"] for f in core.validate_shortcuts({"schema": 1})["findings"]], ["SHC005"])


class ReplayRules(unittest.TestCase):
    def test_log001(self):
        self.assertEqual(core.replay({"schema": 2, "presses": []})["error"]["rule"], "LOG001")

    def test_mrs020_decreasing_time(self):
        r = core.replay({"schema": 1, "presses": [["dot", 500], ["dot", 300]]})
        self.assertEqual(r["error"]["rule"], "MRS020")
        self.assertEqual(r["events"][-1]["t"], 300)

    def test_mrs020_bad_kind(self):
        self.assertEqual(core.replay({"schema": 1, "presses": [["key", 0]]})["error"]["rule"], "MRS020")

    def test_valid_log_has_no_error(self):
        self.assertIsNone(core.replay({"schema": 1, "presses": [["tick", 0]]})["error"])


class InputErrors(unittest.TestCase):
    def test_missing_file_exits_two(self):
        code, _, err = run_cli("demo", "no-such-file.json")
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_empty_file_exits_two(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "empty.json")
            with open(path, "w"):
                pass
            self.assertEqual(run_cli("demo", path)[0], 2)

    def test_invalid_json_exits_two(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "bad.json")
            with open(path, "w") as f:
                f.write("{not json")
            self.assertEqual(run_cli("demo", path)[0], 2)

    def test_bad_value_exits_two(self):
        self.assertEqual(run_cli("demo", "samples/bad-times.json")[0], 2)

    def test_wrong_option_exits_two(self):
        self.assertEqual(run_cli("--nope")[0], 2)
        self.assertEqual(run_cli()[0], 2)
        self.assertEqual(run_cli("demo", "a", "b")[0], 2)


if __name__ == "__main__":
    unittest.main()
