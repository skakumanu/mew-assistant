# Try Mew Assistant in five minutes, for free

Two ways to see the whole loop work, on your own computer, with a
fictional family and no outside accounts.

## Set up once

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 1. Watch it happen

```bash
python -m demo.walkthrough
```

It prints six short steps: Sarah sets up her daughter Ellie's week, the
therapist and Ellie each make a change that fits Sarah's rules (it just
happens), the therapist asks for a time that does not fit (Sarah gets one
card with three times that do), Sarah taps one, and everyone sees the new
time. It ends with "All 6 steps did what they say." If any step misbehaves
it stops and says which.

## 2. Click through it yourself

```bash
python -m demo.serve
```

Open http://127.0.0.1:8888/demo and pick who to be: Sarah (the parent),
Ellie (the kid) or Dana (the therapist). Sarah opens on a card waiting for
her. Come back to `/demo` to switch people. Press Ctrl+C to stop.

## What is real and what is a stand-in

Everything the family sees runs the real app: the same screens, the same
rules and the same decisions. Three things are stood in, because they need
an account somewhere else:

- **Signing in.** The real app uses WorkOS. Here the "Be Sarah" button signs
  you in directly.
- **The therapist's calendar.** The real app reads Google Calendar or a
  published calendar link. Here the calendar is built in.
- **The database.** The real app uses Postgres on Fly.io. Here it is a fresh
  local file each time.

Nothing is emailed or texted. The page only answers on this computer.
