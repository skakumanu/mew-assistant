# Intent: every endpoint asks for a sign-in

## Problem

The original `/mew/...` endpoints for sessions, messages and summaries were
written before the app had accounts. The three-persona screens, the calendar
sync, the text-message webhooks and the shortcut all use newer code, so the
old endpoints are unused. Separately, nothing in the test suite confirms that
each endpoint has a sign-in check.

## Outcome

- Every endpoint asks for a sign-in, except a short list that is public on
  purpose.
- A new endpoint without a sign-in check fails the test suite.
- No screen changes and no stored data is altered.
