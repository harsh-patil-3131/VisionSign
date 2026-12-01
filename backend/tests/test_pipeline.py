"""Smoothing (N=5, k=3, tau=0.60) and no-repetition (3 s cooldown) - report §5.3, §5.4, §6.1."""
import pytest

from app.pipeline.sequence import SequenceBuilder
from app.pipeline.smoother import MajorityVoteSmoother


def feed(sm, items):
    res = None
    for label, conf in items:
        res = sm.update(label, conf)
    return res


def test_smoother_accepts_three_votes_above_threshold():
    sm = MajorityVoteSmoother()
    res = feed(sm, [("HELLO", 0.7), ("HELLO", 0.8), ("HELLO", 0.9)])
    assert res.accepted and res.label == "HELLO" and res.votes == 3
    assert res.confidence == pytest.approx(0.8)


def test_smoother_rejects_two_votes():
    sm = MajorityVoteSmoother()
    res = feed(sm, [("HELLO", 0.9), ("YES", 0.9), ("HELLO", 0.9), ("NO", 0.9)])
    assert not res.accepted and res.leader == "HELLO" and res.votes == 2


def test_smoother_rejects_low_mean_confidence():
    sm = MajorityVoteSmoother()
    res = feed(sm, [("HELLO", 0.5), ("HELLO", 0.55), ("HELLO", 0.6)])
    assert res.votes == 3 and not res.accepted


def test_smoother_tolerates_one_wrong_frame():
    sm = MajorityVoteSmoother()
    res = feed(sm, [("HELLO", 0.8), ("NO", 0.9), ("HELLO", 0.8), ("HELLO", 0.7)])
    assert res.label == "HELLO"


def test_smoother_window_slides_out_old_votes():
    sm = MajorityVoteSmoother()
    feed(sm, [("HELLO", 0.8)] * 3)
    res = feed(sm, [("YES", 0.8)] * 3)  # window now: HELLO, HELLO, YES, YES, YES
    assert res.label == "YES"


def test_smoother_none_predictions_take_window_slots():
    sm = MajorityVoteSmoother()
    res = feed(sm, [("HELLO", 0.9), (None, 0.0), (None, 0.0), ("HELLO", 0.9), (None, 0.0)])
    assert not res.accepted and res.votes == 2


def test_smoother_only_one_winner_possible():
    sm = MajorityVoteSmoother(window=5, min_votes=3)
    assert 2 * sm.min_votes > sm.window


def test_smoother_reset_and_invalid_config():
    sm = MajorityVoteSmoother()
    feed(sm, [("HELLO", 0.9)] * 3)
    sm.reset()
    assert sm.current().label is None and sm.current().window == 0
    with pytest.raises(ValueError):
        MajorityVoteSmoother(window=2, min_votes=3)


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_sequence_suppresses_duplicate_within_cooldown():
    clock = FakeClock()
    seq = SequenceBuilder(cooldown=3.0, clock=clock)
    assert seq.add("HELLO")
    clock.t = 1.0
    assert not seq.add("HELLO")
    assert seq.signs == ["HELLO"]


def test_sequence_holding_a_sign_keeps_suppressing():
    clock = FakeClock()
    seq = SequenceBuilder(cooldown=3.0, clock=clock)
    seq.add("HELLO")
    for t in (1, 2, 3, 4, 5, 6):  # seen continuously every second
        clock.t = float(t)
        assert not seq.add("HELLO")
    assert len(seq) == 1


def test_sequence_allows_repeat_after_pause():
    clock = FakeClock()
    seq = SequenceBuilder(cooldown=3.0, clock=clock)
    seq.add("HELLO")
    clock.t = 3.5
    assert seq.add("HELLO")
    assert seq.signs == ["HELLO", "HELLO"]


def test_sequence_different_sign_added_immediately_and_reset():
    clock = FakeClock()
    seq = SequenceBuilder(cooldown=3.0, clock=clock)
    seq.add("HELLO")
    assert seq.add("FRIEND")
    assert seq.add("HELLO")
    seq.reset()
    assert seq.signs == []


def test_sequence_max_length():
    clock = FakeClock()
    seq = SequenceBuilder(cooldown=0.0, max_length=3, clock=clock)
    for s in ["A", "B", "C", "D"]:
        seq.add(s)
    assert seq.signs == ["B", "C", "D"]
