"""Fakes for the hardware edges: keyboard state, microphone, model and typing."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from ditado.app import Dictation
from ditado.hotkey import Hotkey
from ditado.recorder import SAMPLE_RATE

VK_SPACE, VK_CTRL, VK_ALT = 0x20, 0x11, 0x12
KEYDOWN, KEYUP, SYSKEYDOWN, SYSKEYUP = 0x0100, 0x0101, 0x0104, 0x0105


class FakeKeys:
    """Physical key state, as GetAsyncKeyState would report it."""

    def __init__(self) -> None:
        self.down: set[int] = set()

    def __call__(self, vk: int) -> bool:
        return vk in self.down


class FakeRecorder:
    max_seconds = 120.0

    def __init__(self, seconds: float = 1.0) -> None:
        self.seconds = seconds
        self.truncated = False
        self.started = 0

    def start(self) -> None:
        self.started += 1

    def stop(self) -> np.ndarray:
        return np.full(int(self.seconds * SAMPLE_RATE), 0.5, dtype=np.float32)


class FakeModel:
    def __init__(self, text: str = "olá mundo") -> None:
        self.text = text
        self.calls: list[dict] = []

    def transcribe(self, audio, **kwargs):
        self.calls.append(kwargs)
        return iter([SimpleNamespace(text=f" {self.text} ")] if self.text else []), None


class FakeTyper:
    def __init__(self) -> None:
        self.typed: list[str] = []

    def type(self, text: str) -> None:
        self.typed.append(text)


class FakeListener:
    def __init__(self) -> None:
        self.suppressed = 0

    def suppress_event(self) -> None:
        self.suppressed += 1


def key_event(vk: int, injected: bool = False) -> SimpleNamespace:
    return SimpleNamespace(vkCode=vk, flags=0x10 if injected else 0)


@pytest.fixture
def keys() -> FakeKeys:
    return FakeKeys()


@pytest.fixture
def make_dictation(keys):
    def _make(hotkey: str = "ctrl+alt+space", **kwargs) -> Dictation:
        d = Dictation(
            Hotkey(hotkey),
            kwargs.pop("model", FakeModel()),
            kwargs.pop("recorder", FakeRecorder()),
            kwargs.pop("typer", FakeTyper()),
            key_state=keys,
            log=lambda _msg: None,
            **kwargs,
        )
        d.listener = FakeListener()
        return d

    return _make


def drain(d: Dictation) -> None:
    """Run the control thread synchronously over the queued commands."""
    d.commands.put(None)
    d.control_loop()
