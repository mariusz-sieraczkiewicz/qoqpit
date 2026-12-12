// What stopping a dictation does, chosen in the menu that holding the microphone (or a right
// press on it) opens over it, three rows of an icon and a short name, one above another,
// whose tooltips say more: the words wait in the field for the person to send, they are
// sent by themselves, or they are sent and the answer is read aloud. The chosen one shows as
// a small icon in the microphone's corner. Kept in this browser (`qoqpit.dictationMode`).

import { icon } from './icons.js';
import { Menu } from './menu.js';

const KEPT = 'qoqpit.dictationMode';
const HOLD = 500;
export const MODES = [
  ['keep', 'pen', 'Write only', 'The words wait in the field for you to send'],
  ['send', 'send', 'Send', 'Stopping sends the words'],
  ['read', 'speak', 'Send and read', 'Stopping sends the words, and the answer is read aloud'],
];

export function dictationMode(storage) {
  const kept = storage.getItem(KEPT);
  return MODES.some(([id]) => id === kept) ? kept : 'keep';
}

// Give the microphone `mic` its menu. A press held long enough opens it and does not dictate.
export function dictationModeMenu(mic, storage) {
  const menu = new Menu();
  let timer = null;
  let held = false;
  menu.node.classList.add('dictation-menu');
  const badge = document.createElement('span');
  badge.className = 'mic-mode';
  badge.setAttribute('aria-hidden', 'true');
  mic.append(badge);
  const mark = (id) => {
    badge.replaceChildren(icon(MODES.find(([each]) => each === id)[1]));
    mic.dataset.dictation = id;
  };
  mark(dictationMode(storage));
  const open = () => {
    if (menu.open) return;
    const chosen = dictationMode(storage);
    menu.show({
      anchor: mic,
      label: 'Dictation',
      above: true,
      focus: 'current',
      items: [{ node: choices(chosen, (id) => {
        menu.close(false);
        storage.setItem(KEPT, id);
        mark(id);
      }) }],
    });
  };
  mic.addEventListener('pointerdown', (event) => {
    held = false;
    clearTimeout(timer);
    if (event.button === 0) timer = setTimeout(() => { held = true; open(); }, HOLD);
  });
  for (const name of ['pointerup', 'pointerleave', 'pointercancel']) mic.addEventListener(name, () => clearTimeout(timer));
  mic.addEventListener('contextmenu', (event) => {
    event.preventDefault();
    clearTimeout(timer);
    open();
  });
  // In the capture phase, so that the press that was held reaches no other listener.
  mic.addEventListener('click', (event) => {
    if (held) event.stopImmediatePropagation();
    else menu.close(false);
    held = false;
  }, true);
}

// The three ways, one above another, the chosen one marked.
function choices(chosen, choose) {
  const row = document.createElement('div');
  row.className = 'dictation-choices';
  row.append(...MODES.map(([id, name, short, words]) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'menu-row';
    button.title = words;
    button.setAttribute('role', 'menuitemradio');
    button.setAttribute('aria-checked', String(id === chosen));
    const text = document.createElement('span');
    text.textContent = short;
    button.append(icon(name), text);
    button.addEventListener('click', () => choose(id));
    return button;
  }));
  return row;
}
