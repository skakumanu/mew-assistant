"""
Every endpoint asks for a sign-in, unless it is listed here as public.

The list is the point: a new endpoint without a sign-in check fails this
module until someone either adds the check or decides, in review, that the
endpoint belongs on the public list.
"""

import re

import pytest

from app.main import app

# Reachable without signing in, on purpose. None of these returns a family's
# records: they are the sign-in flow itself, page shells that load their data
# through signed-in calls, health checks, and callbacks that verify their own
# signature.
PUBLIC = {
    ("GET", "/"),
    ("GET", "/health"),
    ("GET", "/version"),
    ("GET", "/auth/captcha/challenge"),
    ("POST", "/auth/captcha/verify"),
    ("GET", "/auth/workos/login"),
    ("GET", "/auth/workos/callback"),
    ("GET", "/app/sign-in"),
    ("POST", "/app/sign-out"),
    ("GET", "/app/parent"),
    ("GET", "/app/guardian"),
    ("GET", "/app/kid"),
    ("GET", "/app/provider"),
    ("GET", "/app/setup"),
    ("GET", "/calendar"),
    ("GET", "/debug-calendar"),
    ("GET", "/test-token"),
    ("GET", "/calendar-sync/google/callback"),
    ("GET", "/calendar-sync/google/kid/callback"),
    ("GET", "/webhooks/health"),
    ("GET", "/webhooks/sms/status"),
    ("POST", "/webhooks/sms/incoming"),
    ("POST", "/webhooks/whatsapp/incoming"),
}

RETIRED = [
    ("POST", "/mew/session"),
    ("POST", "/mew/confirm"),
    ("GET", "/mew/session/1"),
    ("PATCH", "/mew/session/1"),
    ("GET", "/mew/sessions/user/1"),
    ("POST", "/mew/ingest"),
    ("POST", "/mew/ingest/batch"),
    ("PATCH", "/mew/message/1/processed"),
    ("GET", "/mew/messages/unprocessed"),
    ("GET", "/mew/messages/session/1"),
    ("GET", "/mew/messages/user/1"),
    ("POST", "/mew/summary"),
    ("GET", "/mew/summary"),
    ("GET", "/mew/summary/1"),
    ("GET", "/mew/summaries/user/1"),
]


def _endpoints():
    """Every (method, path) the app serves, from its own schema."""
    return sorted(
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        for method in operations
        if method in {"get", "post", "put", "patch", "delete"}
    )


@pytest.mark.parametrize("method,path", [e for e in _endpoints() if e not in PUBLIC])
def test_signed_out_request_is_refused(client, method, path):
    response = client.request(method, re.sub(r"\{[^}]+\}", "1", path))

    assert response.status_code in (401, 403), f"{method} {path} answered without a sign-in"
    # The sign-in check itself, not some other refusal such as bot protection.
    assert response.json()["detail"] == "Not authenticated"


@pytest.mark.parametrize("method,path", RETIRED)
def test_retired_endpoints_are_gone(client, method, path):
    assert client.request(method, path, json={}).status_code == 404


def test_public_list_has_no_stale_entries():
    assert PUBLIC <= set(_endpoints())
