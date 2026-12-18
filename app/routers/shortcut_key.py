"""
The iPhone shortcut key, and the list a shortcut picks a session from.

A shortcut on a phone cannot read the screens' sign-in cookie. A parent can
make one key here, signed in on the screens, and paste it into the shortcut.
The key works only on the voice routes that ask for a change
(``get_voice_user``); it cannot approve anything, change rules, or make
another key. Making a new key turns the old one off, and the key itself is
shown once and never stored, only its fingerprint.
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session as DbSession

from ..database import get_db
from ..database.models import APIKey, ScheduledSession, User
from ..services.ruleset_service import RuleSetService
from ..utils.auth import (
    SHORTCUT_KEY_DAYS,
    SHORTCUT_KEY_NAME,
    SHORTCUT_KEY_SCOPE,
    generate_api_key,
    get_current_user,
    get_voice_user,
    verify_parent_account,
)
from ..utils.locale import to_local
from ..utils.locale_context import translator_for

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice", tags=["Voice"])

UPCOMING_DAYS = 14


class ShortcutKeyStatus(BaseModel):
    active: bool
    prefix: Optional[str] = None
    created_at: Optional[datetime] = None
    last_used: Optional[datetime] = None
    expires_at: Optional[datetime] = None


class ShortcutKeyCreated(ShortcutKeyStatus):
    key: str


class VoiceSession(BaseModel):
    """One row a shortcut can offer in a "Choose from List" step."""

    id: int
    label: str
    title: str
    child_name: str
    when: str
    start_utc: datetime


def _active_keys(db: DbSession, user: User) -> List[APIKey]:
    rows = (
        db.query(APIKey)
        .filter(APIKey.user_id == user.id, APIKey.is_active.is_(True))
        .order_by(APIKey.created_at.desc())
        .all()
    )
    keep = []
    for row in rows:
        try:
            scopes = json.loads(row.scopes or "[]")
        except ValueError:
            scopes = []
        if SHORTCUT_KEY_SCOPE in scopes:
            keep.append(row)
    return keep


def _status(row: Optional[APIKey]) -> ShortcutKeyStatus:
    if row is None:
        return ShortcutKeyStatus(active=False)
    return ShortcutKeyStatus(
        active=True,
        prefix=row.key_prefix,
        created_at=row.created_at,
        last_used=row.last_used,
        expires_at=row.expires_at,
    )


@router.get("/shortcut-key", response_model=ShortcutKeyStatus)
async def shortcut_key_status(
    current_user: User = Depends(get_current_user), db: DbSession = Depends(get_db)
):
    """Whether a shortcut key is on, and when it was last used. Never the key itself."""
    verify_parent_account(current_user)
    keys = _active_keys(db, current_user)
    return _status(keys[0] if keys else None)


@router.post(
    "/shortcut-key", response_model=ShortcutKeyCreated, status_code=status.HTTP_201_CREATED
)
async def make_shortcut_key(
    current_user: User = Depends(get_current_user), db: DbSession = Depends(get_db)
):
    """
    Make a new key for the iPhone shortcut, turning any older one off.

    Only a signed-in parent can do this; a shortcut key is refused here,
    because ``get_current_user`` does not accept one.
    """
    verify_parent_account(current_user)
    for old in _active_keys(db, current_user):
        old.is_active = False

    full_key, key_hash, key_prefix = generate_api_key()
    row = APIKey(
        user_id=current_user.id,
        key_name=SHORTCUT_KEY_NAME,
        key_hash=key_hash,
        key_prefix=key_prefix,
        is_active=True,
        expires_at=datetime.utcnow() + timedelta(days=SHORTCUT_KEY_DAYS),
        scopes=json.dumps([SHORTCUT_KEY_SCOPE]),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    logger.info("Shortcut key made for user %s", current_user.id)

    return ShortcutKeyCreated(key=full_key, **_status(row).model_dump())


@router.delete("/shortcut-key", status_code=status.HTTP_204_NO_CONTENT)
async def turn_off_shortcut_key(
    current_user: User = Depends(get_current_user), db: DbSession = Depends(get_db)
):
    """Turn the shortcut key off. The shortcut stops working at once."""
    verify_parent_account(current_user)
    for old in _active_keys(db, current_user):
        old.is_active = False
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/sessions", response_model=List[VoiceSession])
async def sessions_to_change(
    http_request: Request,
    current_user: User = Depends(get_voice_user),
    db: DbSession = Depends(get_db),
):
    """
    The next two weeks of sessions the caller may ask to change.

    A parent sees every child's sessions; a child sees their own. Each row
    carries a ready-made label ("Sindhu - ABA session - Mon 3:30pm") so a
    shortcut can show it in a list and send back only the ``id``.
    """
    if current_user.is_kid_account:
        children = [current_user]
    else:
        children = db.query(User).filter(User.parent_id == current_user.id).all()
    if not children:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="There are no children on this account yet.",
        )

    names = {kid.id: kid.display_name or kid.username or kid.email for kid in children}
    now = datetime.utcnow()
    rows = (
        db.query(ScheduledSession)
        .filter(
            ScheduledSession.child_id.in_(list(names)),
            ScheduledSession.start_utc >= now,
            ScheduledSession.start_utc < now + timedelta(days=UPCOMING_DAYS),
            ScheduledSession.is_cancelled.isnot(True),
        )
        .order_by(ScheduledSession.start_utc)
        .all()
    )

    translator = translator_for(http_request.headers.get("accept-language"), current_user, db)
    rules = RuleSetService(db)
    out = []
    for row in rows:
        when = translator.when(to_local(row.start_utc, rules.timezone_for_child(row.child_id)))
        child_name = names.get(row.child_id, "")
        out.append(
            VoiceSession(
                id=row.id,
                label=f"{child_name} - {row.title} - {when}",
                title=row.title,
                child_name=child_name,
                when=when,
                start_utc=row.start_utc,
            )
        )
    return out


@router.get("/sessions/menu", response_model=Dict[str, int])
async def sessions_menu(
    http_request: Request,
    current_user: User = Depends(get_voice_user),
    db: DbSession = Depends(get_db),
):
    """
    The same sessions as one label-to-id dictionary.

    An iPhone shortcut shows a dictionary's keys in "Choose from List" and
    then reads the chosen key's value, which is the simplest reliable way to
    get from "Sindhu - ABA session - Mon 3:30pm" back to the session's id.
    """
    rows = await sessions_to_change(http_request, current_user, db)
    menu: Dict[str, int] = {}
    for row in rows:
        label = row.label if row.label not in menu else f"{row.label} (#{row.id})"
        menu[label] = row.id
    return menu
