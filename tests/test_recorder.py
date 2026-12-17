import numpy as np

from ditado.recorder import SAMPLE_RATE, Recorder


def block(value: float, samples: int = 1_600) -> np.ndarray:
    return np.full((samples, 1), value, dtype=np.float32)


def test_stop_returns_the_whole_utterance_in_order():
    rec = Recorder(max_seconds=10)
    rec._callback(block(0.1), 0, None, None)
    rec._callback(block(0.2), 0, None, None)
    audio = rec.stop()
    assert audio.shape == (3_200,)
    assert audio[0] == np.float32(0.1)
    assert audio[-1] == np.float32(0.2)


def test_stops_collecting_after_max_seconds():
    rec = Recorder(max_seconds=1)
    rec._callback(block(0.1, SAMPLE_RATE), 0, None, None)
    rec._callback(block(0.1), 0, None, None)
    assert rec.truncated
    assert rec.stop().shape == (SAMPLE_RATE,)


def test_intermediate_blocks_are_zeroed():
    rec = Recorder(max_seconds=10)
    rec._callback(block(0.3), 0, None, None)
    kept = rec._blocks[0]
    rec.stop()
    assert not kept.any()


def test_empty_recording_returns_empty_array():
    assert Recorder(max_seconds=10).stop().size == 0
