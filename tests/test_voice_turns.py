"""The conversation's turns and its spoken commands, run as modules in a browser with a
stand-in for the speech recognition and a clock the test moves: turns opened and sent by a
press, each command in Polish and English, stop for the agent, going on with a note paused by
a press, a command inside a longer sentence, the tones of the turns, and a note's notice for
the agent, which interrupts neither a turn nor a note being read and is never read aloud."""

from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page

from tests.page_modules import ORIGIN
from tests.test_voice_logic import answer_voice, run
from tests.test_voice_notes import NOTE, NOTES

SEND = ["Koniec przekazu", "Over."]
ADD = ["Dodaj jeszcze.", "add more"]
STOP = ["Zatrzymaj przetwarzanie!", "Stop processing"]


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


def test_it_listens_only_for_a_turn_the_person_opens_and_sends_it_at_the_next_tap(
    page: Page,
) -> None:
    result = run(
        page,
        """
        const t = talking();
        t.talk.start({ id: 'a', name: 'Session a', state: 'idle' });
        const ready = [t.talk.phase, t.listener.starts.length, talkView(t.talk).keys];
        t.talk.press();
        const opened = [t.talk.phase, t.listener.starts.length, talkView(t.talk).keys];
        t.listener.phrase('Opisz eksport,');
        await t.clock.advance(10000);
        t.listener.end(null);
        await t.clock.advance(1000);
        t.listener.phrase('dla strony wydania.');
        const waiting = [t.sends.length, t.listener.starts.length, talkView(t.talk).said];
        const handle = t.listener.current;
        t.talk.press();
        await settle();
        const sent = [t.talk.phase, handle.stopped, t.sends.map((s) => s.text)];
        t.taken(1, 'Opisz eksport, dla strony wydania.');
        t.state('working');
        t.answered(1, 'Gotowe.');
        t.state('idle');
        t.speaker.finish();
        await t.clock.advance(2000);
        const after = [t.talk.phase, t.listener.starts.length];
        t.talk.press();
        t.talk.press();
        return { ready, opened, waiting, sent, after, empty: [t.talk.phase, t.sends.length],
                 tones: t.tones };
        """,
    )

    assert result["ready"] == ["ready", 0, "Tap or Space starts your turn · Esc ends"]
    assert result["opened"] == ["listening", 1, "Tap or Space sends · Esc ends"]
    assert result["waiting"] == [
        0,
        2,
        "“Opisz eksport, dla strony wydania.”",
    ]
    assert result["sent"] == ["answering", True, ["Opisz eksport, dla strony wydania."]]
    assert result["after"] == ["ready", 2]
    assert result["empty"] == ["ready", 1]
    assert result["tones"] == ["listen", "sent", "answer", "listen"]


def test_a_command_said_in_a_turn_acts_at_once_and_is_never_sent(page: Page) -> None:
    result = run(
        page,
        """
        const t = talking();
        t.talk.start({ id: 'a', name: 'Session a', state: 'working' });
        t.talk.press();
        const busy = talkView(t.talk).keys;
        t.listener.phrase('Zatrzymaj przetwarzanie');
        const stopped = [talkView(t.talk).status, t.stops.slice(), t.talk.open];
        t.state('idle');
        t.listener.phrase('Napisz tylko plan.');
        const heard = talkView(t.talk).keys;
        const handle = t.listener.current;
        t.listener.phrase('Koniec przekazu');
        const sending = talkView(t.talk).status;
        await settle();
        return { busy, stopped, heard, sending, sends: t.sends.map((s) => s.text),
                 after: [t.talk.phase, t.talk.open, handle.stopped] };
        """,
    )

    assert result == {
        "busy": "Tap or Space sends · say “Dodaj jeszcze” or “Zatrzymaj” · Esc ends",
        "stopped": [
            (
                "Heard “Zatrzymaj przetwarzanie” · stopping the agent; what you say next is the"
                " new message"
            ),
            ["a"],
            True,
        ],
        "heard": "Tap, Space or “Koniec przekazu” sends · Esc ends",
        "sending": "Heard “Koniec przekazu” · sending your turn",
        "sends": ["Napisz tylko plan."],
        "after": ["answering", False, True],
    }


