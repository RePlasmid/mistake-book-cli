"""Parse one answer event per CSV line and report malformed records."""

import csv
from datetime import datetime, timezone
from typing import BinaryIO, Iterator, TextIO

from .model import Answer


HEADER = ("timestamp", "student_id", "question_id", "result")


def parse_answer(fields: list[str]) -> Answer:
    if len(fields) != len(HEADER):
        raise ValueError("expected four CSV fields")
    timestamp, student_id, question_id, result = fields
    if not student_id or not question_id:
        raise ValueError("student_id and question_id must be nonempty")
    if result not in ("correct", "wrong"):
        raise ValueError("expected result to be correct or wrong")
    instant = datetime.fromisoformat(timestamp)
    if instant.utcoffset() is None:
        raise ValueError("timestamp must include a UTC offset")
    return Answer(
        instant.astimezone(timezone.utc), student_id, question_id, result == "correct"
    )


def read_answers(source: BinaryIO, warnings: TextIO) -> Iterator[Answer]:
    first_record = True
    for line_number, raw_line in enumerate(source, start=1):
        try:
            encoding = "utf-8-sig" if line_number == 1 else "utf-8"
            line = raw_line.decode(encoding)
            if not line.strip():
                continue
            fields = next(csv.reader([line], strict=True))
            is_header = first_record and tuple(fields) == HEADER
            first_record = False
            if not is_header:
                yield parse_answer(fields)
        except (ValueError, OverflowError, csv.Error) as error:
            first_record = False
            print(f"warning: line {line_number}: {error}", file=warnings)
