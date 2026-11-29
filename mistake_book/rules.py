"""Filter, replay, and rank the answers for one student's query."""

from datetime import date, datetime, timezone
from typing import Callable, Iterable

from .model import Answer
from .progress import DEFAULT_REQUIRED_DAYS, MistakeProgress, advance_mistake


def utc_day(timestamp: datetime) -> date:
    return timestamp.astimezone(timezone.utc).date()


def query_mistakes(
    answers: Iterable[Answer],
    student_id: str,
    through_day: date,
    *,
    required_days: int = DEFAULT_REQUIRED_DAYS,
    day_of: Callable[[datetime], date] = utc_day,
) -> list[tuple[str, MistakeProgress]]:
    """Return ranked question IDs and their state at the inclusive cutoff day."""
    if required_days < 1:
        raise ValueError("required_days must be positive")

    history: list[tuple[Answer, date]] = []
    for answer in answers:
        if answer.student_id != student_id:
            continue
        day = day_of(answer.timestamp)
        if day <= through_day:
            history.append((answer, day))
    history.sort(key=lambda event: event[0].timestamp)

    open_mistakes: dict[str, MistakeProgress] = {}
    for answer, day in history:
        question_id = answer.question_id
        progress = advance_mistake(
            open_mistakes.get(question_id), answer, day, required_days
        )
        if progress is None:
            open_mistakes.pop(question_id, None)
        else:
            open_mistakes[question_id] = progress

    # Sort the tie-break key first. The second sort keeps that order for ties.
    ranked = sorted(open_mistakes.items(), key=lambda item: item[0])
    ranked.sort(key=lambda item: item[1].last_wrong_at, reverse=True)
    return ranked


def remaining_questions(
    answers: Iterable[Answer],
    student_id: str,
    through_day: date,
    *,
    required_days: int = DEFAULT_REQUIRED_DAYS,
    day_of: Callable[[datetime], date] = utc_day,
) -> list[str]:
    mistakes = query_mistakes(
        answers, student_id, through_day, required_days=required_days, day_of=day_of
    )
    return [question_id for question_id, _ in mistakes]