@pytest.mark.parametrize("said", SEND)
def test_the_command_to_send_sends_the_turn_at_once_without_its_words(
    page: Page, said: str
) -> None:
    result = run(
        page,
        """
        const t = talking();
        t.talk.start({ id: 'a', name: 'Session a', state: 'idle' });
        t.talk.press();
        t.listener.phrase(arg);
        const alone = [talkView(t.talk).status, t.sends.length];
        t.listener.phrase('Opisz eksport dla strony wydania.');
        t.listener.phrase(arg);
        const line = talkView(t.talk).status;
        await settle();
        return { alone, line, sends: t.sends.map((s) => s.text) };
        """,
        said,
    )

    assert result["alone"] == [f"Heard “{said}” · nothing to send", 0]
    assert result["line"] == f"Heard “{said}” · sending your turn"
    assert result["sends"] == ["Opisz eksport dla strony wydania."]


@pytest.mark.parametrize("said", ADD)
def test_the_command_to_add_queues_what_follows_while_the_agent_works(
    page: Page, said: str
) -> None:
    result = run(
        page,
        """
        const t = talking({ send: async (id, text, _instruction, sends) => {
            sends.push(text);
            return { delivery: sends.length > 1 ? 'queued' : 'delivered',
                     event: { id: `sent-${sends.length}` } };
        } });
        t.talk.start({ id: 'a', name: 'Session a', state: 'idle' });
        await t.say('Popraw testy.');
        t.taken(1, 'Popraw testy.');
        t.state('working');
        t.talk.press();
        t.listener.phrase(arg);
        const line = [talkView(t.talk).status, t.sends.length];
        t.listener.phrase('I uruchom je jeszcze raz.');
        t.talk.press();
        await settle();
        return { line, sends: t.sends, after: talkView(t.talk).status, stops: t.stops };
        """,
        said,
    )

    assert result["line"] == [f"Heard “{said}” · what you say next joins the queue", 1]
    assert result["sends"] == ["Popraw testy.", "I uruchom je jeszcze raz."]
    assert result["after"] == "Queued until the agent is free"
    assert result["stops"] == []


@pytest.mark.parametrize("said", STOP)
def test_the_command_to_stop_stops_the_agent_at_once_and_what_follows_is_the_new_message(
    page: Page, said: str
) -> None:
    result = run(
        page,
        """
        const t = talking();
        t.talk.start({ id: 'a', name: 'Session a', state: 'idle' });
        await t.say('Przepisz cały moduł.');
        t.taken(1, 'Przepisz cały moduł.');
        t.state('working');
        t.talk.press();
        t.listener.phrase(arg);
        const at = [t.stops.slice(), t.talk.phase, talkView(t.talk).status];
        t.answered(1, 'Przerwana odpowiedź.');
        t.state('idle');
        t.listener.phrase('Zmień tylko nazwę funkcji.');
        t.talk.press();
        await settle();
        return { at, sends: t.sends.map((s) => s.text), read: t.speaker.utterances.length };
        """,
        said,
    )

    assert result["at"] == [
        ["a"],
        "listening",
        f"Heard “{said}” · stopping the agent; what you say next is the new message",
    ]
    assert result["sends"] == ["Przepisz cały moduł.", "Zmień tylko nazwę funkcji."]
    assert result["read"] == 0


@pytest.mark.parametrize("said", ["Dodaj jeszcze", "Stop processing"])
def test_a_command_while_the_agent_is_idle_does_nothing_and_says_so(page: Page, said: str) -> None:
    result = run(
        page,
        """
        const t = talking();
        t.talk.start({ id: 'a', name: 'Session a', state: 'idle' });
        t.talk.press();
        t.listener.phrase(arg);
        return { line: talkView(t.talk).status, sends: t.sends.length, stops: t.stops };
        """,
        said,
    )

    did = {
        "Dodaj jeszcze": "the agent is not working; what you say next is sent",
        "Stop processing": "nothing to stop",
    }[said]
    assert result == {"line": f"Heard “{said}” · {did}", "sends": 0, "stops": []}


