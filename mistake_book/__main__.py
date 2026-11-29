"""Command-line entry point for querying a mistake book."""

import argparse
from datetime import date
from pathlib import Path
import sys

from .log import read_answers
from .rules import remaining_questions


def parse_day(value: str) -> date:
    try:
        day = date.fromisoformat(value)
        if day.isoformat() == value:
            return day
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected a valid date in YYYY-MM-DD format")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Query a student's mistake book.")
    parser.add_argument("log", type=Path, help="answer log in UTF-8 CSV format")
    parser.add_argument("-s", "--student", required=True, help="exact student ID")
    parser.add_argument("-d", "--date", required=True, type=parse_day, help="UTC date")
    args = parser.parse_args(argv)
    if not args.student.strip():
        parser.error("student ID must be nonempty")

    try:
        with args.log.open("rb") as source:
            questions = remaining_questions(
                read_answers(source, sys.stderr), args.student, args.date
            )
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    for question_id in questions:
        print(question_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
