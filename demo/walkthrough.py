"""
One family's week, from setup to a decided change, through the real API.

Run it:

    python -m demo.walkthrough

It makes a fresh local database, then plays the three people in the
three-persona loop (see ``docs/THREE_PERSONA_SCHEDULING.md``):

1. Sarah, the parent, sets up her daughter Ellie, their therapy provider and
   her rules in one call, and the provider's calendar is read in.
2. Dana, a therapist at the provider, moves a session inside Sarah's rules,
   and it simply happens.
3. Ellie asks for a later time, inside the rules, and it simply happens.
4. Dana asks for a time outside Sarah's rules, and Sarah gets one card with
   three times that do fit.
5. Sarah taps the first of the three, and Dana's calendar view, Sarah's
   week and her "handled for you" list all show the new time.
6. Ellie asks to skip a session, which Sarah's rules say always comes to
   her, so it waits on Sarah's screen.

Every step calls the same HTTP routes the screens call. The only stand-ins
are for things that need an outside account: sign-in (WorkOS), the
provider's calendar feed (served from memory, never fetched), and the
database (a local SQLite file). The people are fictional.
"""

from __future__ import annotations

import sys
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, List, Optional

TIMEZONE = "America/Los_Angeles"
FEED_URL = "https://calendar.example/bright-steps-aba.ics"

RULES = {
    "timezone": TIMEZONE,
    "min_notice_hours": 24,
    "earliest_start": "08:00:00",
    "latest_end": "18:00:00",
    "buffer_minutes": 45,
    "cancellation_needs_approval": True,
}


class DemoStepFailed(AssertionError):
    """A step did not do what the walkthrough says it does."""


@dataclass
class Step:
    title: str
    lines: List[str] = field(default_factory=list)


@dataclass
class Result:
    steps: List[Step] = field(default_factory=list)
    ids: Dict[str, int] = field(default_factory=dict)
    waiting_request_id: Optional[int] = None


# ---------------------------------------------------------------------------
# The provider's calendar, as a published feed
# ---------------------------------------------------------------------------


def _utc_now() -> datetime:
    """Naive UTC, the way the app stores every moment."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _local_day(days_ahead: int, hour: int, minute: int = 0) -> datetime:
    """A wall-clock time in the family's timezone, ``days_ahead`` from today."""
    from app.utils.locale import to_local

    today = to_local(_utc_now(), TIMEZONE).date()
    day = today + timedelta(days=days_ahead)
    return datetime(day.year, day.month, day.day, hour, minute)


def provider_feed() -> str:
    """Two ABA sessions next week, written the way a booking tool publishes them."""
    from app.utils.locale import from_local

    def event(uid: str, local_start: datetime, minutes: int) -> str:
        start = from_local(local_start, TIMEZONE)
        end = start + timedelta(minutes=minutes)
        return (
            "BEGIN:VEVENT\n"
            f"UID:{uid}\n"
            "SUMMARY:ABA session\n"
            f"DTSTART:{start.strftime('%Y%m%dT%H%M%SZ')}\n"
            f"DTEND:{end.strftime('%Y%m%dT%H%M%SZ')}\n"
            "END:VEVENT\n"
        )

    return (
        "BEGIN:VCALENDAR\n"
        + event("demo-aba-1", _local_day(3, 15, 30), 90)
        + event("demo-aba-2", _local_day(5, 9, 0), 90)
        + "END:VCALENDAR\n"
    )


@contextmanager
def feed_served_from_memory():
    """
    Answer the provider's calendar URL from memory instead of the internet.

    This swaps only the HTTP transport underneath the real ICS reader, so
    the parsing and the import are exactly what production runs.
    """
    import httpx

    import app.services.calendar_sync_service as sync_module
    from app.integrations.calendar_sync.ics import IcsFeedAdapter

    body = provider_feed()

    def adapter(url, client=None):
        transport = httpx.MockTransport(lambda request: httpx.Response(200, text=body))
        return IcsFeedAdapter(url, client=httpx.AsyncClient(transport=transport))

    original = sync_module.IcsFeedAdapter
    sync_module.IcsFeedAdapter = adapter
    try:
        yield
    finally:
        sync_module.IcsFeedAdapter = original


# ---------------------------------------------------------------------------
# Sign-in stand-in
# ---------------------------------------------------------------------------


def headers_for(user) -> dict:
    """
    What a browser carries after signing in.

    In production WorkOS signs the person in and the app issues this same
    token as a cookie (``app/routers/oauth_workos.py``). Here the app issues
    it directly, because there is no WorkOS account to sign in to.
    """
    from app.utils.auth import create_access_token

    token = create_access_token({"sub": user.email, "user_id": user.id})
    return {"Authorization": f"Bearer {token}", "Accept-Language": "en"}


