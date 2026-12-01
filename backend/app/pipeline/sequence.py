"""Sign sequence construction with duplicate suppression (report §5.4).

A sign that equals the last added sign is ignored while it keeps being seen within the cooldown
(delta = 3 s). Holding a sign therefore adds it once; the same sign can be added again after a pause
of at least delta seconds or after a different sign.
"""
import time
from collections.abc import Callable


class SequenceBuilder:
    def __init__(self, cooldown: float = 3.0, max_length: int = 30, clock: Callable[[], float] = time.monotonic):
        self.cooldown = cooldown
        self.max_length = max_length
        self.clock = clock
        self.signs: list[str] = []
        self._last_seen: float | None = None

    def add(self, label: str) -> bool:
        """Return True if the sign was appended."""
        now = self.clock()
        if self.signs and self.signs[-1] == label and self._last_seen is not None:
            if now - self._last_seen < self.cooldown:
                self._last_seen = now  # still holding the same sign: extend the cooldown
                return False
        self.signs.append(label)
        if len(self.signs) > self.max_length:
            self.signs = self.signs[-self.max_length :]
        self._last_seen = now
        return True

    def reset(self) -> None:
        self.signs.clear()
        self._last_seen = None

    def __len__(self) -> int:
        return len(self.signs)
