"""The voice conversation's figure and its notes, run as modules in a browser with stand-ins
for listening and speaking and a clock the test moves: the figure's phase and its words for
a screen reader through a turn; asking aloud for a note in English and Polish, recognised
only as the whole of what was said; a note read as the conversation's speech, paused by a
press, going on from the piece it stopped in or stopping as they say; and the
answer of a turn under way read after the note."""

from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page

from tests.page_modules import ORIGIN
from tests.test_voice_logic import answer_voice, run

NOTE = (
    "The release checklist says what has to be true before version four point two goes out "
    "to the people who use the shop. The export of the price table has to fit on one printed "
    "page, and the footer has to name the new version number. The release notes are read "
    "through once by someone who did not write them, and the docs refresh is finished."
)
NOTES = """
const read = [];
const NOTE = arg;
const notes = {
    held: () => [{ id: 'n1', title: 'Release checklist' }, { id: 'n2', title: 'Docs plan' }],
    open: () => 'n2',
    read: async (id) => {
        read.push(id);
        return id === 'n1'
            ? { id, title: 'Release checklist', text: NOTE }
            : { id, title: 'Docs plan', text: 'Two pages are left.' };
    },
};
"""


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    context = browser.new_context()
    context.route(f"{ORIGIN}/**", answer_voice)
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{ORIGIN}/")
    yield page
    context.close()
    assert errors == []


def test_the_figure_shows_each_phase_of_a_turn_and_says_it_in_words(page: Page) -> None:
    result = run(
        page,
        """
        let release = null;
        const t = talking({ send: (id, text, instruction, sends) => new Promise((resolve) => {
            sends.push({ id, text, instruction });
            release = () => resolve({ delivery: 'delivered', event: { id: 'sent-1' } });
        }) });
        t.talk.start({ id: 'a', name: 'Session a', state: 'idle' });
        const views = [];
        const see = () => {
            const view = talkView(t.talk);
            views.push([view.name, view.phase, view.state, view.press]);
        };
        see();
        t.talk.press();
        see();
        t.listener.partial('Describe');
        see();
        t.listener.phrase('Describe the export');
        t.talk.press();
        see();
        release();
        await settle();
        see();
        t.taken(1, 'Describe the export');
        t.state('working');
        t.answered(1, 'It fits on one page.');
        t.state('idle');
        see();
        t.speaker.finish();
        see();
        t.talk.mute();
        see();
        t.talk.leave();
        return { views, off: talkView(t.talk).state };
        """,
    )

    assert result["views"] == [
        ["Session a", "ready", "Ready for your turn", "Start your turn"],
        ["Session a", "listening", "Listening", "Send your turn"],
        ["Session a", "hearing", "Hearing you", "Send your turn"],
        ["Session a", "sending", "Sending your turn", None],
        ["Session a", "thinking", "The agent is working", "Start your turn"],
        ["Session a", "speaking", "Speaking the answer", "Stop reading"],
        ["Session a", "ready", "Ready for your turn", "Start your turn"],
        ["Session a", "ready", "Muted", "Talk"],
    ]
    assert result["off"] == ""


def test_a_note_is_asked_for_only_as_the_whole_of_what_was_said(page: Page) -> None:
    result = run(
        page,
        """
        const { noteAsked, followUp, chooseNote } = await import('/voice-notes.js');
        const asked = [
            'Read the note.', 'Please read me the note called Release checklist',
            'Read the Release checklist note', 'Can you read the whole note?',
            'Przeczytaj notatkę.', 'Przeczytaj mi notatkę Release checklist na głos',
            'Czy możesz przeczytać notatkę?',
            'I read the note yesterday', 'Read the code and fix it', 'Notatka jest gotowa',
        ].map((text) => noteAsked(text)?.title ?? null);
        const follow = ['Go on.', 'continue', 'Dalej', 'Czytaj dalej.', 'Stop.', 'Wystarczy',
            'Go on with the export', 'Stop the agent now'].map(followUp);
        const held = [{ id: 'n1', title: 'Release checklist' }, { id: 'n2', title: 'Docs plan' },
            { id: 'n3', title: 'Release plan' }];
        const chosen = [
            chooseNote(held, 'n2', ''), chooseNote(held, null, ''),
            chooseNote([held[0]], null, ''), chooseNote(held, null, 'release checklist'),
            chooseNote(held, null, 'checklist'), chooseNote(held, null, 'release'),
            chooseNote(held, null, 'groceries'),
        ].map((note) => note?.id ?? null);
        return { asked, follow, chosen };
        """,
    )

    assert result["asked"] == [
        "",
        "release checklist",
        "release checklist",
        "",
        "",
        "release checklist",
        "",
        None,
        None,
        None,
    ]
    assert result["follow"] == ["on", "on", "on", "on", "stop", "stop", None, None]
    assert result["chosen"] == ["n2", None, "n1", "n1", "n1", None, None]


