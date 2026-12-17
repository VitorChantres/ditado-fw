"""Push-to-talk dictation loop.

Threads and what each one owns:

* **keyboard hook** (Windows low-level hook, via pynput's ``win32_event_filter``):
  decides whether the trigger key belongs to us and hides it from the focused app.
  It only enqueues commands, because Windows silently removes hooks that answer slowly.
* **pynput callbacks**: watch the other keys (cancel / modifier release) and enqueue commands.
* **control thread**: the only one that changes recording state or opens the microphone.
* **worker thread**: transcribes utterances and types the text.
"""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable
from typing import Any, Protocol

import numpy as np

from ditado.hotkey import ALL_MODIFIER_VKS, Hotkey, KeyState, is_pressed, key_name
from ditado.recorder import SAMPLE_RATE, Recorder

MIN_SECONDS = 0.4  # shorter presses are treated as accidental taps

# Windows low-level keyboard hook constants
WM_KEYDOWN, WM_SYSKEYDOWN = 0x0100, 0x0104
LLKHF_INJECTED = 0x10


class Transcriber(Protocol):
    def transcribe(self, audio: np.ndarray, **kwargs: Any) -> tuple[Any, Any]: ...


class Typer(Protocol):
    def type(self, text: str) -> None: ...


class Dictation:
    def __init__(
        self,
        hotkey: Hotkey,
        model: Transcriber,
        recorder: Recorder,
        typer: Typer,
        *,
        language: str = "pt",
        beam_size: int = 1,
        key_state: KeyState = is_pressed,
        log: Callable[[str], None] = print,
    ) -> None:
        self.hotkey = hotkey
        self.model = model
        self.recorder = recorder
        self.typer = typer
        self.language = language
        self.beam_size = beam_size
        self._key_state = key_state
        self._log = log
        self.audio_queue: queue.Queue[np.ndarray | None] = queue.Queue()
        self.commands: queue.Queue[str | None] = queue.Queue()
        self.listener: Any = None
        self.recording = False  # written only by the control thread
        self.trigger_down = False  # written only by the hook: the trigger keydown was ours
        self.cancelled = False
        self.started_at = 0.0

    # ----- keyboard hook (must return fast) -----
    def event_filter(self, msg: int, data: Any) -> bool:
        """Handle the trigger key inside the hook so it can be hidden from the focused app.

        Returning False keeps the event away from on_press/on_release.
        """
        if data.flags & LLKHF_INJECTED:
            return False  # our own typing is not user input
        if data.vkCode != self.hotkey.vk:
            return True
        if msg in (WM_KEYDOWN, WM_SYSKEYDOWN):
            if not self.trigger_down:  # auto-repeat while held is ignored
                if not self.hotkey.modifiers_held(self._key_state):
                    return True  # e.g. a plain Space goes through untouched
                self.trigger_down = True
                self.commands.put("start")
        else:
            if not self.trigger_down:
                return True
            self.trigger_down = False
            self.commands.put("stop")
        if not self.hotkey.trigger_is_modifier and self.listener is not None:
            self.listener.suppress_event()  # the focused app never sees the trigger key
        return False

    # ----- pynput callbacks -----
    def on_press(self, key: Any) -> None:
        if not self.hotkey.is_required_modifier(key_name(key)):
            self.commands.put("other_key")

    def on_release(self, key: Any) -> None:
        # Releasing Ctrl or Alt before the trigger also ends the utterance.
        if self.hotkey.is_required_modifier(key_name(key)):
            self.commands.put("stop")

    # ----- control thread -----
    def control_loop(self) -> None:
        while (command := self.commands.get()) is not None:
            if command == "start" and not self.recording:
                self._start()
            elif command == "stop":
                self._stop()
            elif command == "other_key" and self.recording:
                self.cancelled = True  # e.g. Ctrl+C while holding the hotkey: not dictation

    def _start(self) -> None:
        self.recording, self.cancelled, self.started_at = True, False, time.monotonic()
        try:
            self.recorder.start()
        except Exception as error:  # microphone unavailable
            self.recording = False
            self._log(f"Could not open the microphone: {error}")

    def _stop(self) -> None:
        if not self.recording:
            return
        self.recording = False
        audio = self.recorder.stop()
        if self.cancelled or time.monotonic() - self.started_at < MIN_SECONDS:
            audio.fill(0)
            return
        if self.recorder.truncated:
            self._log(f"Warning: over {self.recorder.max_seconds:.0f} s; the end was cut off.")
        self.audio_queue.put(audio)

    # ----- worker thread -----
    def worker_loop(self) -> None:
        while (audio := self.audio_queue.get()) is not None:
            try:
                self.transcribe(audio)
            except Exception as error:
                self._log(f"Transcription failed: {type(error).__name__}")
            finally:
                audio.fill(0)  # wipe the utterance from memory
                del audio

    def transcribe(self, audio: np.ndarray) -> None:
        started = time.monotonic()
        segments, _ = self.model.transcribe(
            audio,
            language=self.language,
            beam_size=self.beam_size,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        text = " ".join(s.text.strip() for s in segments).strip()
        seconds = len(audio) / SAMPLE_RATE
        if not text:
            self._log(f"{seconds:.1f} s of audio, nothing recognized.")
            return
        # Typing while Ctrl/Alt are still down would fire a burst of shortcuts.
        while any(self._key_state(vk) for vk in ALL_MODIFIER_VKS):
            time.sleep(0.05)
        self.typer.type(text + " ")
        # The text itself is never logged.
        self._log(
            f"{seconds:.1f} s of audio -> {len(text)} chars in {time.monotonic() - started:.1f} s"
        )

    # ----- main loop -----
    def run(self) -> None:
        from pynput import keyboard

        threading.Thread(target=self.worker_loop, daemon=True).start()
        threading.Thread(target=self.control_loop, daemon=True).start()
        self._log(f"Ready. Hold [{self.hotkey.label}], speak, release. Ctrl+C here to quit.")
        self.listener = keyboard.Listener(
            on_press=self.on_press, on_release=self.on_release, win32_event_filter=self.event_filter
        )
        with self.listener as listener:
            try:
                while (
                    listener.is_alive()
                ):  # join with a timeout: Ctrl+C only arrives this way on Windows
                    listener.join(0.5)
            except KeyboardInterrupt:
                pass
        self.commands.put(None)
        self.audio_queue.put(None)
