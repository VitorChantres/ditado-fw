"""Measure transcription latency on this machine and print a Markdown table.

    python scripts/benchmark.py --synthetic              # Windows' Portuguese TTS voice
    python scripts/benchmark.py my_sample.wav ...         # your own 16 kHz mono WAV files

--synthetic writes short TTS clips to a temporary folder that is deleted at the end.
"""

from __future__ import annotations

import argparse
import os
import platform
import subprocess
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

from ditado.model import load_model
from ditado.recorder import SAMPLE_RATE

SENTENCE = (
    "Bom dia, pessoal. Estou enviando o orçamento revisado do projeto, com o cronograma "
    "dividido em três fases. A primeira fase cobre o levantamento de requisitos e a "
    "prototipação das telas principais. "
)

TTS_SCRIPT = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() |
    Where-Object { $_.VoiceInfo.Culture.Name -eq 'pt-BR' } |
    Select-Object -First 1
if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000,
    [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,
    [System.Speech.AudioFormat.AudioChannel]::Mono)
$s.SetOutputToWaveFile($env:DITADO_OUT, $fmt)
$s.Speak($env:DITADO_TEXT)
$s.Dispose()
"""


def synthesize(path: Path, text: str) -> None:
    env = {**os.environ, "DITADO_OUT": str(path), "DITADO_TEXT": text}
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", TTS_SCRIPT],
        env=env,
        check=True,
        capture_output=True,
    )


def load_wav(path: Path) -> np.ndarray:
    with wave.open(str(path)) as w:
        if w.getframerate() != SAMPLE_RATE or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise SystemExit(f"{path}: expected 16 kHz, mono, 16-bit PCM")
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def run(samples: list[np.ndarray], models: list[str], beams: list[int]) -> None:
    print(f"CPU: {platform.processor()} ({os.cpu_count()} threads), int8\n")
    print("| model | beam | audio (s) | latency (s) | real-time factor |")
    print("|---|---|---|---|---|")
    for name in models:
        model = load_model(name)
        model.transcribe(samples[0][:SAMPLE_RATE], language="pt")  # warm-up
        for beam in beams:
            for audio in samples:
                started = time.monotonic()
                segments, _ = model.transcribe(
                    audio,
                    language="pt",
                    beam_size=beam,
                    vad_filter=True,
                    condition_on_previous_text=False,
                )
                list(segments)  # transcription is lazy: consume it
                elapsed = time.monotonic() - started
                seconds = len(audio) / SAMPLE_RATE
                print(
                    f"| {name} | {beam} | {seconds:.1f} | {elapsed:.1f} | {elapsed / seconds:.2f} |"
                )


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("wavs", nargs="*", type=Path)
    p.add_argument("--synthetic", action="store_true", help="generate ~18/38/74 s TTS samples")
    p.add_argument("--models", default="base,small")
    p.add_argument("--beams", default="1,5")
    args = p.parse_args()
    models = args.models.split(",")
    beams = [int(b) for b in args.beams.split(",")]

    if args.synthetic:
        with tempfile.TemporaryDirectory() as tmp:
            samples = []
            for repeat in (1, 2, 4):
                path = Path(tmp) / f"sample{repeat}.wav"
                synthesize(path, SENTENCE * repeat)
                samples.append(load_wav(path))
        run(samples, models, beams)
    elif args.wavs:
        run([load_wav(path) for path in args.wavs], models, beams)
    else:
        p.error("pass WAV files or --synthetic")


if __name__ == "__main__":
    main()
