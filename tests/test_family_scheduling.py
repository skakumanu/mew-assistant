"""
One parent, several children: the cases that make Mew safe to run a whole
family's week, not just one child's.

* A change that lands on a brother's or sister's session never applies on its
  own; it reaches the parent, and the alternatives step around the sibling.
* A move into the past is refused, even with the notice rule switched off.
* A newer ask on a session retires the older card still waiting on the parent.
* An alternative the parent taps days later is re-checked first: if the slot
  has since been taken, nothing moves and the card gets fresh times.
* "Allow their time anyway" is refused once that time has passed.

Every case passes a fixed clock, like ``tests/test_change_request_decisions.py``,
so nothing here depends on when the suite runs.
"""

from datetime import datetime, timedelta

import pytest
from fastapi import HTTPException

from app.database.models import (
    ApprovalAuditLog,
    ApprovalRequest,
    ApprovalStatus,
    ChangeKind,
    ScheduledSession,
    User,
)
from app.services.change_request_service import ChangeRequestService
from app.utils.auth import get_password_hash

NOW = datetime(2026, 9, 9, 8, 0)  # Wednesday; the family in conftest lives on UTC
BASE_START = datetime(2026, 9, 10, 15, 30)  # Thursday, 90 minutes -> ends 17:00


def _reset(db_session, row, start=BASE_START, duration=90):
    row.start_utc = start
    row.duration_minutes = duration
    db_session.commit()
    db_session.refresh(row)


@pytest.fixture
def sibling(db_session, family):
    """A second child of the same parent, with a session of their own."""
    brother = User(
        email="sam@example.com",
        username="sam",
        hashed_password=get_password_hash("password123"),
        is_active=True,
        is_kid_account=True,
        parent_id=family["parent"].id,
        display_name="Sam",
    )
    db_session.add(brother)
    db_session.commit()
    session = ScheduledSession(
        child_id=brother.id,
        provider_org_id=family["org"].id,
        provider_person_id=family["jordan"].id,
        title="Speech session",
        activity_type="speech",
        start_utc=datetime(2026, 9, 11, 16, 0),  # Friday 4pm
        duration_minutes=60,
        source="calendar",
    )
    db_session.add(session)
    db_session.commit()
    db_session.refresh(session)
    return {"kid": brother, "session": session}


class TestSiblings:
    async def test_landing_on_a_siblings_session_reaches_the_parent(
        self, db_session, family, rules, session_row, sibling
    ):
        _reset(db_session, session_row)
        outcome = await ChangeRequestService(db_session).submit(
            actor=family["kid"],
            session_id=session_row.id,
            kind=ChangeKind.MOVE,
            new_start=datetime(2026, 9, 11, 15, 30),  # overlaps Sam's Friday 4pm
            now=NOW,
        )

        assert outcome.auto_applied is False
        assert outcome.reason_codes == ["sibling_overlap"]
        db_session.refresh(session_row)
        assert session_row.start_utc == BASE_START, "nothing moves without the parent"

    async def test_the_alternatives_step_around_the_sibling(
        self, db_session, family, rules, session_row, sibling
    ):
        _reset(db_session, session_row)
        outcome = await ChangeRequestService(db_session).submit(
            actor=family["kid"],
            session_id=session_row.id,
            kind=ChangeKind.MOVE,
            new_start=datetime(2026, 9, 11, 15, 30),
            now=NOW,
        )

        sam = sibling["session"]
        sam_end = sam.start_utc + timedelta(minutes=sam.duration_minutes)
        pad = timedelta(minutes=rules.buffer_minutes)
        assert outcome.alternatives
        for option in outcome.alternatives:
            start = datetime.fromisoformat(option["start"])
            end = start + timedelta(minutes=session_row.duration_minutes)
            assert not (start < sam_end + pad and sam.start_utc < end + pad), option

    async def test_a_cancelled_sibling_session_is_not_in_the_way(
        self, db_session, family, rules, session_row, sibling
    ):
        _reset(db_session, session_row)
        sibling["session"].is_cancelled = True
        db_session.commit()

        outcome = await ChangeRequestService(db_session).submit(
            actor=family["kid"],
            session_id=session_row.id,
            kind=ChangeKind.MOVE,
            new_start=datetime(2026, 9, 11, 15, 30),
            now=NOW,
        )

        assert outcome.auto_applied is True

    async def test_another_familys_children_are_not_siblings(
        self, db_session, family, rules, session_row
    ):
        _reset(db_session, session_row)
        stranger_parent = User(
            email="other@example.com", username="other",
            hashed_password=get_password_hash("password123"), is_active=True,
            is_kid_account=False,
        )
        db_session.add(stranger_parent)
        db_session.commit()
        stranger_kid = User(
            email="otherkid@example.com", username="otherkid",
            hashed_password=get_password_hash("password123"), is_active=True,
            is_kid_account=True, parent_id=stranger_parent.id,
        )
        db_session.add(stranger_kid)
        db_session.commit()
        db_session.add(ScheduledSession(
            child_id=stranger_kid.id, provider_org_id=family["org"].id,
            provider_person_id=family["jordan"].id, title="Other family", activity_type="aba",
            start_utc=datetime(2026, 9, 11, 16, 0), duration_minutes=60, source="calendar",
        ))
        db_session.commit()

        outcome = await ChangeRequestService(db_session).submit(
            actor=family["kid"],
            session_id=session_row.id,
            kind=ChangeKind.MOVE,
            new_start=datetime(2026, 9, 11, 15, 30),
            now=NOW,
        )

        assert outcome.auto_applied is True


