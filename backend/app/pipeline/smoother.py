"""Majority-vote temporal smoother (report §5.3, Eqs. 5.8-5.9).

Keep the last N per-frame predictions. Sign s is accepted when
    v(s) = |{j : y_j = s}| >= k   and   mean confidence of those votes >= tau.
With N=5 and k=3 at most one sign can win (2k > N).
"""
from collections import deque
from dataclasses import dataclass


@dataclass
class SmoothedResult:
    label: str | None  # accepted sign, or None
    votes: int  # votes for the leading sign
    confidence: float  # mean confidence of the leading sign's votes
    leader: str | None  # leading sign even if not (yet) accepted
    window: int  # number of predictions currently in the window

    @property
    def accepted(self) -> bool:
        return self.label is not None


class MajorityVoteSmoother:
    def __init__(self, window: int = 5, min_votes: int = 3, min_confidence: float = 0.60):
        if window < 1 or min_votes < 1 or min_votes > window:
            raise ValueError("Require 1 <= min_votes <= window")
        self.window = window
        self.min_votes = min_votes
        self.min_confidence = min_confidence
        self._history: deque[tuple[str | None, float]] = deque(maxlen=window)

    def update(self, label: str | None, confidence: float) -> SmoothedResult:
        self._history.append((label, float(confidence) if label is not None else 0.0))
        return self.current()

    def current(self) -> SmoothedResult:
        tally: dict[str, list[float]] = {}
        for label, conf in self._history:
            if label is not None:
                tally.setdefault(label, []).append(conf)
        if not tally:
            return SmoothedResult(None, 0, 0.0, None, len(self._history))
        # most votes first, then highest mean confidence (report §3.1)
        leader, confs = max(tally.items(), key=lambda kv: (len(kv[1]), sum(kv[1]) / len(kv[1])))
        votes, mean = len(confs), sum(confs) / len(confs)
        accepted = leader if votes >= self.min_votes and mean >= self.min_confidence else None
        return SmoothedResult(accepted, votes, round(mean, 4), leader, len(self._history))

    def reset(self) -> None:
        self._history.clear()
