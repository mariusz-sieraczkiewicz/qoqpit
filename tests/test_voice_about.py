"""A turn of the conversation about a selected passage, run as modules in a browser with a
stand-in for the speech recognition and a clock the test moves: the passage goes once, as
the quote before the words said; removed, left with the conversation
or followed by an empty turn, it sends nothing; listening starts at once, an answer
being read stops, and the microphone opened or refused is told."""

from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page

from tests.page_modules import ORIGIN
from tests.test_voice_logic import answer_voice, run

PASSAGE = "The table now fits on one page"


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


def test_the_next_turn_carries_the_quote_once_before_the_words_said(page: Page) -> None:
    result = run(
        page,
        """
        const t = talking({ language: 'en-US' });
        t.talk.start({ id: 'a', name: 'Session a', state: 'idle' });
        const before = t.talk.microphone;
        t.talk.about(arg);
        t.listener.opened();
        const waiting = [talkView(t.talk).status, talkView(t.talk).keys];
        t.listener.phrase('Does that include the footer?');
        t.talk.press();
        await settle();
        const after = { quote: t.talk.quote, last: t.talk.last.text };
        t.taken(1, 'x');
        t.state('working');
        t.answered(1, 'Yes, under the table.');
        t.state('idle');
        t.speaker.finish();
        await t.say('Thanks.');
        const sends = t.sends.map((s) => s.text);
        return { before, opened: t.talk.microphone, waiting, after, sends };
        """,
        PASSAGE,
    )

    assert result == {
        "before": False,
        "opened": True,
        "waiting": [
            "Listening… speak about the quote",
            "Tap or Space sends · Esc ends",
        ],
        "after": {"quote": None, "last": "Does that include the footer?"},
        "sends": [f"> {PASSAGE}\n\nDoes that include the footer?", "Thanks."],
    }


def test_it_opens_the_turn_and_an_empty_turn_drops_the_quote(page: Page) -> None:
    result = run(
        page,
        """
        const t = talking();
        t.talk.start({ id: 'a', name: 'Session a', state: 'idle' });
        const ready = [t.talk.phase, t.listener.starts.length];
        t.talk.about(arg, 'the note Build report');
        const opened = [t.talk.phase, t.talk.open, t.listener.starts.length];
        t.talk.press();
        const empty = [t.talk.phase, t.talk.quote, t.sends.length];
        t.talk.about(arg, 'the note Build report');
        t.listener.phrase('Is that the final count?');
        t.talk.press();
        return { ready, opened, empty, sends: t.sends.map((s) => s.text) };
        """,
        PASSAGE,
    )

    assert result == {
        "ready": ["ready", 0],
        "opened": ["listening", True, 1],
        "empty": ["ready", None, 0],
        "sends": [f"From the note Build report:\n> {PASSAGE}\n\nIs that the final count?"],
    }


def test_a_muted_conversation_opens_a_turn_for_a_passage(page: Page) -> None:
    result = run(
        page,
        """
        const t = talking();
        t.talk.start({ id: 'a', name: 'Session a', state: 'idle' });
        t.talk.mute();
        const muted = [t.talk.muted, t.listener.starts.length];
        t.talk.about(arg);
        return { muted, after: [t.talk.muted, t.talk.phase, t.listener.starts.length] };
        """,
        PASSAGE,
    )

    assert result == {"muted": [True, 0], "after": [False, "listening", 1]}


def test_a_quote_removed_or_left_with_the_conversation_sends_nothing(page: Page) -> None:
    result = run(
        page,
        """
        const t = talking();
        t.talk.start({ id: 'a', name: 'Session a', state: 'idle' });
        t.talk.about(arg);
        t.talk.dropQuote();
        t.listener.phrase('Co z tabelą?');
        t.talk.press();
        await settle();
        t.talk.about(arg);
        await t.clock.advance(60000);
        const silent = [t.sends.length, t.talk.quote?.text];
        t.talk.leave();
        const left = t.talk.quote;
        t.talk.about(arg);
        const sends = t.sends.map((s) => s.text);
        return { sends, silent, left, on: t.talk.on, after: t.talk.quote };
        """,
        PASSAGE,
    )

    assert result == {
        "sends": ["Co z tabelą?"],
        "silent": [1, PASSAGE],
        "left": None,
        "on": False,
        "after": None,
    }


def test_it_stops_an_answer_being_read_and_tells_a_refused_microphone(page: Page) -> None:
    result = run(
        page,
        """
        const t = talking();
        t.talk.start({ id: 'a', name: 'Session a', state: 'idle' });
        await t.say('Co jest gotowe?');
        t.taken(1, 'x');
        t.state('working');
        t.answered(1, 'Eksport jest gotowy.');
        t.state('idle');
        const reading = t.talk.phase;
        t.talk.about(arg);
        const hushed = [t.talk.phase, t.speaker.current.stopped];
        t.listener.end('not-allowed');
        const { on, failure, error, quote } = t.talk;
        return { reading, hushed, on, failure, error, quote };
        """,
        PASSAGE,
    )

    assert result == {
        "reading": "speaking",
        "hushed": ["listening", True],
        "on": False,
        "failure": "not-allowed",
        "error": "The microphone is not allowed for this page.",
        "quote": None,
    }
