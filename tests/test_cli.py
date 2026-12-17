import pytest

import ditado.model
from ditado import __version__
from ditado.cli import main


def test_invalid_hotkey_fails_before_loading_the_model(monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise AssertionError("model must not be loaded")

    monkeypatch.setattr(ditado.model, "load_model", fail)
    assert main(["--hotkey", "hyper+space"]) == 2
    assert "Invalid hotkey" in capsys.readouterr().err


def test_offline_without_cached_model_exits_cleanly(monkeypatch, capsys):
    def not_cached(*args, **kwargs):
        raise ditado.model.ModelNotCachedError("not cached")

    monkeypatch.setattr(ditado.model, "load_model", not_cached)
    assert main(["--offline"]) == 1
    assert "not cached" in capsys.readouterr().err


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert __version__ in capsys.readouterr().out
