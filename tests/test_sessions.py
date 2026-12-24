"""Test the session service, which the voice pipeline still uses."""

from app.schemas.session import SessionCreate
from app.services.session_service import SessionService


def _create(service, user_id, title="Math Homework", session_type="tutoring"):
    return service.create_session(
        SessionCreate(user_id=user_id, session_type=session_type, title=title)
    )


def test_create_session(db_session):
    session = _create(SessionService(db_session), "test_user_001")

    assert session.user_id == "test_user_001"
    assert session.session_type == "tutoring"
    assert session.status.value == "pending"


def test_get_session(db_session):
    service = SessionService(db_session)
    created = _create(service, "test_user_002", "Doctor Appointment", "scheduling")

    found = service.get_session(created.id)
    assert found.id == created.id
    assert found.user_id == "test_user_002"


def test_list_user_sessions(db_session):
    service = SessionService(db_session)
    for i in range(3):
        _create(service, "test_user_003", f"Session {i}")
    _create(service, "someone_else")

    assert len(service.get_user_sessions("test_user_003")) == 3
