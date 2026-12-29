from datetime import datetime

from app.temporal.service import extract_due_at


def test_extract_friday_at_5_from_date_context():
    due_at, warnings = extract_due_at("Submit the report Friday at 5 pm", datetime(2026, 8, 17, 10, 0))

    assert due_at == datetime(2026, 8, 21, 17, 0)
    assert warnings == []


def test_extract_weekday_without_time_warns():
    due_at, warnings = extract_due_at("Remind me Friday", datetime(2026, 8, 17, 10, 0))

    assert due_at == datetime(2026, 8, 21, 0, 0)
    assert warnings
