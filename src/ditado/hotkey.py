"""Hotkey parsing and Windows key state."""

from __future__ import annotations

import ctypes
from collections.abc import Callable

from pynput import keyboard

_user32 = ctypes.windll.user32

KeyState = Callable[[int], bool]

# modifier -> (pynput key names, Windows virtual-key codes)
MODIFIERS: dict[str, tuple[frozenset[str], tuple[int, ...]]] = {
    "ctrl": (frozenset({"ctrl", "ctrl_l", "ctrl_r"}), (0x11,)),
    "alt": (frozenset({"alt", "alt_l", "alt_r", "alt_gr"}), (0x12,)),
    "shift": (frozenset({"shift", "shift_l", "shift_r"}), (0x10,)),
    "win": (frozenset({"cmd", "cmd_l", "cmd_r"}), (0x5B, 0x5C)),
}
ALL_MODIFIER_VKS: tuple[int, ...] = tuple(vk for _, vks in MODIFIERS.values() for vk in vks)


def is_pressed(vk: int) -> bool:
    """Physical key state as Windows sees it, so a missed event can never leave a key 'stuck'."""
    return bool(_user32.GetAsyncKeyState(vk) & 0x8000)


def key_name(key: keyboard.Key | keyboard.KeyCode | None) -> str:
    """Stable name for a pynput key: 'ctrl_l', 'space', 'a', or 'vk<code>'."""
    if isinstance(key, keyboard.Key):
        return key.name
    char = getattr(key, "char", None)
    if char:
        return char.lower()
    return f"vk{getattr(key, 'vk', None)}"


class Hotkey:
    """A hotkey such as ``ctrl+alt+space``: zero or more modifiers plus one trigger key."""

    def __init__(self, spec: str) -> None:
        parts = [p.strip().lower() for p in spec.split("+") if p.strip()]
        if not parts:
            raise ValueError("empty hotkey")
        *self.modifiers, self.trigger = parts
        for mod in self.modifiers:
            if mod not in MODIFIERS:
                raise ValueError(f"unknown modifier: {mod} (use {', '.join(MODIFIERS)})")
        if self.trigger in keyboard.Key.__members__:
            self.vk: int = keyboard.Key[self.trigger].value.vk
        elif len(self.trigger) == 1:
            self.vk = _user32.VkKeyScanW(self.trigger) & 0xFF
        else:
            raise ValueError(f"unknown key: {self.trigger}")
        # A modifier used alone as trigger (e.g. ctrl_r) is never hidden from other apps.
        self.trigger_is_modifier = any(self.trigger in names for names, _ in MODIFIERS.values())
        self.label = "+".join(p.capitalize() for p in parts)

    def modifiers_held(self, key_state: KeyState = is_pressed) -> bool:
        return all(any(key_state(vk) for vk in MODIFIERS[m][1]) for m in self.modifiers)

    def is_required_modifier(self, name: str) -> bool:
        return any(name in MODIFIERS[m][0] for m in self.modifiers)
