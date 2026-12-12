// Dictation into the message field, for voice-view.js. The browser's own listening puts what
// is heard into the field as it arrives; a voice engine records and, once stopped, adds what
// was said after whatever the field then holds. Stopped with the microphone, the words stay
// there for the person to send or correct; stopped with Send, they are sent once they are in. While it listens, the field's row shows a meter of
// the sound it hears and the time it has listened; stopped while a voice engine still writes
// down what was said, it says so until the words are in.

import { dictated, listeningError } from './voice-model.js';

// The meter's bars, each a share of the level it shows.
const LEVEL = [0.35, 0.6, 0.95, 0.55, 0.8, 0.3, 0.7, 1, 0.45, 0.75];
const NOTHING = 'Nothing was heard. Check the microphone, and the listening language in Settings → Voice.';

export class Dictation {
  // `listener` listens in the language `language()` gives; `later(run, delay)` waits; `node`
  // is the meter and the time, for the field's row; `changed()` learns that dictation ended
  // once the last words were written down.
  constructor({ listener, language, later, changed = () => {} }) {
    this.listener = listener;
    this.language = language;
    this.later = later;
    this.changed = changed;
    this.current = null;
    this.ticket = 0;
    this.node = element('span', 'dictation');
    this.node.hidden = true;
    this.meter = element('span', 'voice-level');
    this.meter.setAttribute('aria-hidden', 'true');
    this.meter.append(...LEVEL.map(() => element('i', '')));
    this.clock = element('b', 'dictation-time', '0:00');
    this.words = element('span', 'dictation-words', 'Listening…');
    this.node.append(this.meter, this.clock, this.words);
  }

  get on() {
    return this.current !== null;
  }

  // Whether what is said is being recorded, to be written down once stopped: the field is
  // then the person's to type in.
  get records() {
    return typeof this.current?.handle?.finish === 'function';
  }

  // Dictate into `box`; `ended(problem)` is told when listening ends by itself, with what
  // went wrong in words, or null.
  start(box, ended) {
    const ticket = ++this.ticket;
    const mine = (run) => (...args) => ticket === this.ticket && run(...args);
    const current = { before: box.value, phrases: [], partial: '', handle: null, ended };
    const fill = () => {
      if (typeof current.handle?.finish === 'function') return;
      box.value = dictated(current.before, current.phrases, current.partial);
      box.dispatchEvent(new Event('input'));
    };
    current.add = () => {
      box.value = dictated(box.value, current.phrases, '');
      box.dispatchEvent(new Event('input'));
    };
    this.current = current;
    this.words.textContent = 'Listening…';
    current.handle = this.listener.start({
      language: this.language(),
      whole: true,
      onPartial: mine((text) => { current.partial = text; fill(); }),
      onPhrase: mine((text) => { current.phrases.push(text); current.partial = ''; fill(); }),
      onLevel: mine((level) => this.drawLevel(level)),
      onEnd: mine((error) => {
        this.current = null;
        this.ticket += 1;
        ended(listeningError(error));
      }),
    });
    current.started = Date.now();
    this.tick(ticket);
    this.drawLevel(0);
  }

  // Stop, and call `send` once the words are in, unless nothing was heard; false when not
  // dictating.
  send(send) {
    if (this.current === null) return false;
    this.current.send = send;
    this.stop(true);
    return true;
  }

  // Stop dictating; false when it was not. With `finish`, a listener that writes recordings
  // down still fills the box with what was said up to now, and dictation ends after it.
  stop(finish = false) {
    if (this.current === null) return false;
    const current = this.current;
    const { handle, add, phrases } = current;
    // Stopped by the person with nothing made out: said, rather than ending in silence.
    const heard = () => phrases.length > 0 || current.partial !== '';
    const unheard = () => !heard() && !handle?.failed;
    if (finish && typeof handle?.finish === 'function') {
      if (this.current.finishing) return false;
      const ticket = this.ticket;
      this.current.finishing = true;
      this.words.textContent = 'Writing down…';
      handle.finish().finally(() => {
        if (ticket !== this.ticket) return;
        if (phrases.length > 0) add();
        this.current = null;
        this.ticket += 1;
        if (unheard()) current.ended(NOTHING);
        this.changed();
        if (heard()) current.send?.();
      });
      return true;
    }
    this.current = null;
    this.ticket += 1;
    handle?.stop();
    if (finish && unheard()) current.ended(NOTHING);
    if (finish && heard()) current.send?.();
    return true;
  }

  // The time dictation has listened, told again each second while it listens.
  tick(ticket) {
    if (ticket !== this.ticket || this.current === null) return;
    const seconds = Math.floor((Date.now() - this.current.started) / 1000);
    this.clock.textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
    this.later(() => this.tick(ticket), 1000);
  }

  // The meter's bars for a sound `level` from 0 (silence, a low ripple) to 1.
  drawLevel(level) {
    const loud = Math.min(1, Math.max(0, level));
    [...this.meter.children].forEach((bar, at) => {
      bar.style.height = `${Math.round(3 + LEVEL[at] * (3 + 10 * loud))}px`;
    });
  }
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}
