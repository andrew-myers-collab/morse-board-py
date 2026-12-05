# Golden files

Made by running the original `morse-board` (JavaScript) on its synthetic sample press logs and on a few
extra synthetic logs. Nothing here is invented by hand.

- `<case>/<case>.json`: press log input. `settings.json` (when present): settings used for the replay.
- `<case>/replay.json`: result of the original `replay()` (text, events, spoken, error).
- `<case>/demo.txt`, `demo.err.txt`: stdout and stderr of the original `demo.js <file>`. Exit codes are in `index.json`.
- `demo-default.txt`: stdout of the original `demo.js` with no argument.
- `validate/`: inputs and results of the original settings and shortcuts validators.
- `speech.json`, `encode.json`: results of the original `speechText()` and `encode()`.

Cases: `hello` (clean), `shortcut`, `edits`, `defects` (planted defects), `bad-times` (MRS020),
`commands` (newline, clear, auto speak), `overflow-log`, `bad-log` (LOG001), `bad-kind` (MRS020).
