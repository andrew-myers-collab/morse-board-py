# morse-board-py

[![ci](https://github.com/andrew-myers-collab/morse-board-py/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/morse-board-py/actions/workflows/ci.yml)

A person who cannot speak and has reliable control of only one or two movements (two switches, two keys, or two large screen buttons) needs a fast, low-cost way to say words. This project is a Python port of `morse-board`. It decodes timed dot and dash presses into text with stated timing rules, expands short word-list codes into full phrases, and replays press logs with a text report. It uses only the Python standard library and has no network calls.

## Quick start

Python 3.12 or later.

```
python -m morse_board demo
python -m morse_board demo samples/defects.json
python -m unittest discover -s tests -t .
```

`demo` replays four sample press logs. `demo <file>` replays one log and exits 1 when it has an error event.

## Sample output

```
morse-board replay  unit 400 ms  letter gap 1200 ms  word gap 2800 ms
hello.json     text "HELLO WORLD"                       spoken "hello world"   errors 0
shortcut.json  text "I would like some water, please."  expand WTR             errors 0
edits.json     text "HELP "                             undo 1  delete 1       errors 0
defects.json   MRS001 bounce at 30 ms; MRS002 at 4600 ms; MRS010 "..-.-." at 8200 ms   errors 2
```

Exit codes: 0 ok (the no-argument demo reports the defects file but does not count it); 1 an error event in the file you named; 2 a missing, unreadable, or invalid file, a bad press log, or a wrong command line.

## Timing

Ratios follow ITU-R M.1677-1: dash 3 units, gap inside a letter 1, between letters 3, between words 7. With two keys the decoder does not measure press length; gaps run from one accepted press to the next. At a 400 ms unit the letter gap is 1200 ms and the word gap is 2800 ms. The PARIS word (50 units) is common amateur radio practice, not an ITU text.

## Code chart and commands

Letters A-Z, digits 0-9, and `. , : ? ' - / ( ) " = + @` from ITU-R M.1677-1 (this subset only).

| Code | Action |
|------|--------|
| `..--` | SPEAK |
| `.-.-` | CLEAR (text moves to history, 20 kept) |
| `----` | UNDO_WORD |
| `---.` | NEWLINE |
| `........` | ITU error signal: delete the last character |

The four commands are not ITU characters. They are used here only as commands.

## Design notes

- The decoder is a small class (`morse_board/core.py`) that takes every time as an argument and never reads a clock, so tests and replays are exact.
- Press length is never timed. Gaps run from one accepted press to the next.
- Debounce: the same key twice inside `debounceMs` counts once (MRS001, a warning).
- Rule IDs: SET001-005 settings, SHC001-005 shortcuts, MRS001 bounce, MRS002 ninth element, MRS010 unknown code, MRS020 bad press log, LOG001 bad log shape.
- JSON is read strictly (no `NaN`), and a number such as `400.0` counts as the integer 400, as in the original.
- Golden files in `golden/` come from the original; the tests compare the port with them.

## Differences from the original

- Left out: `index.html`, `src/page.js` (the browser page, settings storage, key mapping), and the `speak()` helper for browser speech. These need a browser.
- Left out: `scripts/gen-samples.js`. The sample files are copied into `samples/`.
- The original has no JSON report. Its main output is the demo text report, which is ported. `replay()` returns the same structure as the original and is tested against JSON golden files.
- Command line: `python -m morse_board demo [file]` replaces `node demo.js [file]`.
- Phrase length (rule SHC003) counts Python characters, not JavaScript UTF-16 units. The results differ only for characters outside the Basic Multilingual Plane.
- All original rules are ported with the same rule IDs and message text.

## Limits

- No single-key (press-length) entry, iambic modes, audio tones, word prediction, or non-Latin letters.
- Changing settings starts a new text buffer.
- This README does not claim conformance with any standard.

All data is synthetic. This tool is a communication aid, not a medical device; ask the user's speech-language professional about the access method.

## License

MIT. See `LICENSE`.