def test_a_note_read_in_the_conversation_pauses_and_goes_on_or_stops(
    page: Page,
) -> None:
    result = run(
        page,
        NOTES
        + """
        const t = talking();
        t.talk.notes = notes;
        t.talk.start({ id: 'a', name: 'Release notes', state: 'idle' });
        // The note asked for arrives after the next turn was opened: it is read over it.
        t.talk.press();
        t.listener.phrase('Read the Release checklist note.');
        t.talk.press();
        t.talk.press();
        await settle();
        const view = talkView(t.talk);
        const first = [t.talk.phase, t.speaker.current.text, t.reader.subject, view.status,
            view.state];
        t.speaker.current.onEnd(null);
        const second = t.speaker.current.text;
        t.listener.partial('the export of the price');
        const echo = [t.talk.phase, t.speaker.current.stopped];
        t.listener.partial('go');
        const paused = [t.talk.phase, t.speaker.current.stopped, talkView(t.talk).status];
        t.listener.phrase('Go on.');
        const resumed = [t.talk.phase, t.speaker.current.text, t.speaker.utterances.length];
        t.talk.press();
        t.listener.phrase('Stop.');
        t.talk.press();
        const stopped = [t.talk.phase, t.speaker.utterances.length, t.reader.reading, t.talk.held];

        await t.say('Przeczytaj notatkę.');
        const open = [t.reader.subject, t.speaker.current.text];
        await t.say('What is left in the docs?');
        const turn = [t.talk.phase, t.talk.held, t.reader.reading];
        t.taken(1, 'What is left in the docs?');
        t.state('working');
        t.answered(1, 'Two pages.');
        t.state('idle');
        t.speaker.finish();
        await t.say('Read the groceries note');
        await settle();
        return { first, second, echo, paused, resumed, stopped, open, turn, read,
                 sends: t.sends.map((s) => s.text), error: t.talk.error };
        """,
        NOTE,
    )

    pieces = [
        (
            "The release checklist says what has to be true before version four point two goes "
            "out to the people who use the shop."
        ),
        (
            "The export of the price table has to fit on one printed page, and the footer has to "
            "name the new version number."
        ),
    ]
    assert result["first"] == [
        "speaking",
        pieces[0],
        {"note": "n1"},
        "Reading “Release checklist”. Press Space to pause it",
        "Reading the note “Release checklist”",
    ]
    assert result["second"] == pieces[1]
    assert result["echo"] == ["speaking", False]
    assert result["paused"] == ["listening", True, "Paused the note. Say “go on” or “stop”"]
    assert result["resumed"] == ["speaking", pieces[1], 3]
    assert result["stopped"] == ["ready", 3, False, None]
    assert result["open"] == [{"note": "n2"}, "Two pages are left."]
    assert result["turn"] == ["answering", None, False]
    assert result["read"] == ["n1", "n2"]
    assert result["sends"] == ["What is left in the docs?", "Read the groceries note"]
    assert result["error"] is None


def test_the_answer_of_a_turn_under_way_is_read_after_the_note(page: Page) -> None:
    result = run(
        page,
        NOTES
        + """
        const t = talking();
        t.talk.notes = notes;
        t.talk.start({ id: 'a', name: 'Release notes', state: 'idle' });
        await t.say('Co z eksportem?');
        t.taken(1, 'Co z eksportem?');
        t.state('working');
        await t.say('Read the note');
        await settle();
        t.answered(1, 'Eksport gotowy.');
        t.state('idle');
        const during = [t.talk.phase, t.speaker.current.text];
        t.speaker.current.onEnd(null);
        const after = [t.talk.phase, t.speaker.current.text];
        t.speaker.finish();
        return { during, after, end: t.talk.phase, sends: t.sends.map((s) => s.text) };
        """,
        NOTE,
    )

    assert result["during"] == ["speaking", "Two pages are left."]
    assert result["after"] == ["speaking", "Eksport gotowy."]
    assert result["end"] == "ready"
    assert result["sends"] == ["Co z eksportem?"]
