import pytest
from datetime import datetime, timedelta

from app.models.core import Obligation, Requirement, ProactiveInsight
from app.intelligence.proactive_engine import generate_proactive_insights
from app.intelligence.readiness_engine import calculate_obligation_readiness


def test_upcoming_deadline_generates_high_severity_insight(db_session):
    """Obligation due tomorrow → HIGH severity insight created."""
    ob = Obligation(
        owner_id="test_user",
        title="Internship Application",
        description="Apply for summer internship",
        type="SUBMISSION",
        deadline=datetime.utcnow() + timedelta(days=1),
        status="PENDING",
    )
    db_session.add(ob)

    req = Requirement(
        owner_id="test_user",
        obligation_id=ob.id,
        title="Resume",
        text="Upload resume",
        status="MISSING",
    )
    db_session.add(req)
    db_session.commit()

    generate_proactive_insights(db_session, "test_user")

    insights = db_session.query(ProactiveInsight).filter(
        ProactiveInsight.owner_id == "test_user"
    ).all()

    assert len(insights) >= 1
    assert insights[0].type == "UPCOMING_DEADLINE"
    assert insights[0].severity == "HIGH"


def test_no_duplicate_insights_on_rerun(db_session):
    """Running the engine twice should not produce duplicates."""
    ob = Obligation(
        owner_id="test_user",
        title="Project Report",
        description="Submit project report",
        type="SUBMISSION",
        deadline=datetime.utcnow() + timedelta(days=2),
        status="PENDING",
    )
    db_session.add(ob)
    db_session.commit()

    generate_proactive_insights(db_session, "test_user")
    generate_proactive_insights(db_session, "test_user")

    insights = db_session.query(ProactiveInsight).filter(
        ProactiveInsight.related_object_id == ob.id,
        ProactiveInsight.type == "UPCOMING_DEADLINE",
    ).all()

    assert len(insights) == 1, "Duplicate insights must not be created"


def test_readiness_calculation_with_mixed_requirements(db_session):
    """Readiness engine: 2/3 required items completed → ~67%."""
    ob = Obligation(
        owner_id="test_user",
        title="Scholarship Application",
        description="Apply for scholarship",
        type="APPLICATION",
        status="PARTIAL",
    )
    db_session.add(ob)
    db_session.flush()

    reqs = [
        Requirement(owner_id="test_user", obligation_id=ob.id, title="Transcript",
                     text="Upload transcript", status="VERIFIED", weight=1.0),
        Requirement(owner_id="test_user", obligation_id=ob.id, title="Essay",
                     text="Write essay", status="VERIFIED", weight=1.0),
        Requirement(owner_id="test_user", obligation_id=ob.id, title="Recommendation Letter",
                     text="Get recommendation letter", status="MISSING", weight=1.0),
    ]
    db_session.add_all(reqs)
    db_session.commit()

    result = calculate_obligation_readiness(db_session, ob.id)

    assert 60 < result["readiness_score"] < 70
    assert "Recommendation Letter" in result["missing_requirements"]
    assert result["next_action"] == "Recommendation Letter"


def test_completed_obligation_has_no_missing(db_session):
    """All requirements verified → readiness 100%, no missing items."""
    ob = Obligation(
        owner_id="test_user",
        title="Passport Renewal",
        description="Renew passport",
        type="DOCUMENT",
        status="COMPLETED",
    )
    db_session.add(ob)
    db_session.flush()

    reqs = [
        Requirement(owner_id="test_user", obligation_id=ob.id, title="Photo",
                     text="Upload photo", status="VERIFIED", weight=1.0),
        Requirement(owner_id="test_user", obligation_id=ob.id, title="Old Passport",
                     text="Upload old passport", status="VERIFIED", weight=1.0),
    ]
    db_session.add_all(reqs)
    db_session.commit()

    result = calculate_obligation_readiness(db_session, ob.id)

    assert result["readiness_score"] == 100.0
    assert len(result["missing_requirements"]) == 0
