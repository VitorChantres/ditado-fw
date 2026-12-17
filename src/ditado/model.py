"""Whisper model loading. The network is touched only to download a missing model."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

# Must be set before huggingface_hub is imported (faster-whisper imports it lazily below).
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

if TYPE_CHECKING:
    from faster_whisper import WhisperModel


class ModelNotCachedError(RuntimeError):
    pass


def load_model(name: str, threads: int = 0, offline: bool = False) -> WhisperModel:
    """Load ``name`` from the local cache; download it only if missing and not ``offline``."""
    if offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
    from faster_whisper import WhisperModel

    options = {"device": "cpu", "compute_type": "int8", "cpu_threads": threads}
    try:
        return WhisperModel(name, local_files_only=True, **options)
    except Exception as error:
        if offline:
            raise ModelNotCachedError(
                f"Model '{name}' is not cached and --offline is set. "
                "Run once without --offline to download it."
            ) from error
    print(f"Downloading model '{name}' (first run only)...")
    return WhisperModel(name, **options)
