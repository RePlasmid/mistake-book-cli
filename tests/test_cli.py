from datetime import datetime, timedelta, timezone
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
import unittest


ROOT = Path(__file__).resolve().parents[1]
COMPLEX_LOG = ROOT / "examples" / "complex.csv"
HEADER = "timestamp,student_id,question_id,result"


def row(timestamp, result="wrong", question="q1", student="s1"):
    return f"{timestamp},{student},{question},{result}"


class CliTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.log_file = Path(folder) / "answer log.csv"

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "mistake_book", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            check=False,
        )

    def query(self, path, *, day="2026-05-07", student="s1"):
        return self.cli(str(path), "-s", student, "-d", day)

    def assert_success(self, result, expected, stderr=""):
        stdout = "".join(f"{question}\n" for question in expected)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, stdout, stderr))

    def assert_questions(self, expected, *rows, **query):
        self.log_file.write_text("\n".join((HEADER, *rows)) + "\n", encoding="utf-8")
        self.assert_success(self.query(self.log_file, **query), expected)

    def assert_complex_example(self, expected, day, student="s1"):
        result = self.query(COMPLEX_LOG, day=day, student=student)
        self.assert_success(result, expected, "warning: line 14: expected four CSV fields\n")

    def assert_cli_error(self, *args):
        result = self.cli(*args)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("error:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def assert_bad_row(self, malformed):
        valid = row("2026-05-05T12:00:00Z", question="q-valid").encode()
        self.log_file.write_bytes(b"\n".join((HEADER.encode(), malformed, valid, b"")))
        result = self.query(self.log_file)
        self.assertEqual((result.returncode, result.stdout), (0, "q-valid\n"))
        self.assertEqual(len(result.stderr.splitlines()), 1)
        self.assertIn("warning: line 2:", result.stderr)

    # Four substitutes for the unavailable candidate examples.
    def test_example_first_cutoff(self):
        self.assert_complex_example(
            ["q-edge", "q-alpha", "q-beta", "q-cycle", "q-offset", "q-reset"],
            "2026-05-05",
        )

    def test_example_second_cutoff(self):
        self.assert_complex_example(
            ["q-next", "q-edge", "q-alpha", "q-beta", "q-cycle", "q-offset"],
            "2026-05-07",
        )

    def test_example_third_cutoff(self):
        self.assert_complex_example(
            ["q-next", "q-edge", "q-alpha", "q-beta"], "2026-05-09"
        )

    def test_example_other_student(self):
        self.assert_complex_example(["q-alone"], "2026-05-09", student="s10")

    # Twelve business-rule cases.
    def test_wrong_enters_book(self):
        self.assert_questions(["q1"], row("2026-05-04T12:00:00Z"))

    def test_correct_never_wrong_is_not_in_book(self):
        self.assert_questions([], row("2026-05-04T12:00:00Z", "correct"))

    def test_same_day_correct_does_not_count(self):
        self.assert_questions(
            ["q1"],
            row("2026-05-04T12:00:00Z"),
            row("2026-05-04T13:00:00Z", "correct"),
            row("2026-05-05T12:00:00Z", "correct"),
        )

    def test_one_count_per_day(self):
        self.assert_questions(
            ["q1"],
            row("2026-05-04T12:00:00Z"),
            row("2026-05-05T12:00:00Z", "correct"),
            row("2026-05-05T13:00:00Z", "correct"),
        )

    def test_graduates_after_two_days(self):
        self.assert_questions(
            [],
            row("2026-05-04T12:00:00Z"),
            row("2026-05-05T12:00:00Z", "correct"),
            row("2026-05-06T12:00:00Z", "correct"),
        )

    def test_nonconsecutive_days_count_in_unsorted_log(self):
        self.assert_questions(
            [],
            row("2026-05-07T12:00:00Z", "correct"),
            row("2026-05-02T12:00:00Z"),
            row("2026-05-04T12:00:00Z", "correct"),
        )

    def test_wrong_resets_progress(self):
        self.assert_questions(
            ["q1"],
            row("2026-05-02T12:00:00Z"),
            row("2026-05-03T12:00:00Z", "correct"),
            row("2026-05-04T12:00:00Z"),
            row("2026-05-05T12:00:00Z", "correct"),
        )

    def test_graduated_question_comes_back_on_wrong(self):
        self.assert_questions(
            ["q1"],
            row("2026-05-02T12:00:00Z"),
            row("2026-05-03T12:00:00Z", "correct"),
            row("2026-05-04T12:00:00Z", "correct"),
            row("2026-05-05T12:00:00Z"),
        )

    def test_later_records_do_not_change_as_of_result(self):
        self.assert_questions(
            ["q1"],
            row("2026-05-06T12:00:00Z", "correct"),
            row("2026-05-04T12:00:00Z"),
            row("2026-05-05T12:00:00Z", "correct"),
            row("2026-05-06T12:00:00Z", question="q-future"),
            day="2026-05-05",
        )

    def test_date_before_any_record_is_empty(self):
        self.assert_questions([], row("2026-05-05T00:00:00Z"), day="2026-05-04")

    def test_other_students_are_isolated_for_the_same_question(self):
        self.assert_questions(
            ["q1"],
            row("2026-05-02T12:00:00Z"),
            row("2026-05-03T12:00:00Z", "correct", student="s2"),
            row("2026-05-04T12:00:00Z", "correct", student="s2"),
        )

    def test_student_id_matches_exactly(self):
        self.assert_questions(
            ["q1"],
            row("2026-05-02T12:00:00Z"),
            row("2026-05-03T12:00:00Z", question="q-prefix", student="s10"),
        )

    # Five timezone and boundary cases.
    def test_day_boundaries_are_inclusive(self):
        self.assert_questions(
            ["q-last", "q-second", "q-start"],
            row("2026-05-05T00:00:00Z", question="q-start"),
            row("2026-05-05T23:59:59Z", question="q-second"),
            row("2026-05-05T23:59:59.999999Z", question="q-last"),
            row("2026-05-06T00:00:00Z", question="q-next"),
            day="2026-05-05",
        )

    def test_positive_offset_can_be_previous_utc_day(self):
        self.assert_questions(
            ["q1"],
            row("2026-05-06T00:30:00+08:00"),
            day="2026-05-05",
        )

    def test_negative_offset_can_be_next_utc_day(self):
        self.assert_questions(
            [], row("2026-05-05T16:00:00-08:00"), day="2026-05-05"
        )

    def test_distinct_utc_days_count_even_with_same_local_date(self):
        self.assert_questions(
            [],
            row("2026-05-03T12:00:00Z"),
            row("2026-05-05T00:30:00+08:00", "correct"),
            row("2026-05-05T09:30:00+08:00", "correct"),
        )

    def test_same_utc_day_counts_once_even_with_different_local_dates(self):
        self.assert_questions(
            ["q1"],
            row("2026-05-04T12:00:00Z"),
            row("2026-05-05T10:00:00Z", "correct"),
            row("2026-05-06T00:30:00+08:00", "correct"),
        )

    # Two ordering cases.
    def test_most_recent_wrong_first_not_most_recent_answer(self):
        self.assert_questions(
            ["q-new", "q-old"],
            row("2026-05-06T09:00:00Z", question="q-new"),
            row("2026-05-02T09:00:00Z", question="q-new"),
            row("2026-05-05T12:00:00Z", question="q-old"),
            row("2026-05-07T12:00:00Z", "correct", question="q-old"),
        )

    def test_tie_broken_by_question_id(self):
        self.assert_questions(
            ["q-a", "q-b"],
            row("2026-05-05T12:00:00Z", question="q-b"),
            row("2026-05-05T20:00:00+08:00", question="q-a"),
        )

    # Three normal input cases and five malformed-row categories.
    def test_crlf_with_bom_and_valid_record(self):
        self.log_file.write_bytes(
            b"\xef\xbb\xbf" + HEADER.encode() + b"\r\n2026-05-05T12:00:00Z,s1,q1,wrong\r\n"
        )
        self.assert_success(self.query(self.log_file), ["q1"])

    def test_header_only_is_empty(self):
        self.assert_questions([])

    def test_blank_lines_are_ignored(self):
        self.assert_questions(["q1"], "", "  ", row("2026-05-05T12:00:00Z"), "")

    def test_malformed_csv_field_count(self):
        self.assert_bad_row(b"too,few,fields")

    def test_malformed_timestamp_and_timestamp_without_zone(self):
        for timestamp in ("not-a-time", "2026-05-05T12:00:00"):
            with self.subTest(timestamp=timestamp):
                self.assert_bad_row(row(timestamp).encode())

    def test_malformed_result(self):
        self.assert_bad_row(row("2026-05-05T12:00:00Z", "maybe").encode())

    def test_malformed_empty_identifier(self):
        for malformed in (
            row("2026-05-05T12:00:00Z", student=""),
            row("2026-05-05T12:00:00Z", question=""),
        ):
            with self.subTest(malformed=malformed):
                self.assert_bad_row(malformed.encode())

    def test_malformed_quoting_or_encoding(self):
        for malformed in (b'2026-05-05T12:00:00Z,s1,"q1,wrong', b"\xff"):
            with self.subTest(malformed=malformed):
                self.assert_bad_row(malformed)

    # Five argument error categories, a missing file, and no traceback.
    def test_missing_log_argument(self):
        self.assert_cli_error("-s", "s1", "-d", "2026-05-05")

    def test_missing_or_blank_student_argument(self):
        self.assert_cli_error(str(COMPLEX_LOG), "-d", "2026-05-05")
        self.assert_cli_error(str(COMPLEX_LOG), "-s", " ", "-d", "2026-05-05")

    def test_missing_date_argument(self):
        self.assert_cli_error(str(COMPLEX_LOG), "-s", "s1")

    def test_invalid_date_argument(self):
        for day in ("2026-02-30", "20260505"):
            with self.subTest(day=day):
                self.assert_cli_error(str(COMPLEX_LOG), "-s", "s1", "-d", day)

    def test_unknown_argument(self):
        self.assert_cli_error(str(COMPLEX_LOG), "-s", "s1", "-d", "2026-05-05", "--unknown")

    def test_missing_file(self):
        self.assert_cli_error(str(self.log_file), "-s", "s1", "-d", "2026-05-05")

    def test_error_has_no_traceback(self):
        # A directory used as the input file produces an OS error.
        self.assert_cli_error(str(self.log_file.parent), "-s", "s1", "-d", "2026-05-05")

    # The 39th case uses deterministic, unsorted input and checks the full output.
    def test_large_log(self):
        row_count = 500_000
        question_count = 10_000
        start = datetime(2026, 5, 1, tzinfo=timezone.utc)
        with self.log_file.open("w", encoding="utf-8", newline="") as log:
            log.write(HEADER + "\n")
            for index in range(row_count):
                # 7919 is coprime to 500000, so every second appears exactly once.
                seconds = (index * 7919) % row_count
                timestamp = (start + timedelta(seconds=seconds)).isoformat()
                question = f"q{seconds % question_count:05d}"
                log.write(row(timestamp, question=question) + "\n")
        expected = [f"q{question:05d}" for question in reversed(range(question_count))]
        before = perf_counter()
        self.assert_success(self.query(self.log_file), expected)
        self.assertLess(perf_counter() - before, 30)
