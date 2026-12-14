# Intent: one end-to-end run of the whole loop, free and local

## Problem

The raw request (Dec 14, 2026): "help with end to end workflow" for
mew-assistant.

Every piece of the three-persona loop is built and tested on its own (558
passing checks), but nobody can watch the whole thing happen from start to
finish without three outside accounts: WorkOS for sign-in, a Postgres
database, and a provider calendar (Google or a published feed). There was
no single run that goes from "a parent sets up the family" to "the parent's
one-tap choice shows up on everyone's screen".

Building that run surfaced a real bug in the loop itself: the rule engine
compared the parent's wall-clock rules ("only between 8am and 6pm", "keep
lunch free") against UTC times. For a family in Chicago, any session ending
after noon local time broke the 6pm rule and was sent to the parent for no
reason; for Los Angeles, after 10am. The alternatives offered could land in
the middle of the night, and the labels were shown in Chicago time whatever
the family's own timezone.

## Who it is for

- The repo owner, to see and show the whole loop working in minutes.
- Anyone reviewing a change, as a single check that the loop still works
  end to end.
- Every family not on UTC, which is every family, for the timezone fix.

## Done when

- One command runs the whole loop through the real HTTP routes, prints it in
  plain words, and stops loudly if any step misbehaves.
- One command serves the real parent, kid and provider screens on this
  computer with a fictional family, no outside accounts.
- A check in the test suite runs the same walkthrough, so it cannot rot.
- The rule engine judges the family's own clock, and alternatives and their
  labels are real times in the family's timezone.
