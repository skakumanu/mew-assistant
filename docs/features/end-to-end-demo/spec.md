# Spec: end-to-end demo and family-timezone fix

## The walkthrough (`demo/walkthrough.py`)

`python -m demo.walkthrough` makes a fresh SQLite file in a temporary
folder and plays six steps through FastAPI's in-process `TestClient`, so
every request goes through the real routes, middleware and services:

1. Parent sets up child, provider (two therapists) and rules with
   `POST /onboarding/setup`; the provider's published calendar feed is
   read in (served from memory through `httpx.MockTransport`, under the
   real ICS reader).
2. Provider moves a session 30 minutes inside the rules: applied at once.
3. Kid taps "Later, please" inside the rules: applied, kid told "Done."
4. Provider asks for 6:30pm, past the 6pm rule: parked with the
   `latest_end` reason and three alternatives.
5. Parent opens `GET /parent/approvals/inbox` and chooses the first
   alternative; provider's list, parent's week and "handled for you" log
   all show it.
6. Kid asks to skip a session: parked under `cancel_needs_approval`, left
   waiting.

Stand-ins, and only these: sign-in (the app issues the same token the
WorkOS callback would), the calendar feed, and the database. Fictional
people only. `run(client, db, say)` is importable so the test suite can call
it.

## The try-it page (`demo/serve.py`)

`python -m demo.serve` seeds the same family, adds one session later today
so the kid's screen has a card, then serves the app on `127.0.0.1:8888`
only. `/demo` offers "Be Sarah / Be Ellie / Be Dana"; each sets the session
cookie and opens `/app/parent`, `/app/kid` or `/app/provider`. Those two
routes are added to the running process only, never to `app/main.py`.

## Guard rails

- `demo/` is never imported from `app/` and is not copied into the
  production image (the Dockerfile copies `app/` and `scripts/` only);
  both are checked by `tests/test_end_to_end_demo.py`.
- The demo refuses to run against anything but a local SQLite file.
- Email, text and WhatsApp sending are switched off for demo runs.

## Timezone fix

- `ChangeRequestService.submit` converts the session, the week around it,
  the requested time and "now" into the family's local time
  (`RuleSet.timezone`) before calling the pure engine, and converts the
  engine's alternatives back to UTC before storing them. The engine itself
  is unchanged and stays pure.
- `RuleSetService.to_engine_session` takes an optional timezone.
- `POST /requests`, `POST /kid/ask`, `GET /kid/today` and the voice request
  route now label times in the family's timezone.
- A parent's card names the provider when the session has no single
  therapist, instead of ending in "with ".
- The shared `rules` test fixture now says plainly that its family lives on
  UTC, which is what those tests always assumed.
  `tests/test_family_timezone.py` covers a Los Angeles family.
