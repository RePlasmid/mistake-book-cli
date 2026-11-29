from datetime import date, datetime, timedelta, timezone
import unittest

from mistake_book.model import Answer
from mistake_book.progress import advance_mistake
from mistake_book.rules import query_mistakes, remaining_questions


def answer(timestamp: str, *, correct: bool = False) -> Answer:
    return Answer(datetime.fromisoformat(timestamp), "s1", "q1", correct)


class ProgressTests(unittest.TestCase):
    def test_single_question_progress_counts_each_later_day_once(self):
        wrong = answer("2026-05-01T12:00:00Z")
        first_correct = answer("2026-05-02T12:00:00Z", correct=True)
        second_correct = answer("2026-05-04T12:00:00Z", correct=True)

        progress = advance_mistake(None, wrong, wrong.timestamp.date(), 2)
        self.assertEqual(progress.correct_day_count, 0)
        for event in (first_correct, first_correct):
            progress = advance_mistake(progress, event, event.timestamp.date(), 2)
            self.assertEqual(progress.correct_day_count, 1)
        self.assertIsNone(
            advance_mistake(progress, second_correct, second_correct.timestamp.date(), 2)
        )

    def test_wrong_starts_a_new_round_with_its_own_timestamp(self):
        wrong = answer("2026-05-01T12:00:00Z")
        correct = answer("2026-05-02T12:00:00Z", correct=True)
        later_wrong = answer("2026-05-03T12:00:00Z")

        progress = advance_mistake(None, wrong, wrong.timestamp.date(), 2)
        progress = advance_mistake(progress, correct, correct.timestamp.date(), 2)
        new_round = advance_mistake(progress, later_wrong, later_wrong.timestamp.date(), 2)

        self.assertEqual(new_round.last_wrong_at, later_wrong.timestamp)
        self.assertEqual(new_round.correct_day_count, 0)


class QueryTests(unittest.TestCase):
    def test_configurable_graduation_threshold(self):
        events = [
            answer("2026-05-01T12:00:00Z"),
            answer("2026-05-02T12:00:00Z", correct=True),
            answer("2026-05-04T12:00:00Z", correct=True),
            answer("2026-05-06T12:00:00Z", correct=True),
        ]
        for required_days, first_graduation_day in ((1, 2), (2, 4), (3, 6)):
            with self.subTest(required_days=required_days):
                before = date(2026, 5, first_graduation_day - 1)
                on = date(2026, 5, first_graduation_day)
                self.assertEqual(
                    remaining_questions(events, "s1", before, required_days=required_days),
                    ["q1"],
                )
                self.assertEqual(
                    remaining_questions(events, "s1", on, required_days=required_days), []
                )

    def test_nonpositive_threshold_is_rejected(self):
        for required_days in (0, -1):
            with self.subTest(required_days=required_days):
                with self.assertRaisesRegex(ValueError, "positive"):
                    query_mistakes([], "s1", date(2026, 5, 7), required_days=required_days)

    def test_custom_day_conversion_controls_progress(self):
        events = [
            answer("2026-05-04T23:30:00Z"),
            answer("2026-05-05T00:30:00Z", correct=True),
            answer("2026-05-06T00:30:00Z", correct=True),
        ]
        through = date(2026, 5, 6)
        east_eight = timezone(timedelta(hours=8))

        self.assertEqual(query_mistakes(events, "s1", through), [])
        [(question, progress)] = query_mistakes(
            events, "s1", through, day_of=lambda instant: instant.astimezone(east_eight).date()
        )
        self.assertEqual(question, "q1")
        self.assertEqual(progress.last_wrong_day, date(2026, 5, 5))
        self.assertEqual(progress.correct_day_count, 1)

    def test_custom_day_conversion_also_controls_cutoff(self):
        events = [answer("2026-05-05T23:30:00Z")]
        through = date(2026, 5, 5)
        east_eight = timezone(timedelta(hours=8))

        self.assertEqual(remaining_questions(events, "s1", through), ["q1"])
        self.assertEqual(
            remaining_questions(
                events, "s1", through,
                day_of=lambda instant: instant.astimezone(east_eight).date(),
            ),
            [],
        )

    def test_query_state_is_independent_and_available_for_output_extensions(self):
        events = [
            answer("2026-05-02T12:00:00Z", correct=True),
            answer("2026-05-01T12:00:00Z"),
        ]
        early = date(2026, 5, 1)
        later = date(2026, 5, 2)
        [(question, progress)] = query_mistakes(events, "s1", later)

        self.assertEqual(question, "q1")
        self.assertEqual(progress.correct_day_count, 1)
        self.assertEqual(dict(query_mistakes(events, "s1", early))["q1"].correct_day_count, 0)
        self.assertEqual(progress.correct_day_count, 1)
