---
name: mockups
description: Draws realistic, annotated screen mockups from settled requirements and checks each screen against the project's design, optionally as a gallery in a note. Use when the person asks for screen mockups, or for a check of a screen against the design.
---
# Screen mockups and design check

`capture.py` and `plate.html`, named below, are in this skill's folder, beside this file.
Asked for mockups, you make one gallery or one revision of it; publishing anything else or
changing the product needs a request of its own.

## The reference

The project's own design: its design system, patterns and requirements as the repository
states or links them, and the current application. When there is none, say so and use
established user experience practice. Check every screen you show or put in a note against
it, in both themes and at phone and desktop width where the product has them. Report a
deviation with the rule it breaks and the fix. A genuine product decision goes to the person.

## 1. Reconstruct the user's path

Read the conversation, corrections included, and the stories, acceptance criteria,
screenshots and earlier designs it refers to; a later decision replaces an earlier draft. When
the screen, the destination or an interaction that matters is unclear, ask one short question
and go on with the states the evidence settles.

For each state: who acts, what they see before, what they do or what happens, and what they
see after. Keep a working list pairing each state with the requirement or decision behind it.
Draw one frame wherever the screen materially changes, empty, selected, blocked, confirmation
and result states included where the story has them, and note the other branches. Keep one
realistic example record, with the same name, values, counts and history, across all of them.
An unsettled behaviour stays a question, not a frame.

## 2. Build and inspect each state

Build each state as local HTML and CSS in a scratch folder, around the real application's
shell or a screenshot of it, with the product's own type, spacing, controls and patterns. Use
the screen's own language for its text and the conversation's for your explanations. Keep each
state's HTML as its mockup page.

Capture it with `capture.py` (Python Playwright with Chromium) at its intended viewport in CSS
pixels; it writes a lossless PNG at twice the pixel density:

```sh
python3 <this skill's folder>/capture.py state.html screen.png --width 1440 --height 900
```

Look at the pixels, behind menus and dialogs too, and check the state against the reference
above, each distinct screen and interaction alone and then the states together. Fix what
deviates in the source, capture again and check again. A successful render or a description is
not a check.

## 3. The annotated plate

`plate.html` puts the screenshot in the middle under a short title, with numbered red outlines
linked to notes in the margins. Copy it next to the screenshot, replace its sample text and
image, set `--screen-width` to the state's viewport width and each card's `data-box` to its
target's left, top, width and height in percent of the screenshot, the cards of each side in
the order of their targets from the top. Explain only the controls or outcomes that show the
decision, and keep notes off the product's own interface. Then:

```sh
python3 <this skill's folder>/capture.py plate.html plate.png --width 2160 --height 1100 --plate
```

It waits for the plate to be laid out and refuses a screenshot with too few pixels for its
place: capture the screen again at its viewport rather than enlarging it. For a phone, give
both the state and the plate's screen the phone's width. Look at the result at full size: the
smallest labels, the leader lines and any overlap; at normal reading width too, adding a
labelled close-up where a key control is too small.

## 4. The gallery

Only when the person asked for the mockups in a note (`"$QOQPIT_MESSAGES/qoqpit-note"`; `show`
a note before you write it and pass the version you read as `--base`; a refused write means it
changed, so `show` it again and make your change in what it says now; `open <title>` shows it
beside the person's chat, and `point` frames a figure by its `#id` while you talk about it):

- Open with its scope, and a list of contents linking its sections when it has several. Group
  the plates by activity, ordered along the user's path, each group with a line on its
  purpose.
- Each plate a numbered `figure` with a stable, descriptive id, the image as a `data:` PNG with
  useful alt text, sized to the column but kept at full resolution, and a caption saying where
  the person is, what happened and what they can see next. Keep the ids when you revise.
- Publish the images, not the plate's HTML or script. A note holds at most 5,000,000
  characters, base64 included: agree a split of a larger gallery with the person.
- Write only the gallery's part of a note others hold too. Read it back with `show`: the
  images, captions and links as you checked them. Then `open` it and name any decision still
  needed.
