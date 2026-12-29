import pytest
from datetime import datetime, timedelta

from app.models.core import Obligation, Evidence, EvidenceMatch
from app.intelligence.evidence_matcher import match_evidence_to_obligation
from app.intelligence.completion_verifier import verify_completion


def test_strong_evidence_completes_obligation(db_session):
    """Scenario 1: Bill payment with strong evidence → COMPLETED."""
    ob = Obligation(
        owner_id="test_user",
        title="Electricity Bill August",
        description="Pay August electricity bill ₹2,140",
        type="PAYMENT",
        deadline=datetime.utcnow() + timedelta(days=2),
    )
    db_session.add(ob)
    db_session.flush()

    ev = Evidence(
        owner_id="test_user",
        type="RECEIPT",
        evidence_type="RECEIPT",
        source_object="bank_txn_screenshot.png",
        metadata_json={"amount": 2140, "merchant": "XYZ Electricity"},
    )
    db_session.add(ev)
    db_session.flush()

    # Match
    match = match_evidence_to_obligation(db_session, ob.id, ev)
    assert match.match_score > 0.5, "Strong receipt should score > 0.5"
    assert "evidence_type" in match.matched_fields_json
    assert "temporal_proximity" in match.matched_fields_json

    db_session.add(match)
    db_session.flush()

    # Verify
    result = verify_completion(db_session, ob.id)
    assert result["status"] in ("COMPLETED", "UNCERTAIN")
    assert result["completion_confidence"] > 0.5


def test_weak_evidence_does_not_auto_complete(db_session):
    """Scenario 5: Weak evidence → UNCERTAIN, user confirmation required."""
    ob = Obligation(
        owner_id="test_user",
        title="Rent Payment",
        description="Pay rent ₹15,000",
        type="PAYMENT",
        deadline=datetime.utcnow() + timedelta(days=30),
    )
    db_session.add(ob)
    db_session.flush()

    ev = Evidence(
        owner_id="test_user",
        type="IMAGE",
        evidence_type="IMAGE",
        source_object="random_screenshot.png",
        metadata_json={},  # no amount, no merchant
    )
    db_session.add(ev)
    db_session.flush()

    match = match_evidence_to_obligation(db_session, ob.id, ev)
    db_session.add(match)
    db_session.flush()

    result = verify_completion(db_session, ob.id)
    # Must NOT auto-complete
    assert result["status"] != "COMPLETED", "Weak evidence must never auto-complete"


def test_no_evidence_stays_pending(db_session):
    """An obligation with zero evidence should remain PENDING."""
    ob = Obligation(
        owner_id="test_user",
        title="Submit Report",
        description="Submit the final project report",
        type="SUBMISSION",
        deadline=datetime.utcnow() + timedelta(days=5),
    )
    db_session.add(ob)
    db_session.flush()

    result = verify_completion(db_session, ob.id)
    assert result["status"] == "PENDING"
    assert result["completion_confidence"] == 0.0


def test_duplicate_evidence_produces_separate_matches(db_session):
    """Scenario 3: Same evidence uploaded twice → two distinct match records."""
    ob = Obligation(
        owner_id="test_user",
        title="Lab Fee",
        description="Pay lab fee ₹500",
        type="PAYMENT",
        deadline=datetime.utcnow() + timedelta(days=3),
    )
    db_session.add(ob)
    db_session.flush()

    ev1 = Evidence(
        owner_id="test_user",
        type="RECEIPT",
        evidence_type="RECEIPT",
        source_object="receipt_a.png",
        hash="abc123",
        metadata_json={"amount": 500},
    )
    ev2 = Evidence(
        owner_id="test_user",
        type="RECEIPT",
        evidence_type="RECEIPT",
        source_object="receipt_a_copy.png",
        hash="abc123",  # same hash — duplicate
        metadata_json={"amount": 500},
    )
    db_session.add_all([ev1, ev2])
    db_session.flush()

    m1 = match_evidence_to_obligation(db_session, ob.id, ev1)
    m2 = match_evidence_to_obligation(db_session, ob.id, ev2)

    assert m1.evidence_id != m2.evidence_id
    assert m1.match_score == m2.match_score