def _make_parent(db):
    from app.database.models import User
    from app.utils.auth import get_password_hash

    parent = User(
        email="sarah@family.example",
        username="sarah",
        hashed_password=get_password_hash("not-used-in-the-demo"),
        is_active=True,
        is_kid_account=False,
        display_name="Sarah",
    )
    db.add(parent)
    db.commit()
    db.refresh(parent)
    return parent


def _give_dana_a_login(db, org_id: int):
    """The provider's therapist signs in too, to see and ask about sessions."""
    from app.database.models import ProviderPerson, User
    from app.utils.auth import get_password_hash

    login = User(
        email="dana@brightsteps.example",
        username="dana",
        hashed_password=get_password_hash("not-used-in-the-demo"),
        is_active=True,
        is_kid_account=False,
        display_name="Dana R.",
    )
    db.add(login)
    db.commit()
    dana = (
        db.query(ProviderPerson)
        .filter(ProviderPerson.org_id == org_id, ProviderPerson.display_name == "Dana R.")
        .one()
    )
    dana.user_id = login.id
    db.commit()
    db.refresh(login)
    return login


# ---------------------------------------------------------------------------
# The walkthrough
# ---------------------------------------------------------------------------


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise DemoStepFailed(message)


def _ok(response, what: str) -> dict:
    _check(
        response.status_code == 200,
        f"{what} answered {response.status_code}: {response.text[:300]}",
    )
    return response.json()


