"""
The free walkthrough in ``demo/`` runs the whole loop, and stays out of the app.

``demo.walkthrough.run`` plays a parent, a kid and a provider through setup,
a change the rules allow, a change they do not, and the parent's one-tap
choice - every step through the real HTTP routes. If any step stops doing
what the walkthrough says, this fails, so the demo cannot quietly rot.
"""

from pathlib import Path

from app.database.models import ApprovalRequest, ApprovalStatus, ScheduledSession
from demo import walkthrough

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_the_whole_loop_runs_start_to_finish(client, db_session):
    lines = []
    result = walkthrough.run(client, db_session, say=lines.append)

    assert len(result.steps) == 6
    assert lines[-1] == "All 6 steps did what they say."

    # The one change the rules did not allow was decided by the parent, with
    # one of the three alternatives, and the session moved there.
    decided = (
        db_session.query(ApprovalRequest)
        .filter(ApprovalRequest.chosen_alternative_index.isnot(None))
        .one()
    )
    assert decided.status == ApprovalStatus.APPROVED
    session = db_session.query(ScheduledSession).get(result.ids["first_session"])
    assert session.start_utc.isoformat().startswith(decided.alternatives[0]["start"][:16])

    # The kid's skip is left waiting, so the try-it page opens on a card.
    waiting = db_session.query(ApprovalRequest).get(result.waiting_request_id)
    assert waiting.status == ApprovalStatus.PENDING


def test_the_app_never_imports_the_demo():
    for source in (REPO_ROOT / "app").rglob("*.py"):
        text = source.read_text(encoding="utf-8")
        assert "import demo" not in text and "from demo" not in text, source


def test_the_production_image_does_not_carry_the_demo():
    dockerfile = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    copies = [line for line in dockerfile.splitlines() if line.strip().startswith("COPY")]
    assert copies, "expected COPY lines in the Dockerfile"
    assert not any("demo" in line for line in copies)


def test_the_demo_refuses_a_real_database(monkeypatch):
    import pytest

    from demo.environment import refuse_a_real_database

    monkeypatch.setenv("DATABASE_URL", "postgresql://someone@db.example/mew")
    with pytest.raises(SystemExit):
        refuse_a_real_database()
