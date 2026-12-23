# Plan: every endpoint asks for a sign-in

Branch: `hotfix/sign-in-checks` off `master`, so it can ship on its own.

1. Remove the three routers and their mounts in `app/main.py` and
   `app/routers/__init__.py`; remove `SummaryService` and its schemas.
2. Move the session and message tests onto the services that stay.
3. Add `tests/test_sign_in_required.py`.
4. Update `docs/ARCHITECTURE.md`, `CHANGELOG.md`, `docs/WHATS_NEW.md` and
   `APP_VERSION` (1.3.2).
5. Run `pytest tests/` and `flake8 app tests`.
6. Open a pull request to `master`; merge and release on explicit instruction,
   then bring the change into `develop`.
