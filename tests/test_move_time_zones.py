"""
A new time can arrive with a zone attached.

The screens send ``toISOString()`` ("...Z") and an iPhone sends its own
offset ("...-08:00"). Both must land on the same plain UTC moment the
database uses, rather than failing to compare with it.
"""

from datetime import timedelta

import pytest
from fastapi import status

from app.utils.locale import as_utc

from .conftest import _auth


class TestAsUtc:
    def test_plain_moment_is_left_alone(self, session_row):
        assert as_utc(session_row.start_utc) == session_row.start_utc

    def test_nothing_stays_nothing(self):
        assert as_utc(None) is None


@pytest.mark.parametrize("path", ["/requests", "/voice/requests"])
class TestZonedMoves:
    def _move(self, client, family, session_row, path, stamp):
        body = {"session_id": session_row.id, "kind": "move", "new_start": stamp}
        if path == "/voice/requests":
            body["confirmed"] = True
        return client.post(path, json=body, headers=_auth(family["kid"]))

    def test_a_utc_stamp_from_the_screens_moves_the_session(
        self, client, db_session, family, rules, session_row, path
    ):
        new_start = session_row.start_utc.replace(hour=16, minute=0)

        response = self._move(client, family, session_row, path, new_start.isoformat() + "Z")

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["auto_applied"] is True
        db_session.refresh(session_row)
        assert session_row.start_utc == new_start

    def test_a_phone_offset_is_turned_into_utc(
        self, client, db_session, family, rules, session_row, path
    ):
        new_start = session_row.start_utc.replace(hour=16, minute=0)
        pacific = (new_start - timedelta(hours=8)).isoformat() + "-08:00"

        response = self._move(client, family, session_row, path, pacific)

        assert response.status_code == status.HTTP_200_OK
        db_session.refresh(session_row)
        assert session_row.start_utc == new_start

    def test_a_zoned_time_in_the_past_is_still_refused(
        self, client, family, rules, session_row, path
    ):
        response = self._move(client, family, session_row, path, "2020-01-01T10:00:00Z")

        assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_the_read_back_uses_the_phone_time_in_utc(client, family, rules, session_row):
    new_start = session_row.start_utc.replace(hour=16, minute=0)
    pacific = (new_start - timedelta(hours=8)).isoformat() + "-08:00"

    response = client.post(
        "/voice/requests",
        json={"session_id": session_row.id, "kind": "move", "new_start": pacific},
        headers=_auth(family["kid"]),
    )

    # Sarah's family is on UTC, so 16:00 UTC reads back as 4 PM.
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["readback"].endswith("4pm")
