"""
The iPhone shortcut key.

A parent makes one key on the screens and pastes it into a shortcut. The
key may ask for a change and list sessions, and nothing else: it cannot
approve, change rules, use the screens' routes, or make another key.
"""

import json
from datetime import datetime, timedelta

from fastapi import status

from app.database.models import APIKey, ScheduledSession
from app.utils.auth import SHORTCUT_KEY_SCOPE, generate_api_key

from .conftest import _auth


def _key(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Accept-Language": "en"}


def _make(client, family) -> str:
    response = client.post("/voice/shortcut-key", headers=_auth(family["parent"]))
    assert response.status_code == status.HTTP_201_CREATED
    return response.json()["key"]


class TestMakingTheKey:
    def test_a_parent_gets_a_key_once_and_its_status_after(self, client, db_session, family):
        response = client.post("/voice/shortcut-key", headers=_auth(family["parent"]))

        body = response.json()
        assert body["key"].startswith("mew_")
        assert body["active"] is True
        assert body["prefix"] == body["key"][:12] + "..."

        stored = db_session.query(APIKey).one()
        assert stored.key_hash != body["key"]  # only the fingerprint is kept
        assert json.loads(stored.scopes) == [SHORTCUT_KEY_SCOPE]

        status_body = client.get("/voice/shortcut-key", headers=_auth(family["parent"])).json()
        assert status_body["active"] is True
        assert "key" not in status_body

    def test_no_key_reads_as_off(self, client, family):
        body = client.get("/voice/shortcut-key", headers=_auth(family["parent"])).json()
        assert body == {
            "active": False,
            "prefix": None,
            "created_at": None,
            "last_used": None,
            "expires_at": None,
        }

    def test_a_new_key_turns_the_old_one_off(self, client, family, rules, session_row):
        old = _make(client, family)
        new = _make(client, family)

        assert client.get("/voice/sessions", headers=_key(old)).status_code == 401
        assert client.get("/voice/sessions", headers=_key(new)).status_code == 200

    def test_turning_it_off_stops_the_shortcut(self, client, family, rules, session_row):
        token = _make(client, family)

        response = client.delete("/voice/shortcut-key", headers=_auth(family["parent"]))

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert client.get("/voice/sessions", headers=_key(token)).status_code == 401
        body = client.get("/voice/shortcut-key", headers=_auth(family["parent"])).json()
        assert body["active"] is False

    def test_a_child_account_cannot_make_one(self, client, family):
        response = client.post("/voice/shortcut-key", headers=_auth(family["kid"]))
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_signing_in_is_required(self, client):
        assert client.post("/voice/shortcut-key").status_code == 401


class TestWhatTheKeyCanDo:
    def test_it_lists_the_childrens_upcoming_sessions(self, client, family, rules, session_row):
        token = _make(client, family)

        rows = client.get("/voice/sessions", headers=_key(token)).json()

        assert [row["id"] for row in rows] == [session_row.id]
        assert rows[0]["label"].startswith(f"{rows[0]['child_name']} - ABA session - ")

    def test_the_menu_maps_each_label_to_its_session(self, client, family, rules, session_row):
        token = _make(client, family)

        rows = client.get("/voice/sessions", headers=_key(token)).json()
        menu = client.get("/voice/sessions/menu", headers=_key(token)).json()

        assert menu == {rows[0]["label"]: session_row.id}

    def test_two_alike_sessions_get_different_menu_labels(
        self, client, db_session, family, rules, session_row
    ):
        twin = ScheduledSession(
            child_id=family["kid"].id,
            provider_org_id=family["org"].id,
            title=session_row.title,
            activity_type="aba",
            start_utc=session_row.start_utc,
            duration_minutes=60,
        )
        db_session.add(twin)
        db_session.commit()
        token = _make(client, family)

        menu = client.get("/voice/sessions/menu", headers=_key(token)).json()

        assert sorted(menu.values()) == sorted([session_row.id, twin.id])

    def test_a_parent_with_no_children_is_told_so(self, client, db_session, family):
        family["kid"].parent_id = None
        db_session.commit()
        token = _make(client, family)

        response = client.get("/voice/sessions", headers=_key(token))

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_past_and_cancelled_sessions_are_left_out(
        self, client, db_session, family, rules, session_row
    ):
        for start, cancelled in (
            (datetime.utcnow() - timedelta(days=1), False),
            (datetime.utcnow() + timedelta(days=2), True),
            (datetime.utcnow() + timedelta(days=30), False),
        ):
            db_session.add(
                ScheduledSession(
                    child_id=family["kid"].id,
                    provider_org_id=family["org"].id,
                    title="Other",
                    activity_type="aba",
                    start_utc=start,
                    duration_minutes=60,
                    is_cancelled=cancelled,
                )
            )
        db_session.commit()
        token = _make(client, family)

        rows = client.get("/voice/sessions", headers=_key(token)).json()

        assert [row["id"] for row in rows] == [session_row.id]

    def test_it_reads_back_then_moves_a_session(
        self, client, db_session, family, rules, session_row
    ):
        token = _make(client, family)
        new_start = session_row.start_utc.replace(hour=16, minute=0)
        body = {"session_id": session_row.id, "kind": "move", "new_start": new_start.isoformat()}

        first = client.post("/voice/requests", json=body, headers=_key(token)).json()
        assert first["confirmed"] is False
        db_session.refresh(session_row)
        assert session_row.start_utc != new_start

        second = client.post(
            "/voice/requests", json={**body, "confirmed": True}, headers=_key(token)
        )
        assert second.status_code == status.HTTP_200_OK
        db_session.refresh(session_row)
        assert session_row.start_utc == new_start

    def test_a_spoken_outcome_never_reads_out_choices(
        self, client, db_session, family, rules, session_row
    ):
        token = _make(client, family)
        late = session_row.start_utc.replace(hour=17, minute=0)

        response = client.post(
            "/voice/requests",
            json={
                "session_id": session_row.id,
                "kind": "move",
                "new_start": late.isoformat(),
                "confirmed": True,
            },
            headers=_key(token),
        ).json()

        # Choosing between times is done by tapping, never out loud.
        assert response["alternatives"] == []

    def test_it_records_when_it_was_last_used(self, client, db_session, family, rules, session_row):
        token = _make(client, family)
        client.get("/voice/sessions", headers=_key(token))

        assert db_session.query(APIKey).one().last_used is not None


class TestWhatTheKeyCannotDo:
    def test_it_cannot_approve_change_rules_or_use_the_screens(
        self, client, family, rules, session_row
    ):
        token = _make(client, family)

        for method, path in (
            ("post", "/voice/approvals/1/approve"),
            ("get", "/parent/approvals/inbox"),
            ("get", "/rules"),
            ("post", "/requests"),
            ("get", "/parent/week"),
        ):
            response = getattr(client, method)(path, headers=_key(token))
            assert response.status_code == status.HTTP_401_UNAUTHORIZED, path

    def test_it_cannot_make_or_turn_off_a_key(self, client, family):
        token = _make(client, family)

        assert client.post("/voice/shortcut-key", headers=_key(token)).status_code == 401
        assert client.delete("/voice/shortcut-key", headers=_key(token)).status_code == 401

    def test_a_made_up_key_is_refused(self, client):
        response = client.get("/voice/sessions", headers=_key("mew_not-a-real-key"))
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert "Make a new one in Mew" in response.json()["detail"]

    def test_an_expired_key_is_refused(self, client, db_session, family):
        token = _make(client, family)
        row = db_session.query(APIKey).one()
        row.expires_at = datetime.utcnow() - timedelta(minutes=1)
        db_session.commit()

        response = client.get("/voice/sessions", headers=_key(token))

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert "expired" in response.json()["detail"]

    def test_another_kind_of_key_is_refused(self, client, db_session, family):
        full_key, key_hash, key_prefix = generate_api_key()
        db_session.add(
            APIKey(
                user_id=family["parent"].id,
                key_name="Something else",
                key_hash=key_hash,
                key_prefix=key_prefix,
                is_active=True,
                scopes=json.dumps(["calendar"]),
            )
        )
        db_session.commit()

        assert client.get("/voice/sessions", headers=_key(full_key)).status_code == 401
