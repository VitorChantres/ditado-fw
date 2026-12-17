# ditado

**Offline, privacy-first push-to-talk dictation for Windows.** Hold a hotkey, speak, release: the text is typed wherever your cursor is. The audio never touches the disk or the network.

[![CI](https://github.com/VitorChantres/ditado-fw/actions/workflows/ci.yml/badge.svg)](https://github.com/VitorChantres/ditado-fw/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![Windows](https://img.shields.io/badge/platform-Windows-0078D6)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

English · [Português](README.pt-BR.md)

![Demo: holding AltGr+Space, speaking, and the text appearing in an editor](docs/demo.gif)

## Why

Windows' built-in voice typing (`Win+H`) struggles with Portuguese and relies on Microsoft's online speech service. Popular Whisper-based desktop apps fix the accuracy, but they write recordings to disk for history or recovery, and delete them only later, if at all.

`ditado` keeps the accuracy of Whisper and takes a strict privacy stance: **audio exists only in RAM, only while it is being transcribed.**

## Features

- **Works in any app.** Text is typed into the focused window, like a keyboard.
- **Fully offline** after the one-time model download. The `--offline` flag makes this a hard guarantee.
- **No audio files, ever.** The microphone streams into memory, and the buffer is zeroed after use.
- **No text logs.** The console shows only durations and character counts.
- **Clipboard untouched.** Nothing ends up in the `Win+V` history.
- **Hotkey designed for daily use.** `Ctrl+Alt+Space`, or `AltGr+Space` with one hand. The trigger key never leaks into the focused app.
- **Runs on a laptop CPU.** No GPU needed. About 4 s to transcribe 18 s of speech on an 11th-gen Intel Core.

## Quick start

```powershell
git clone https://github.com/VitorChantres/ditado-fw.git
cd ditado-fw
python -m venv .venv
.venv\Scripts\pip install .
.venv\Scripts\ditado
```

The first run downloads the `small` model (~480 MB) to `%USERPROFILE%\.cache\huggingface`. Wait for `Ready.`, click where you want the text, **hold `Ctrl+Alt+Space`, speak, and release.**

### One-handed: AltGr+Space

On keyboards with an **AltGr** key, such as the Brazilian ABNT2 layout, Windows reports AltGr as Ctrl+Alt. **Holding AltGr+Space works exactly like Ctrl+Alt+Space**, with no setup.

### Hotkey behavior

| You do | What happens |
|---|---|
| Hold the hotkey, speak, release | Text is typed, followed by a space so the next utterance flows on |
| Release Ctrl/Alt before Space | Same as above: releasing any key of the hotkey ends the utterance |
| Press another key while holding | The utterance is discarded and nothing is typed |
| Tap for less than 0.4 s | Ignored |
| Press Space alone | Goes to the app as usual |

### Options

| Option | Default | Description |
|---|---|---|
| `--model` | `small` | `tiny`, `base`, `small`, `medium`, `large-v3-turbo` |
| `--hotkey` | `ctrl+alt+space` | Modifiers (`ctrl`, `alt`, `shift`, `win`) plus one key: a letter or a [pynput key name](https://pynput.readthedocs.io/en/latest/keyboard.html#pynput.keyboard.Key). Examples: `ctrl+shift+d`, `f8`, `ctrl_r` |
| `--language` | `pt` | Spoken language. Pinning it avoids misdetection on short phrases. |
| `--beam-size` | `1` | `5` is slightly more accurate on hard audio, but about 1.7× slower |
| `--max-seconds` | `120` | Longest utterance kept. Anything beyond that is cut off. |
| `--threads` | `0` | CPU threads (`0` = automatic) |
| `--offline` | off | Never touch the network. Fails if the model is not cached yet. |

## How it works

```mermaid
flowchart LR
    KB([Keyboard]) -->|low-level hook| F[Hotkey filter<br/>hides the trigger key]
    KB -->|other keys| CB[pynput callbacks]
    F -->|start / stop| Q[(command queue)]
    CB -->|cancel / stop| Q
    Q --> CT[Control thread]
    CT -->|opens| MIC[Microphone<br/>RAM buffer]
    MIC -->|utterance| AQ[(audio queue)]
    AQ --> W[Worker thread<br/>faster-whisper int8]
    W -->|after Ctrl/Alt are released| OUT([Text typed into<br/>the focused app])
    W -->|zeroes the buffer| X([Audio discarded])
```

Each thread owns one job, and they only talk through queues, so there is no shared-state race:

| Thread | Responsibility |
|---|---|
| Keyboard hook | Decides if the trigger key is ours and hides it from the focused app. Only enqueues commands. |
| pynput callbacks | Watch the other keys: cancel on any other key, stop when a modifier is released. |
| Control | The only place that changes recording state or opens the microphone. |
| Worker | Transcribes, waits for modifiers to be released, types, and wipes the audio. |

## Design decisions

| Problem | Decision | Why |
|---|---|---|
| Recordings on disk are a privacy liability | Capture with `sounddevice` into NumPy arrays and pass them straight to `faster-whisper`. Zero the buffers after use. | No temp file means nothing to leak, recover or forget to delete. |
| Holding Space would type spaces into the app | Handle the trigger in a Windows low-level hook (`win32_event_filter`) and suppress it there | The focused app never sees the hotkey, while a plain Space still works |
| Windows silently removes hooks that answer slowly (`LowLevelHooksTimeout`) | The hook only enqueues commands. A separate control thread opens the microphone. | Opening an audio device can take hundreds of ms. The hook must return immediately. |
| Typing while Ctrl/Alt are down fires shortcuts (Ctrl+Alt+letter) | Before typing, poll the physical key state (`GetAsyncKeyState`) until every modifier is up | Uses the OS state rather than tracked events, so a missed key-up can never leave a key "stuck" |
| Pasting would expose text in the clipboard history | Type via `SendInput` Unicode events (pynput) | Nothing lands in `Win+V` or in cloud clipboard sync |
| Our own typing re-enters the keyboard hook | Ignore events flagged `LLKHF_INJECTED` | Prevents self-cancellation and feedback loops |
| Latency vs. accuracy on CPU | Defaults are `small`, `int8` and `beam_size=1` | Measured: `beam_size=5` was about 1.7× slower with the same output on test speech |
| Network use | Load with `local_files_only=True` first, and disable Hugging Face telemetry | After the first download the app never needs the network. `--offline` enforces it. |

## Privacy

| Data | Where it goes |
|---|---|
| Audio | RAM only. It is zeroed and released after transcription, never written to disk and never sent anywhere. |
| Transcribed text | Typed into the focused app only. It is not logged, not printed and not put on the clipboard. |
| Network | Used once, to download the model from Hugging Face. Use `--offline` to forbid it afterwards. |

One caveat: like any process, if RAM runs out, Windows may page memory to `pagefile.sys`. With short utterances this is unlikely, and the result is never a playable audio file.

## Performance

Measured on an Intel Core 11th gen (8 threads, Iris Xe integrated graphics, no dedicated GPU), with `int8` and `beam_size=1`:

| Utterance | `base` | `small` (default) |
|---|---|---|
| ~18 s | 1.9 s | 4.1 s |
| ~37 s | 3.3 s | 8.2 s |
| ~74 s | 4.7 s | 14.2 s |

Latency grows with utterance length, so **speak in chunks of up to ~30 s** for a responsive feel. `small` is noticeably more accurate than `base` in Portuguese. `medium` and `large-v3-turbo` are more accurate still, but too slow for dictation on CPU.

Reproduce the numbers on your machine:

```powershell
.venv\Scripts\python scripts\benchmark.py --synthetic
```

The `--synthetic` flag uses Windows' built-in Portuguese voice and deletes its temporary clips afterwards. You can also pass your own 16 kHz mono WAV files.

## Development

```powershell
.venv\Scripts\pip install -e ".[dev]"
.venv\Scripts\pytest            # 34 tests, hardware faked: no microphone or model needed
.venv\Scripts\ruff check .
.venv\Scripts\ruff format --check .
.venv\Scripts\pip-audit --skip-editable
```

CI runs all of the above on `windows-latest` for every push and pull request.

```
src/ditado/
├── cli.py        # argument parsing, entry point
├── app.py        # threads, hotkey state machine, transcription loop
├── hotkey.py     # hotkey parsing, Windows key state
├── recorder.py   # microphone -> RAM
└── model.py      # model loading, offline mode
tests/            # fakes for keyboard, microphone, model and typing
scripts/benchmark.py
```

## Limitations

- **Windows only.** It relies on the Win32 low-level keyboard hook and `GetAsyncKeyState`.
- Apps running **as administrator** won't receive the text unless `ditado` also runs elevated (Windows UIPI).
- Some games and anti-cheat software block simulated typing.
- It uses the **default microphone**. Change it in Settings > System > Sound > Input.
- If another app uses the same hotkey, both react. Pick another one with `--hotkey`.

## Built with

[faster-whisper](https://github.com/SYSTRAN/faster-whisper) (CTranslate2 + Silero VAD) · [sounddevice](https://github.com/spatialaudio/python-sounddevice) · [pynput](https://github.com/moses-palmer/pynput) · [NumPy](https://numpy.org)

## License

[MIT](LICENSE) © Vitor Chantres
