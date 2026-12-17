"""Microphone capture straight into RAM. No file is ever written."""

from __future__ import annotations

import threading

import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16_000  # Hz, what Whisper expects


class Recorder:
    """Collects microphone blocks in memory, up to ``max_seconds`` per utterance."""

    def __init__(self, max_seconds: float) -> None:
        self.max_seconds = max_seconds
        self._max_samples = int(max_seconds * SAMPLE_RATE)
        self._blocks: list[np.ndarray] = []
        self._samples = 0
        self._lock = threading.Lock()
        self._stream: sd.InputStream | None = None
        self.truncated = False

    def _callback(self, data: np.ndarray, _frames: int, _time: object, _status: object) -> None:
        with self._lock:
            if self._samples >= self._max_samples:
                self.truncated = True
                return
            self._blocks.append(data[:, 0].copy())
            self._samples += len(data)

    def start(self) -> None:
        with self._lock:
            self._blocks, self._samples, self.truncated = [], 0, False
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="float32", callback=self._callback
        )
        self._stream.start()

    def stop(self) -> np.ndarray:
        """Stop capturing and return the utterance; the intermediate blocks are zeroed."""
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        with self._lock:
            blocks, self._blocks, self._samples = self._blocks, [], 0
        audio = np.concatenate(blocks) if blocks else np.zeros(0, dtype=np.float32)
        for block in blocks:
            block.fill(0)
        return audio