def run(client, db, say: Callable[[str], None] = print) -> Result:
    """
    Play the whole loop against ``client`` (a FastAPI TestClient) and ``db``.

    Raises ``DemoStepFailed`` the moment any step does not do what it says.
    """
    from app.database.models import User
    from app.utils.locale import from_local

    result = Result()

    def step(title: str) -> Step:
        current = Step(title)
        result.steps.append(current)
        say("")
        say(f"{len(result.steps)}. {title}")
        return current

    def note(current: Step, line: str) -> None:
        current.lines.append(line)
        say(f"   {line}")

    # 1. Setup -------------------------------------------------------------
    current = step("Sarah sets up Ellie's week in one go")
    sarah = _make_parent(db)
    sarah_headers = headers_for(sarah)
    with feed_served_from_memory():
        setup = _ok(
            client.post(
                "/onboarding/setup",
                json={
                    "child": {"display_name": "Ellie", "age": 8},
                    "providers": [
                        {
                            "name": "Bright Steps ABA",
                            "kind": "aba",
                            "calendar_provider": "ics",
                            "calendar_account_id": FEED_URL,
                            "people": [{"display_name": "Dana R."}, {"display_name": "Jordan P."}],
                        }
                    ],
                    "rules": RULES,
                },
                headers=sarah_headers,
            ),
            "Setup",
        )
    org = setup["providers"][0]
    _check(org["sessions_imported"] == 2, f"expected 2 sessions from the feed, got {org}")
    result.ids.update(parent=sarah.id, child=setup["child_id"], org=org["id"])
    note(current, "Her rules: at least 24 hours' notice, only between 8am and 6pm,")
    note(current, "lunch from noon to 1pm kept free, 45 minutes between sessions,")
    note(current, "and a skipped session always comes to her.")
    note(current, f"Read {org['sessions_imported']} sessions from Bright Steps ABA's calendar.")

    ellie = db.query(User).filter(User.id == setup["child_id"]).one()
    ellie_headers = headers_for(ellie)
    dana = _give_dana_a_login(db, org["id"])
    dana_headers = headers_for(dana)

    sessions = _ok(client.get("/provider/sessions", headers=dana_headers), "Dana's sessions")
    _check(len(sessions) == 2, f"Dana should see 2 sessions, saw {len(sessions)}")
    sessions = sorted((row["session"] for row in sessions), key=lambda s: s["start_utc"])
    first, second = sessions[0]["id"], sessions[1]["id"]
    result.ids.update(first_session=first, second_session=second)
    first_start = datetime.fromisoformat(sessions[0]["start_utc"])

    # 2. A change inside the rules -----------------------------------------
    current = step("Dana moves a session by half an hour, inside Sarah's rules")
    moved = _ok(
        client.post(
            "/requests",
            json={
                "session_id": first,
                "kind": "move",
                "new_start": (first_start + timedelta(minutes=30)).isoformat(),
            },
            headers=dana_headers,
        ),
        "Dana's move",
    )
    _check(moved["auto_applied"] is True, f"a compliant move should apply at once: {moved}")
    note(current, "It happened straight away. Nobody had to decide.")
    note(current, f"Dana was told: {moved['message']}")

    # 3. The kid asks ------------------------------------------------------
    current = step("Ellie taps 'Later, please' on her other session")
    later = _ok(
        client.post("/kid/ask", json={"session_id": second, "ask": "later"}, headers=ellie_headers),
        "Ellie's ask",
    )
    _check(later["auto_applied"] is True, f"a later time inside the rules should apply: {later}")
    _check(later["reason_codes"] == [], "a kid is never shown a rule")
    note(current, f"Ellie was told: {later['message']}")

    # 4. A change outside the rules ----------------------------------------
    current = step("Dana asks for 6:30pm, which is past Sarah's 6pm limit")
    late_start = from_local(_local_day(3, 18, 30), TIMEZONE)
    parked = _ok(
        client.post(
            "/requests",
            json={"session_id": first, "kind": "move", "new_start": late_start.isoformat()},
            headers=dana_headers,
        ),
        "Dana's late move",
    )
    _check(parked["auto_applied"] is False, f"a move past 6pm should wait for Sarah: {parked}")
    _check("latest_end" in parked["reason_codes"], f"expected the hours rule: {parked}")
    _check(len(parked["alternatives"]) == 3, f"expected 3 alternatives: {parked}")
    note(current, f"It waits for Sarah, because it is {parked['reasons_text']}.")
    note(current, "Sarah's card already carries three times that do fit:")
    for alternative in parked["alternatives"]:
        note(current, f"  - {alternative['label']} ({alternative['note']})")

    # 5. The parent decides with one tap ------------------------------------
    current = step("Sarah opens her 'Needs you' card and taps the first time")
    inbox = _ok(client.get("/parent/approvals/inbox", headers=sarah_headers), "Sarah's inbox")
    _check(len(inbox) == 1, f"Sarah should have exactly one card, has {len(inbox)}")
    chosen = _ok(
        client.post(
            f"/parent/approvals/{parked['request_id']}/choose",
            json={"alternative_index": 0},
            headers=sarah_headers,
        ),
        "Sarah's choice",
    )
    _check(
        chosen["start_utc"].startswith(parked["alternatives"][0]["start"][:16]),
        f"the session should now be at the chosen time: {chosen}",
    )
    note(current, f"The session is now {chosen['when']}.")

    after = _ok(client.get("/provider/sessions", headers=dana_headers), "Dana's sessions again")
    moved_row = next(row["session"] for row in after if row["session"]["id"] == first)
    _check(moved_row["start_utc"] == chosen["start_utc"], "Dana should see the new time")
    note(current, "Dana's list shows the new time too.")

    _ok(client.get("/parent/week", headers=sarah_headers), "Sarah's week")
    log = _ok(client.get("/parent/log", headers=sarah_headers), "Sarah's log")
    _check(len(log) >= 2, f"the quiet log should list the handled changes: {log}")
    note(current, f"Sarah's 'Handled for you' list has {len(log)} entries, newest first:")
    for entry in log[:3]:
        note(current, f"  - {entry.get('text') or entry}")

    # 6. Something that always comes to the parent ---------------------------
    current = step("Ellie asks to skip a session, which always comes to Sarah")
    skip = _ok(
        client.post("/kid/ask", json={"session_id": second, "ask": "skip"}, headers=ellie_headers),
        "Ellie's skip",
    )
    _check(skip["auto_applied"] is False, f"a skip should wait for Sarah: {skip}")
    _check(skip["reason_codes"] == ["cancel_needs_approval"], f"unexpected reasons: {skip}")
    result.waiting_request_id = skip["request_id"]
    note(current, f"Ellie was told: {skip['message']}")
    note(current, "Sarah has one card waiting. The try-it page lets you answer it.")

    say("")
    say(f"All {len(result.steps)} steps did what they say.")
    return result


def main() -> int:
    from demo.environment import prepare, refuse_a_real_database

    database_path = prepare(for_test_client=True)
    refuse_a_real_database()

    from fastapi.testclient import TestClient

    from app.database.connection import SessionLocal
    from app.main import app

    print("Mew Assistant: one family's week, start to finish")
    print(f"(a fresh local database at {database_path}; the people are fictional)")
    with TestClient(app) as client:
        db = SessionLocal()
        try:
            run(client, db)
        except DemoStepFailed as failure:
            print(f"\nStopped: {failure}")
            return 1
        finally:
            db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
