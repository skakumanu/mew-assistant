# Spec: family scheduling hardening

## Engine (`app/services/rule_engine.py`, still pure)

- New reason code `sibling_overlap`. `evaluate()` and `alternatives()` take an
  optional `siblings` list (default empty, so every existing caller behaves as
  before). A sibling session that overlaps the proposed time, padded by the
  same `buffer_minutes`, adds `sibling_overlap`.
- `latest_end` compares whole moments: the end must not be later than the
  allowed end on the day the session starts.
- `ProtectedBlock.overlaps()` handles blocks whose end is at or before their
  start. An overnight block belongs to the weekday it starts on.
- `alternatives()` never returns a slot at or before `now`.

## Service (`app/services/change_request_service.py`)

- `submit()` refuses a move to a time at or before `now` (400).
- `submit()` loads the other children of the same parent (not cancelled, same
  window as the week) and passes them to the engine as siblings.
- `submit()` marks every older pending request on the same session as
  expired, with a `superseded` audit row, before applying or parking the new
  one.
- `choose_alternative()` re-checks the chosen slot against today's schedule
  and siblings. The notice rule is not applied to the parent's own pick. If
  the slot is in the past or breaks another rule, the request keeps waiting,
  its alternatives are recomputed and stored, an `alternatives_refreshed`
  audit row is written, and the call answers 409.
- `ensure_still_applies()` refuses "allow their time anyway" for a move whose
  time has passed (409). The approve route calls it before the approval is
  recorded.

## Copy

`reasons.sibling_overlap` in all four locale files. The Spanish, Hindi and
Arabic lines need a native speaker's review, like the rest of those files.

## Not in scope

- A rule toggle for families with two drivers. Today the sibling check is
  always on; it only ever sends a change to the parent, it never blocks one.
- The parent's own calendar (work meetings). Mew does not read it yet.
