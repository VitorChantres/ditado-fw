"""Command-line entry point: ``ditado`` or ``python -m ditado``."""

from __future__ import annotations

import argparse
import sys

from ditado import __version__
from ditado.hotkey import Hotkey


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ditado",
        description="Offline push-to-talk dictation: hold the hotkey, speak, release.",
    )
    p.add_argument(
        "--model",
        default="small",
        help="tiny, base, small, medium, large-v3-turbo (default: small)",
    )
    p.add_argument(
        "--hotkey",
        default="ctrl+alt+space",
        help="modifiers (ctrl, alt, shift, win) + one key, e.g. ctrl+alt+space, "
        "ctrl+shift+d, f8, ctrl_r (default: ctrl+alt+space)",
    )
    p.add_argument("--language", default="pt", help="spoken language code (default: pt)")
    p.add_argument(
        "--beam-size",
        type=int,
        default=1,
        help="1 is fastest (default); 5 is slightly more accurate on hard audio",
    )
    p.add_argument(
        "--max-seconds",
        type=float,
        default=120,
        help="longest utterance kept, in seconds (default: 120)",
    )
    p.add_argument("--threads", type=int, default=0, help="CPU threads, 0 = automatic")
    p.add_argument(
        "--offline",
        action="store_true",
        help="never touch the network; fail if the model is not cached yet",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        hotkey = Hotkey(args.hotkey)  # validate before the slow model load
    except ValueError as error:
        print(f"Invalid hotkey: {error}", file=sys.stderr)
        return 2

    from pynput import keyboard

    from ditado.app import Dictation
    from ditado.model import ModelNotCachedError, load_model
    from ditado.recorder import Recorder

    try:
        model = load_model(args.model, threads=args.threads, offline=args.offline)
        Dictation(
            hotkey,
            model,
            Recorder(args.max_seconds),
            keyboard.Controller(),
            language=args.language,
            beam_size=args.beam_size,
        ).run()
    except ModelNotCachedError as error:
        print(error, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0
