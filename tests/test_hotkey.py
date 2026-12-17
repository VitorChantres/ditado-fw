import pytest

from ditado.hotkey import Hotkey


@pytest.mark.parametrize(
    ("spec", "vk", "modifiers", "label"),
    [
        ("ctrl+alt+space", 0x20, ["ctrl", "alt"], "Ctrl+Alt+Space"),
        ("Ctrl + Alt + Space", 0x20, ["ctrl", "alt"], "Ctrl+Alt+Space"),
        ("ctrl+shift+d", 0x44, ["ctrl", "shift"], "Ctrl+Shift+D"),
        ("f8", 0x77, [], "F8"),
        ("ctrl_r", 0xA3, [], "Ctrl_r"),
    ],
)
def test_parses_valid_hotkeys(spec, vk, modifiers, label):
    hotkey = Hotkey(spec)
    assert hotkey.vk == vk
    assert hotkey.modifiers == modifiers
    assert hotkey.label == label


@pytest.mark.parametrize("spec", ["", "+", "hyper+space", "ctrl+nosuchkey"])
def test_rejects_invalid_hotkeys(spec):
    with pytest.raises(ValueError):
        Hotkey(spec)


def test_modifier_used_alone_is_flagged():
    assert Hotkey("ctrl_r").trigger_is_modifier
    assert not Hotkey("ctrl+alt+space").trigger_is_modifier


def test_modifiers_held_checks_every_modifier(keys):
    hotkey = Hotkey("ctrl+alt+space")
    keys.down = {0x11}
    assert not hotkey.modifiers_held(keys)
    keys.down = {0x11, 0x12}
    assert hotkey.modifiers_held(keys)


def test_altgr_counts_as_alt():
    # On AltGr layouts (e.g. Brazilian ABNT2) Windows reports AltGr as Ctrl + Alt.
    assert Hotkey("ctrl+alt+space").is_required_modifier("alt_gr")
