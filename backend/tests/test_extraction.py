from datetime import datetime

from app.extraction.service import classify_text


def test_classifies_deadline_message_as_task():
    result = classify_text("Project report must be submitted Friday at 5 pm", datetime(2026, 8, 17, 10, 0))

    assert result.intent == "TASK"
    assert result.due_at == datetime(2026, 8, 21, 17, 0)
    assert result.confidence > 0.7


def test_classifies_purchase_with_amount():
    result = classify_text("Laptop invoice paid INR 82000")

    assert result.intent == "PURCHASE"
    assert result.fields["amount"] == 82000

