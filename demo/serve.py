"""
Try the three screens in a browser, on this computer, for free.

    python -m demo.serve

Then open http://127.0.0.1:8888/demo and pick who to be: Sarah (the
parent), Ellie (the kid) or Dana (the therapist). The family is set up by
the same walkthrough as ``python -m demo.walkthrough``, so Sarah opens on one
card waiting for her.

The page only listens on this computer (127.0.0.1), uses a fresh local
database each time it starts, and adds its "be this person" buttons to this
process only: ``app/main.py`` never has them, so they cannot reach the
deployed app.
"""

from __future__ import annotations

import argparse
import html
import sys
from datetime import timedelta

PEOPLE = {
    "parent": ("Sarah", "the parent", "/app/parent"),
    "kid": ("Ellie", "the kid", "/app/kid"),
    "provider": ("Dana R.", "the therapist", "/app/provider"),
}


def _page(rows: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mew Assistant: try it</title>
<style>
  body {{ font: 18px/1.5 system-ui, sans-serif; max-width: 34rem; margin: 2rem auto; padding: 0 1rem; }}
  form {{ margin: 0 0 1rem; }}
  button {{ font: inherit; width: 100%; min-height: 56px; border-radius: 12px; border: 1px solid #888;
           background: transparent; cursor: pointer; text-align: left; padding: .75rem 1rem; }}
  small {{ color: #666; display: block; }}
</style>
</head>
<body>
<h1>Mew Assistant: try it</h1>
<p>One fictional family, set up a moment ago. Pick who to be. You can come back
here to switch at any time.</p>
{rows}
<p><small>Runs only on this computer, with a fresh database each start. Nothing is
emailed or texted, and no outside account is used.</small></p>
</body>
</html>"""


def add_demo_routes(app, db_factory, user_ids: dict) -> None:
    """Add the try-it page and its 'be this person' buttons to this process's app."""
    from fastapi import HTTPException
    from fastapi.responses import HTMLResponse, RedirectResponse

    from app.database.models import User
    from app.utils.auth import SESSION_COOKIE, create_access_token

    async def try_it():
        rows = "".join(
            f'<form method="post" action="/demo/as/{who}"><button type="submit">'
            f"Be {html.escape(name)}<small>{html.escape(role)}</small></button></form>"
            for who, (name, role, _) in PEOPLE.items()
        )
        return HTMLResponse(_page(rows))

    async def be(who: str):
        if who not in PEOPLE or who not in user_ids:
            raise HTTPException(status_code=404, detail="Nobody by that name in the demo")
        db = db_factory()
        try:
            user = db.query(User).filter(User.id == user_ids[who]).one()
            token = create_access_token(
                {"sub": user.email, "user_id": user.id}, expires_delta=timedelta(hours=8)
            )
        finally:
            db.close()
        response = RedirectResponse(url=PEOPLE[who][2], status_code=303)
        response.set_cookie(
            SESSION_COOKIE, token, httponly=True, samesite="lax", max_age=8 * 3600, path="/"
        )
        return response

    app.add_api_route("/demo", try_it, methods=["GET"], include_in_schema=False)
    app.add_api_route("/demo/as/{who}", be, methods=["POST"], include_in_schema=False)


def _add_a_session_today(db, ids: dict) -> None:
    """
    Give Ellie something on today's screen, when there is time left today.

    It is too soon to change under Sarah's 24-hour notice rule, so tapping
    either of Ellie's buttons sends Sarah a second card.
    """
    from datetime import datetime, timezone

    from app.database.models import ScheduledSession
    from app.utils.locale import from_local, to_local
    from demo.walkthrough import TIMEZONE

    now_local = to_local(datetime.now(timezone.utc).replace(tzinfo=None), TIMEZONE)
    start_local = (now_local + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
    if start_local.date() != now_local.date() or start_local.hour > 21:
        return
    db.add(
        ScheduledSession(
            child_id=ids["child"],
            provider_org_id=ids["org"],
            title="Speech practice",
            activity_type="speech",
            start_utc=from_local(start_local, TIMEZONE),
            duration_minutes=45,
            source="manual",
        )
    )
    db.commit()


def seed():
    """Set up the family with the walkthrough, and return who is who."""
    from fastapi.testclient import TestClient

    from app.database.connection import SessionLocal
    from app.database.models import ProviderPerson
    from app.main import app
    from demo import walkthrough

    with TestClient(app) as client:
        db = SessionLocal()
        try:
            result = walkthrough.run(client, db, say=lambda line: None)
            dana = (
                db.query(ProviderPerson)
                .filter(ProviderPerson.org_id == result.ids["org"],
                        ProviderPerson.display_name == "Dana R.")
                .one()
            )
            _add_a_session_today(db, result.ids)
            return app, SessionLocal, {
                "parent": result.ids["parent"],
                "kid": result.ids["child"],
                "provider": dana.user_id,
            }
        finally:
            db.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Try Mew Assistant's screens locally.")
    parser.add_argument("--port", type=int, default=8888)
    args = parser.parse_args(argv)

    from demo.environment import prepare, refuse_a_real_database

    # The seed runs in-process, like the walkthrough; the browser is then
    # rate-limited like any real visitor.
    prepare(for_test_client=True)
    refuse_a_real_database()

    import os

    import uvicorn

    app, db_factory, user_ids = seed()
    os.environ.pop("TESTING", None)
    os.environ.pop("TESTING_SKIP_STRICT_RATE_LIMIT", None)
    add_demo_routes(app, db_factory, user_ids)

    print(f"Open http://127.0.0.1:{args.port}/demo in your browser. Press Ctrl+C to stop.")
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
