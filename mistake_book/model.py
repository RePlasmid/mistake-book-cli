"""Data shared by log parsing and mistake book queries."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Answer:
    """An answer event with a timezone-aware UTC timestamp."""

    timestamp: datetime
    student_id: str
    question_id: str
    correct: bool
