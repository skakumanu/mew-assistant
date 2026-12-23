# Spec: every endpoint asks for a sign-in

## Decision: retire, not protect

The 15 `/mew/...` endpoints are removed rather than given a sign-in check:

Nothing in the app calls them: not the screens, the calendar sync, the
webhooks, the voice code or the shortcut. They predate family accounts, so
bringing them up to date would mean a redesign for no user.

## In scope

- Remove `app/routers/{session,message,summary}.py`, plus `SummaryService` and
  its schemas, which nothing else uses.
- Keep `MessageService` (text-message webhooks) and `SessionService` (voice),
  with their tests moved from the endpoints to the services.
- `tests/test_sign_in_required.py`: every endpoint in the app's own schema
  answers "Not authenticated" to a signed-out request unless it is on the
  public list, and the retired addresses answer 404.

## Out of scope

- The database models, tables and stored rows. No migration.
- The `/debug-calendar` and `/test-token` helper pages, which show no family
  data. They are on the public list and can be retired separately.

## Rollback

Revert the commit. There is no data change to undo.