@pytest.mark.parametrize(
    "sentence",
    [
        "Napisz, że koniec przekazu jest o piątej.",
        "Over the weekend the build broke.",
        "Dodaj jeszcze jeden test.",
        "Please stop processing the old logs.",
    ],
)
def test_a_command_inside_a_longer_sentence_is_sent_as_words(page: Page, sentence: str) -> None:
    result = run(
        page,
        """
        const t = talking();
        t.talk.start({ id: 'a', name: 'Session a', state: 'working' });
        t.talk.press();
        t.listener.phrase(arg);
        const early = t.sends.length;
        t.talk.press();
        await settle();
        return { early, sends: t.sends.map((s) => s.text), stops: t.stops };
        """,
        sentence,
    )

    assert result == {"early": 0, "sends": [sentence], "stops": []}


def test_going_on_is_a_command_only_over_a_note_the_voice_or_a_tap_paused(page: Page) -> None:
    result = run(
        page,
        NOTES
        + """
        const t = talking();
        t.talk.notes = notes;
        t.talk.start({ id: 'a', name: 'Release notes', state: 'idle' });
        t.talk.press();
        t.listener.phrase('Dalej');
        t.talk.press();
        await settle();
        const words = t.sends.map((s) => s.text);
        t.taken(1, 'Dalej');
        t.state('working');
        t.answered(1, 'Dobrze.');
        t.state('idle');
        t.speaker.finish();
        t.talk.press();
        t.listener.phrase('Read the Release checklist note.');
        t.talk.press();
        await settle();
        const first = [t.talk.phase, t.speaker.utterances.length];
        t.talk.press();
        const paused = [t.talk.phase, t.talk.open, t.speaker.current.stopped,
            talkView(t.talk).status];
        t.listener.phrase('Dalej.');
        const resumed = [t.talk.phase, t.talk.open, t.speaker.current.text,
            talkView(t.talk).status];
        return { words, first, paused, resumed, sends: t.sends.length };
        """,
        NOTE,
    )

    assert result["words"] == ["Dalej"]
    assert result["first"] == ["speaking", 2]
    assert result["paused"] == ["listening", True, True, "Paused the note. Say “go on” or “stop”"]
    assert result["resumed"] == [
        "speaking",
        False,
        (
            "The release checklist says what has to be true before version four point two goes "
            "out to the people who use the shop."
        ),
        "Reading “Release checklist”. Press Space to pause it",
    ]
    assert result["sends"] == 1


def test_a_notes_notice_for_the_agent_interrupts_nothing_and_is_never_read(page: Page) -> None:
    result = run(
        page,
        NOTES
        + """
        const t = talking();
        t.talk.notes = notes;
        t.talk.start({ id: 'a', name: 'Release notes', state: 'idle' });
        let told = 0;
        const notice = () => t.talk.changed({ session: 'a', event: { id: `k${++told}`,
            kind: 'message', sender: { kind: 'kernel' }, waiting: false,
            text: '[Another client changed the note "Release checklist" (n1).]' } });
        await t.say('Co jest gotowe?');
        notice();
        t.taken(1, 'Co jest gotowe?');
        t.state('working');
        notice();
        const working = [t.talk.phase, t.speaker.utterances.length];
        t.answered(1, 'Eksport jest gotowy.');
        t.state('idle');
        notice();
        const answer = [t.talk.phase, t.speaker.current.text, t.speaker.current.stopped];
        t.speaker.finish();
        await t.say('Read the Release checklist note.');
        await settle();
        const reading = t.speaker.utterances.length;
        notice();
        t.state('working');
        t.state('idle');
        const note = [t.talk.phase, t.talk.reading?.title, t.speaker.current.stopped,
            t.speaker.utterances.length - reading];
        const spoken = t.speaker.utterances.map((u) => u.text);
        return { working, answer, note, notice: spoken.some((text) => text.includes('Another')),
                 sends: t.sends.map((s) => s.text) };
        """,
        NOTE,
    )

    assert result == {
        "working": ["answering", 0],
        "answer": ["speaking", "Eksport jest gotowy.", False],
        "note": ["speaking", "Release checklist", False, 0],
        "notice": False,
        "sends": ["Co jest gotowe?"],
    }
