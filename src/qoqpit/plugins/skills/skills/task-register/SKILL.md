---
name: task-register
description: Keeps a task register in a note: an epic's tasks in build order with their verified states and pull requests, and a flow chart of the work under way. Use when the person asks for a task register, or for a list of planned tasks kept in a note.
---
# Task register

Only when the person asks for a task register, or for a list of planned issues or tasks kept
in a note. A list shown in the conversation needs no note. The request covers this register
and its updates within the agreed scope: not a note of the whole conversation, and not
regular checks unless they ask for them. `flow.py`, named below, is in this skill's folder,
beside this file.

## The note

`"$QOQPIT_MESSAGES/qoqpit-note"` keeps it (`--help` says how): `list` the notes this session
holds, `show <id>` one with its content and version, `create <title>` a new one and
`write <id> --base <version>` it, the content from standard input or `--file`. Always `show`
before you write and pass the version you read as `--base`. A refused write means the note
changed meanwhile: `show` it again and make your change in what it says now. `open <title>`
shows it beside the person's chat; while you talk about a part, `point <part>` frames it (an
`#id`, a heading or a short quote) and `clear` takes the frame away.

A note is one HTML page of at most 5,000,000 characters: semantic HTML with inline CSS and
SVG, no scripts, no form fields, nothing loaded from outside. It is already styled and follows
the theme; add CSS only for what the content needs. Classes: `muted`, `card`, `tag` with
`work`, `wait`, `done` or `stop`. Give each section a short, stable `id` so `point` finds it.

## Steps

1. **Find the note and the scope.** `list` the notes and `show` the one this register belongs
   in, if there is one. Take the epics and the repository from the request, the conversation
   and the note; an epic named by link or number narrows a note with several. A plan that
   spans several epics is the scope: group its tasks by their verified epics and list agreed
   work without an epic apart. When there is no note yet, or the note or the scope is still
   unclear, ask one short question naming the likely choices, and wait before you write.
2. **Verify on GitHub.** Read each epic and every page of its sub-issues, finished and
   postponed ones included, with their states, project statuses, linked pull requests and the
   agreed order of building. Keep work from outside the epic only when it belongs to the
   agreed scope. Say in the conversation what you could not verify; never invent a state.
3. **Write the register** by the layout below, a flow chart per epic when work under way is
   asked for, and the questions block.
4. **Check before writing** (below).
5. **Write the same note**, by its id, with the version you read. Keep every part outside this
   register as it is: other sections, other epics and what other holders wrote. On a refused
   write, read it again and apply your change to the version it has now.
6. **Read it back** with `show`, check that your change is there whole, then `open` it for
   the person and name it.

## Scope and order

- Task titles only: GitHub's exact current title, or the proposed title of an issue not yet
  written, with no invented number or link.
- One section per epic, headed `<area> (epic #N)`, in the order the work is to be built, each a
  numbered list in implementation order; the numbers say the order, not the task. Work that
  closes the whole effort goes in a last section, from the actual plan.
- Cover the agreed scope, with unwritten proposals and backlog items, without turning a
  proposal into a commitment.

## Rows

State icon, issue number as a bold link, the title as a link to the same issue, then one `tag`
per pull request (`PR #15`, the whole chip one link); no pull request, no chip. Under a title
only: one sentence with the reason for a blocked or postponed task, and links to its mockups
when it changes a screen, each with the mockup's title as its tooltip. No summaries, history
or routine progress under a row. A withdrawn task stays struck through; a replaced one shows
its successor in its place.

```html
<ol>
  <li id="task-12">
    ICON <a href="ISSUE-URL"><strong>#12</strong></a> <a href="ISSUE-URL">Exact title</a>
    <a class="tag work" href="PR-URL">PR #15</a>
  </li>
</ol>
```

## States

