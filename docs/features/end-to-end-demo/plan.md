# Plan: end-to-end demo and family-timezone fix

Branch: `feature/end-to-end-demo` off `develop`.

1. Write `demo/walkthrough.py`; run it. It stopped at step 2: a 4pm move in
   Los Angeles was parked as "outside the allowed hours". Traced to the
   engine comparing UTC against wall-clock rules.
2. Fix the timezone boundary in `change_request_service.py` and
   `ruleset_service.py`; label times in the family's timezone in the
   request, kid and voice routes. Pin the shared `rules` fixture to UTC.
3. Add `tests/test_family_timezone.py` and confirm it fails on the old code
   and passes on the new.
4. Write `demo/serve.py`; check each of the three screens loads with the
   demo cookie, and that a kid's tap reaches the parent's inbox.
5. Add `tests/test_end_to_end_demo.py`.
6. Run `pytest tests/` and both `flake8` passes.
7. Push, open a draft PR to `develop`. The `develop` → `master` promotion,
   the version bump and the release tag wait for the owner.
