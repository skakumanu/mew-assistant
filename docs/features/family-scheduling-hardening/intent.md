# Intent: make the loop safe for a whole family's week

## Problem

The raw request (Dec 18, 2026): make mew-assistant robust enough to be a
parent's personal assistant for scheduling their kids' things.

The loop is built for one child at a time. A parent with two or more
children, who drives and waits for all of them, hits gaps that the rules
never see:

- A kid's or provider's change can land on top of a brother's or sister's
  session and still apply on its own, because the engine only looks at the
  one child's week.
- Two asks on the same session can both wait on the parent. Approving the
  older one applies a change made against a schedule that no longer exists.
- The three alternatives are worked out when the card is made. A parent who
  taps one a day later can land on a slot that has since been taken.
- With the notice rule switched off, a move into the past passes every rule.
  The alternatives can also include times earlier today that have passed.
- A session that runs past midnight passes "nothing past 6pm", because only
  the clock face of the end time was compared.
- A protected block that crosses midnight (a 9pm to 7am sleep block) is never
  enforced.

## Who it is for

Any parent or guardian running more than one child's schedule, and every
family that uses evening or overnight protected blocks.

## Done when

- A change that overlaps, or sits inside the buffer of, a sibling's session
  goes to the parent with its own reason, and the alternatives step around it.
- A newer ask on a session retires the older card.
- A tapped alternative is re-checked first; if it no longer fits, nothing
  moves and the card shows fresh times.
- No move, approval or alternative lands in the past.
- Sessions past midnight and overnight blocks are judged correctly.
- Every case above has a check, and the existing checks still pass.
