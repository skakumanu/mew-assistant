"""Test the message service, which the text-message webhooks still use."""

from app.schemas.message import MessageIngest
from app.services.message_service import MessageService


def _message(**overrides):
    fields = {
        "channel": "email",
        "sender": "parent@example.com",
        "subject": "Question about session",
        "body": "When is the next tutoring session?",
    }
    return MessageIngest(**{**fields, **overrides})


def test_ingest_message(db_session):
    message = MessageService(db_session).ingest_message(_message())

    assert message.channel.value == "email"
    assert message.sender == "parent@example.com"
    assert message.processed is False


def test_batch_ingest(db_session):
    batch = [_message(sender=f"user{i}@example.com") for i in range(5)]

    assert len(MessageService(db_session).ingest_batch(batch)) == 5


def test_get_unprocessed_messages(db_session):
    service = MessageService(db_session)
    stored = [service.ingest_message(_message(sender=f"user{i}@example.com")) for i in range(3)]
    service.mark_processed(stored[0].id)

    waiting = service.get_unprocessed_messages()
    assert {m.id for m in waiting} == {m.id for m in stored[1:]}
