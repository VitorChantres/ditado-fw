import threading
import time

import numpy as np
from conftest import (
    KEYDOWN,
    SYSKEYDOWN,
    SYSKEYUP,
    VK_ALT,
    VK_CTRL,
    VK_SPACE,
    FakeModel,
    FakeRecorder,
    FakeTyper,
    drain,
    key_event,
)
from pynput import keyboard


def hold_hotkey(d, keys):
    keys.down = {VK_CTRL, VK_ALT}
    result = d.event_filter(SYSKEYDOWN, key_event(VK_SPACE))
    drain(d)
    d.started_at -= 1  # pretend the user spoke for a second
    return result


def release_space(d, keys):
    d.event_filter(SYSKEYUP, key_event(VK_SPACE))
    drain(d)


# ----- keyboard hook -----
def test_plain_space_passes_through(make_dictation):
    d = make_dictation()
    assert d.event_filter(KEYDOWN, key_event(VK_SPACE)) is True
    assert d.commands.empty()
    assert d.listener.suppressed == 0


def test_hotkey_starts_recording_and_hides_space(make_dictation, keys):
    d = make_dictation()
    assert hold_hotkey(d, keys) is False
    assert d.recording
    assert d.listener.suppressed == 1


def test_auto_repeat_is_hidden_but_ignored(make_dictation, keys):
    d = make_dictation()
    hold_hotkey(d, keys)
    assert d.event_filter(SYSKEYDOWN, key_event(VK_SPACE)) is False
    assert d.commands.empty()
    assert d.recorder.started == 1


def test_releasing_space_queues_the_utterance(make_dictation, keys):
    d = make_dictation()
    hold_hotkey(d, keys)
    release_space(d, keys)
    assert not d.recording
    assert d.audio_queue.qsize() == 1


def test_releasing_a_modifier_first_also_ends_the_utterance(make_dictation, keys):
    d = make_dictation()
    hold_hotkey(d, keys)
    d.on_release(keyboard.Key.ctrl_l)
    drain(d)
    assert not d.recording
    assert d.audio_queue.qsize() == 1


def test_other_key_cancels(make_dictation, keys):
    d = make_dictation()
    hold_hotkey(d, keys)
    d.on_press(keyboard.KeyCode.from_char("c"))
    release_space(d, keys)
    assert d.audio_queue.empty()


def test_short_tap_is_ignored(make_dictation, keys):
    d = make_dictation()
    keys.down = {VK_CTRL, VK_ALT}
    d.event_filter(SYSKEYDOWN, key_event(VK_SPACE))
    drain(d)
    release_space(d, keys)
    assert d.audio_queue.empty()


def test_our_own_typing_is_ignored(make_dictation):
    d = make_dictation()
    assert d.event_filter(KEYDOWN, key_event(VK_SPACE, injected=True)) is False
    assert d.commands.empty()


def test_single_modifier_hotkey_is_not_suppressed(make_dictation):
    d = make_dictation("ctrl_r")
    d.event_filter(KEYDOWN, key_event(0xA3))
    drain(d)
    assert d.recording
    assert d.listener.suppressed == 0


def test_microphone_failure_does_not_crash(make_dictation, keys):
    class BrokenRecorder(FakeRecorder):
        def start(self):
            raise OSError("no input device")

    d = make_dictation(recorder=BrokenRecorder())
    hold_hotkey(d, keys)
    assert not d.recording


# ----- worker -----
def test_transcription_is_typed_with_trailing_space(make_dictation):
    typer, model = FakeTyper(), FakeModel("bom dia")
    d = make_dictation(typer=typer, model=model, language="pt", beam_size=1)
    d.transcribe(np.zeros(16_000, dtype=np.float32))
    assert typer.typed == ["bom dia "]
    assert model.calls[0]["language"] == "pt"
    assert model.calls[0]["beam_size"] == 1


def test_nothing_is_typed_when_nothing_is_recognized(make_dictation):
    typer = FakeTyper()
    d = make_dictation(typer=typer, model=FakeModel(""))
    d.transcribe(np.zeros(16_000, dtype=np.float32))
    assert typer.typed == []


def test_typing_waits_for_modifiers_to_be_released(make_dictation, keys):
    typer = FakeTyper()
    d = make_dictation(typer=typer)
    keys.down = {VK_CTRL}
    worker = threading.Thread(target=d.transcribe, args=(np.zeros(16_000, dtype=np.float32),))
    worker.start()
    time.sleep(0.2)
    assert typer.typed == []  # still waiting: typing now would fire Ctrl shortcuts
    keys.down = set()
    worker.join(timeout=2)
    assert typer.typed == ["olá mundo "]


def test_worker_wipes_audio_after_use(make_dictation):
    d = make_dictation()
    audio = np.full(16_000, 0.5, dtype=np.float32)
    d.audio_queue.put(audio)
    d.audio_queue.put(None)
    d.worker_loop()
    assert not audio.any()


def test_worker_survives_model_errors(make_dictation):
    class BrokenModel:
        def transcribe(self, audio, **kwargs):
            raise RuntimeError("boom")

    d = make_dictation(model=BrokenModel())
    audio = np.full(16_000, 0.5, dtype=np.float32)
    d.audio_queue.put(audio)
    d.audio_queue.put(None)
    d.worker_loop()  # must not raise
    assert not audio.any()