| State | Meaning |
| --- | --- |
| done | Merged into its agreed target branch. Approval or green checks are not enough. |
| planned | Not started, waiting its turn; a proposal without an issue too. |
| in progress | Implementation under way, a draft pull request included. |
| review | Submitted for review, not yet merged. |
| blocked | A blocker or an explicit pause, a dependency included. Says why. |
| later | Postponed on purpose until a named condition. Says which. |

A blocker or pause overrides a stale board state; being in a backlog alone is not a
postponement. Verify a state before marking it; never change GitHub to match the register. Put
a compact legend under the document heading.

The icons, one size, with the state as `aria-label` and `<title>` in the note's language. Each
starts with `<svg width="16" height="16" viewBox="0 0 24 24" role="img" aria-label="STATE"><title>STATE</title>`
and ends with `</svg>`:

- done: `<circle cx="12" cy="12" r="11" fill="#1a7f37"/><path d="m7 12 3.4 3.4 7-7" fill="none" stroke="white" stroke-width="2.6"/>`
- planned: `<circle cx="12" cy="12" r="10" fill="white" stroke="#8c959f" stroke-width="1.8"/><circle cx="12" cy="12" r="2.5" fill="#8c959f"/>`
- in progress: `<circle cx="12" cy="12" r="10" fill="white" stroke="#0969da" stroke-width="1.8"/><path d="m10 7 5 5-5 5" fill="none" stroke="#0969da" stroke-width="2.4"/>`
- review: `<circle cx="12" cy="12" r="10" fill="white" stroke="#1a7f37" stroke-width="1.8"/><path d="m7.5 12 3 3 6-6" fill="none" stroke="#1a7f37" stroke-width="2.4"/>`
- blocked: `<circle cx="12" cy="12" r="10" fill="white" stroke="#cf222e" stroke-width="1.8"/><path d="M9.5 8v8M14.5 8v8" stroke="#cf222e" stroke-width="2.4"/>`
- later: `<circle cx="12" cy="12" r="10" fill="white" stroke="#9a6700" stroke-width="1.8"/><path d="M12 6.5V12l3.8 2.4" fill="none" stroke="#9a6700" stroke-width="2.2"/>`

## Work under way

Only when asked for: a section under the legend, above the lists.

1. Per epic, a flow chart from `flow.py`, never drawn by hand:

   ```sh
   python3 <this skill's folder>/flow.py --repo OWNER/NAME 12:Area 40:Other
   ```

   Its output goes under the section's heading as it is: the shared style, then each epic's
   heading and chart, in the order of the register's sections; keep its message when an epic
   has no task to show. `--lang` sets the chart's language, `--skip N,N` leaves issues out
   (an umbrella task that only carries others), `--remark TEXT` adds a sentence,
   `--block` prints the charts without the shared style, to replace one epic's chart, and
   `--items FILE` takes work without issues (`--help` gives the format). Refresh it at every
   write of the note.
2. Under each chart, each task under way once: a link to its row (`#task-12`), and at most
   three short sentences on where it stands, any blocker and the next step. Replace them at
   each update; the history stays in the issue.
3. One shared block of questions for the person at the end of the section, each open decision
   a direct question of its own, or "none". No announcements or settled decisions there.

## Before each write

Compare the changed parts with this file; neighbouring rows may be in an older form.

- The epics in build order, each section a numbered list of title-only rows with verified
  icons and only the permitted lines under a title.
- Each epic's chart before its tasks under way, made now; each task under way linked once,
  with its short update; one questions block, at the end of the section.
- `details`, `ol`, `ul`, `li` and `section` open and close in equal numbers.
- Nothing outside the register changed; in a note others hold too, tell them first through
  `"$QOQPIT_MESSAGES/qoqpit-message"` before you change a layout you share.

## Keeping it current

Refresh only rows whose evidence changed, with their titles, links, order and icons together,
and keep the rest. When the person asks for regular checks, run
`"$QOQPIT_MESSAGES/qoqpit-message" wake 0,15,30,45 'Check the task register'` rather than a
loop of your own, compare the evidence first, write only on a change, and `wake off` when it
ends.

A register update starts no work, writes no issue and changes no status.