class TestTimeThatHasPassed:
    async def test_a_move_into_the_past_is_refused_even_with_notice_off(
        self, db_session, family, rules, session_row
    ):
        _reset(db_session, session_row)
        rules.min_notice_hours = None
        db_session.commit()

        with pytest.raises(HTTPException) as refused:
            await ChangeRequestService(db_session).submit(
                actor=family["kid"],
                session_id=session_row.id,
                kind=ChangeKind.MOVE,
                new_start=NOW - timedelta(hours=1),
                now=NOW,
            )

        assert refused.value.status_code == 400
        db_session.refresh(session_row)
        assert session_row.start_utc == BASE_START

    async def test_allowing_a_time_anyway_is_refused_once_it_has_passed(
        self, db_session, family, rules, session_row
    ):
        _reset(db_session, session_row)
        service = ChangeRequestService(db_session)
        parked = await service.submit(
            actor=family["provider_login"],
            session_id=session_row.id,
            kind=ChangeKind.MOVE,
            new_start=datetime(2026, 9, 10, 17, 30),  # past the 6pm end
            now=NOW,
        )
        assert parked.auto_applied is False

        with pytest.raises(HTTPException) as refused:
            service.ensure_still_applies(parked.request, now=datetime(2026, 9, 10, 18, 0))

        assert refused.value.status_code == 409
        db_session.refresh(parked.request)
        assert parked.request.status == ApprovalStatus.PENDING, "the card stays as it was"


class TestNewerAskWins:
    async def test_a_newer_ask_retires_the_older_card(
        self, db_session, family, rules, session_row
    ):
        _reset(db_session, session_row)
        service = ChangeRequestService(db_session)
        first = await service.submit(
            actor=family["kid"],
            session_id=session_row.id,
            kind=ChangeKind.MOVE,
            new_start=datetime(2026, 9, 10, 17, 30),
            now=NOW,
        )
        second = await service.submit(
            actor=family["provider_login"],
            session_id=session_row.id,
            kind=ChangeKind.MOVE,
            new_start=datetime(2026, 9, 10, 18, 0),
            now=NOW,
        )

        db_session.refresh(first.request)
        assert first.request.status == ApprovalStatus.EXPIRED
        assert second.request.status == ApprovalStatus.PENDING
        assert service.pending_for_session(session_row.id).id == second.request.id
        actions = [
            row.action
            for row in db_session.query(ApprovalAuditLog)
            .filter(ApprovalAuditLog.approval_request_id == first.request.id)
            .all()
        ]
        assert "superseded" in actions

    async def test_an_applied_change_also_retires_the_older_card(
        self, db_session, family, rules, session_row
    ):
        _reset(db_session, session_row)
        service = ChangeRequestService(db_session)
        first = await service.submit(
            actor=family["kid"],
            session_id=session_row.id,
            kind=ChangeKind.MOVE,
            new_start=datetime(2026, 9, 10, 17, 30),
            now=NOW,
        )
        applied = await service.submit(
            actor=family["provider_login"],
            session_id=session_row.id,
            kind=ChangeKind.MOVE,
            new_start=datetime(2026, 9, 10, 15, 0),
            now=NOW,
        )

        assert applied.auto_applied is True
        db_session.refresh(first.request)
        assert first.request.can_approve() is False


class TestTappingAnAlternativeLater:
    async def test_a_slot_taken_since_is_refused_and_the_card_refreshed(
        self, db_session, family, rules, session_row, sibling
    ):
        _reset(db_session, session_row)
        service = ChangeRequestService(db_session)
        parked = await service.submit(
            actor=family["kid"],
            session_id=session_row.id,
            kind=ChangeKind.MOVE,
            new_start=datetime(2026, 9, 10, 17, 30),
            now=NOW,
        )
        chosen = datetime.fromisoformat(parked.alternatives[0]["start"])

        # Meanwhile Sam's session is moved onto that very slot.
        sibling["session"].start_utc = chosen
        db_session.commit()

        request = db_session.get(ApprovalRequest, parked.request.id)
        with pytest.raises(HTTPException) as refused:
            await service.choose_alternative(request, family["parent"], 0, now=NOW)

        assert refused.value.status_code == 409
        db_session.refresh(session_row)
        db_session.refresh(request)
        assert session_row.start_utc == BASE_START, "nothing moved"
        assert request.status == ApprovalStatus.PENDING
        fresh = [datetime.fromisoformat(option["start"]) for option in request.alternatives]
        assert chosen not in fresh

    async def test_a_slot_that_still_fits_is_applied(
        self, db_session, family, rules, session_row
    ):
        _reset(db_session, session_row)
        service = ChangeRequestService(db_session)
        parked = await service.submit(
            actor=family["kid"],
            session_id=session_row.id,
            kind=ChangeKind.MOVE,
            new_start=datetime(2026, 9, 10, 17, 30),
            now=NOW,
        )
        chosen = datetime.fromisoformat(parked.alternatives[0]["start"])

        request = db_session.get(ApprovalRequest, parked.request.id)
        # The parent taps it 23 hours later: inside the notice window, but
        # the parent is the one deciding, so it still applies.
        later = NOW + timedelta(hours=23)
        assert chosen > later
        session = await service.choose_alternative(request, family["parent"], 0, now=later)

        assert session.start_utc == chosen
