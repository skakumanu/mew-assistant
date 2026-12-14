"""
A free, local, end-to-end walkthrough of Mew Assistant.

Everything here is a stand-in for the parts of the real app that need an
account somewhere else: sign-in (WorkOS in production), the database
(Postgres on Fly.io in production) and the provider's calendar (Google or a
published ICS feed in production). Nothing in this package is imported by
``app/``, and the Dockerfile does not copy it into the production image - see
``tests/test_end_to_end_demo.py``, which checks both.
"""
