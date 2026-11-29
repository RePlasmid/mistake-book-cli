"""Update one question's mistake state from an answer event."""

from dataclasses import dataclass
from datetime import date, datetime

from .model import Answer


DEFAULT_REQUIRED_DAYS = 2


@dataclass(slots=True)
class MistakeProgress:
    last_wrong_at: datetime
    last_wrong_day: date
    _correct_days: set[date] | None = None

    @property
    def correct_day_count(self) -> int:
        return len(self._correct_days) if self._correct_days is not None else 0


def advance_mistake(
    current: MistakeProgress | None, answer: Answer, day: date, required_days: int
) -> MistakeProgress | None:
    """Update the query-owned state, or return None if the question is out of the book."""
    if not answer.correct:
        return MistakeProgress(answer.timestamp, day)
    if current is None or day <= current.last_wrong_day:
        return current

    if current._correct_days is None:
        current._correct_days = {day}
    else:
        current._correct_days.add(day)
    if current.correct_day_count >= required_days:
        return None
    return current
