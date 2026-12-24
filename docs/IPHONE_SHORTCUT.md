# Ask Mew for a change from your iPhone

This sets up one iPhone shortcut that asks Mew to move a session. You can
run it by tapping it or by saying "Hey Siri, Mew shortcut". It reads the
change back to you before it sends anything.

The shortcut can only **ask**. If a change breaks one of your rules, it
waits for you on the Mew screens, and you decide there. Nothing you say
to the shortcut can approve a change.

## 1. Make your shortcut key

1. In Safari, open https://mew-assistant.fly.dev/app/parent and sign in.
2. Open the **Rules** tab. Under **iPhone shortcut**, tap **Make a shortcut key**.
3. Tap **Copy**. Mew shows the key only this once.

Making a new key turns the old one off. **Turn off the key** stops the
shortcut at once. A key lasts one year.

## 2. Build the shortcut

Open the **Shortcuts** app, tap **+**, name it **Mew shortcut**, then add
these actions in order. Search for each action by its name in bold.

1. **Text**: paste your key.
2. **Get Contents of URL**: `https://mew-assistant.fly.dev/voice/sessions/menu`.
   Tap the arrow, add a header named `Authorization` with the value
   `Bearer ` (with a space) followed by the **Text** from step 1.
3. **Choose from List**: choose from **Contents of URL**. Prompt: "Which session?"
4. **Get Dictionary Value**: get the value for **Chosen Item** in **Contents of URL**.
5. **Ask for Input**: input type **Date and Time**. Prompt: "What new time?"
6. **Format Date**: format **Provided Input** as **ISO 8601**, with the time included.
7. **Get Contents of URL**: `https://mew-assistant.fly.dev/voice/requests`.
   Method **POST**, the same `Authorization` header as step 2, and a
   **JSON** request body with four fields:
   - `session_id` (Number): the **Dictionary Value** from step 4
   - `kind` (Text): `move`
   - `new_start` (Text): the **Formatted Date** from step 6
   - `confirmed` (Boolean): **false**
8. **Get Dictionary Value**: get `speak` from the step 7 result.
9. **Choose from Menu**: prompt with that **Dictionary Value**, and two
   options, **Send it** and **Cancel**.
10. Under **Send it**, add **Get Contents of URL** set up exactly like step
    7, but with `confirmed` set to **true**. Then **Get Dictionary Value**
    `message`, and **Speak Text** that value.
11. Under **Cancel**, add **Stop This Shortcut**.

To skip a session instead of moving it, make a copy of the shortcut, use
`cancel` for `kind`, and leave out steps 5 and 6 and the `new_start` field.

## If something goes wrong

- **"This shortcut key isn't valid"**: the key was turned off or replaced.
  Make a new one and paste it into step 1.
- **"That time has already passed"**: pick a time later than now.
- **"Server with specified hostname not found"**: the shortcut still points
  at Mew's old address. Use `https://mew-assistant.fly.dev`.
