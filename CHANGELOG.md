# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-17

### Added

- Push-to-talk dictation that types into the focused app, powered by faster-whisper (`int8`, CPU).
- In-memory audio pipeline: no audio file is ever written, and buffers are zeroed after use.
- Default hotkey `Ctrl+Alt+Space` (also `AltGr+Space` on AltGr layouts), configurable with `--hotkey`.
- The trigger key is suppressed in a low-level keyboard hook, so it never reaches the focused app.
- Typing waits for modifiers to be released, and any other key pressed while holding the hotkey cancels the utterance.
- `--offline` mode, Hugging Face telemetry disabled, and the model loaded from the local cache first.
- Options: `--model`, `--language`, `--beam-size`, `--max-seconds`, `--threads`, `--version`.
- Reproducible benchmark script (`scripts/benchmark.py`).
- 34 tests with faked keyboard, microphone, model and typing.
- CI on Windows: ruff, pytest and pip-audit.

[1.0.0]: https://github.com/VitorChantres/ditado-fw/releases/tag/v1.0.0
