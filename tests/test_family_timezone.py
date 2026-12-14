"""
A family's rules are wall-clock rules, whatever timezone they live in.

Every stored moment is UTC, but "only between 8am and 6pm" and "keep lunch
free" mean the family's own clock. These tests use a family in Los Angeles
(UTC-8 in winter, UTC-7 in summer), where comparing UTC against the rules
would park most afternoon sessions for no reason and offer alternatives in
the middle of the night.
"""

from datetime import datetime, time, timedelta

import pytest
from fastapi import status

from app.database.models import ApprovalRequest, RuleSet, ScheduledSession
from app.utils.locale import from_local, to_local

from .conftest import _auth

PACIFIC = "America/Los_Angeles"


def _local(days_ahead: int, hour: int, minute: int = 0) -> datetime:
    """A wall-clock time in Los Angeles, as UTC, ``days_ahead`` from today."""
    today = to_local(datetime.utcnow(), PACIFIC).date() + timedelta(days=days_ahead)
    return from_local(datetime(today.year, today.month, today.day, hour, minute), PACIFIC)


@pytest.fixture
def pacific_rules(db_session, family):
    ruleset = RuleSet(
        parent_id=family["parent"].id,
        child_id=family["kid"].id,
        timezone=PACIFIC,
        min_notice_hours=24,
        earliest_start=time(8, 0),
        latest_end=time(18, 0),
        require_same_provider_person=True,
        buffer_minutes=45,
        cancellation_needs_approval=True,
    )
    db_session.add(ruleset)
    db_session.commit()
    return ruleset


@pytest.fixture
def afternoon_session(db_session, family):
    """3:30pm in Los Angeles, which is 23:30 or 22:30 in UTC."""
    row = ScheduledSession(
        child_id=family["kid"].id,
        provider_org_id=family["org"].id,
        provider_person_id=family["dana"].id,
        title="ABA session",
        activity_type="aba",
        start_utc=_local(3, 15, 30),
        duration_minutes=90,
        source="calendar",
    )
    db_session.add(row)
    db_session.commit()
    db_session.refresh(row)
    return row


def _move(client, family, session, new_start):
    return client.post(
        "/requests",
        json={"session_id": session.id, "kind": "move", "new_start": new_start.isoformat()},
        headers=_auth(family["provider_login"]),
    )


class TestHoursAreTheFamilysHours:
    def test_an_afternoon_move_inside_the_hours_is_applied(
        self, client, family, pacific_rules, afternoon_session
    ):
        # 4pm to 5:30pm in Los Angeles: inside 8am-6pm, but past 18:00 in UTC.
        response = _move(client, family, afternoon_session, _local(3, 16, 0))

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["auto_applied"] is True, body
        assert body["reason_codes"] == []

    def test_a_move_past_six_local_is_parked(
        self, client, family, pacific_rules, afternoon_session
    ):
        body = _move(client, family, afternoon_session, _local(3, 18, 30)).json()

        assert body["auto_applied"] is False
        assert "latest_end" in body["reason_codes"]

    def test_a_morning_move_is_not_mistaken_for_too_early(
        self, client, family, pacific_rules, afternoon_session
    ):
        # 9am in Los Angeles is 16:00 or 17:00 UTC - fine either way - but
        # 7:30am local must be "too early" even though 15:30 UTC is not.
        assert _move(client, family, afternoon_session, _local(3, 9, 0)).json()["auto_applied"]
        body = _move(client, family, afternoon_session, _local(4, 7, 30)).json()
        assert body["auto_applied"] is False
        assert "latest_end" in body["reason_codes"]


class TestAlternativesAreRealTimes:
    def test_every_alternative_fits_the_hours_on_the_familys_clock(
        self, client, db_session, family, pacific_rules, afternoon_session
    ):
        body = _move(client, family, afternoon_session, _local(3, 18, 30)).json()

        assert len(body["alternatives"]) == 3
        for alternative in body["alternatives"]:
            local_start = to_local(datetime.fromisoformat(alternative["start"]), PACIFIC)
            local_end = local_start + timedelta(minutes=afternoon_session.duration_minutes)
            assert time(8, 0) <= local_start.time(), alternative
            assert local_end.time() <= time(18, 0), alternative

    def test_alternatives_are_stored_in_utc_and_labelled_in_local_time(
        self, client, db_session, family, pacific_rules, afternoon_session
    ):
        body = _move(client, family, afternoon_session, _local(3, 18, 30)).json()
        closest = body["alternatives"][0]

        stored = db_session.query(ApprovalRequest).filter(
            ApprovalRequest.id == body["request_id"]
        ).one()
        assert stored.alternatives[0]["start"].startswith(closest["start"][:16])

        local = to_local(datetime.fromisoformat(closest["start"]), PACIFIC)
        hour = local.strftime("%-I")
        assert f"at {hour}" in closest["label"], closest

    def test_choosing_an_alternative_lands_on_that_local_time(
        self, client, db_session, family, pacific_rules, afternoon_session
    ):
        body = _move(client, family, afternoon_session, _local(3, 18, 30)).json()

        chosen = client.post(
            f"/parent/approvals/{body['request_id']}/choose",
            json={"alternative_index": 0},
            headers=_auth(family["parent"]),
        )

        assert chosen.status_code == status.HTTP_200_OK
        db_session.refresh(afternoon_session)
        local = to_local(afternoon_session.start_utc, PACIFIC)
        assert time(8, 0) <= local.time() <= time(16, 30)
