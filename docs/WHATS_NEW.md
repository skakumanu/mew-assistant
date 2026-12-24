# What's new in Mew

Plain-language notes about what changed, written for a parent using the
app - not for a developer reading a diff. For the full engineering detail
behind each release, see [`CHANGELOG.md`](../CHANGELOG.md).

---

## August 24, 2026

- Your child, your care team, and you can now all see the same schedule.
  A change your child or their therapist asks for happens right away if
  it fits the rules you've already set - no back-and-forth needed. If it
  doesn't fit, you get one simple choice to make, with a few good
  alternative times already suggested.
- Calendars stay in sync automatically. If you or your care team use
  Google Calendar (or another calendar app), a schedule change made in
  Mew shows up there too.
- You'll get a message about anything that needed your decision, and a
  quiet, readable list of everything that was handled for you without
  needing to ask.
- Mew now speaks Spanish, Hindi and Arabic in addition to English (the
  Hindi and Arabic wording is still being reviewed by a native speaker
  before we'd call it fully ready).
- Lots of small accessibility improvements: bigger buttons, calmer
  motion, and information that's never shown using color alone.

## September 9, 2026

- If your child is old enough to check their own phone calendar, you can
  now connect their Mew schedule to it. Once you set this up for them
  from the Providers tab, any change to their schedule - one you
  approve, or one their care team makes - shows up automatically on
  their own Google Calendar, the same one they already check. It only
  ever adds to their calendar; nothing from their personal calendar is
  ever read back into Mew.

## December 14, 2026

- Your rules now follow your own clock. Before, a change that fit "only
  between 8am and 6pm" could still come to you for a decision if you live
  outside the central US, and the suggested times could look odd. Now a
  change that fits your hours just happens, and every suggested time is a
  real time in your day.

## December 17, 2026

- Mew now looks at all your children's schedules together. If a change for
  one child would clash with a brother's or sister's session, or leave you
  no time to get between them, it comes to you instead of just happening,
  and the suggested times avoid the clash.
- If two changes are asked for the same session, only the newest one waits
  for you, so you never approve something that's out of date.
- When you pick a suggested time a while after it was offered, Mew checks it
  is still free first. If it isn't, nothing changes and you get fresh times.
- Mew never moves a session to a time that has already passed.
- Evening and overnight quiet times (like 9pm to 7am) are now respected, and
  a session can no longer slip past your latest time by running past
  midnight.

## December 18, 2026

- Moving a session to a new time from the Mew screens works again. A change
  in the December 17 update made those moves fail with an error.

## December 23, 2026

- We removed some early parts of Mew that no screen used any more, and added
  a check that everything holding your family's information asks for a
  sign-in. Nothing changes on your screens, and nothing you saved was deleted.

## December 24, 2026

- When you open a session to change it, the time box now shows the session's
  real time. Before, it could show a time several hours off, and moving the
  session without retyping the time would have moved it to that wrong time.

## Coming next

- You can ask Mew to move or skip a session from an iPhone shortcut, or by
  saying "Hey Siri, Mew shortcut". Make a shortcut key on the Rules tab and
  follow [the iPhone shortcut steps](IPHONE_SHORTCUT.md). The shortcut reads
  the change back before sending it, and anything that breaks your rules
  still waits for you on the screens.
