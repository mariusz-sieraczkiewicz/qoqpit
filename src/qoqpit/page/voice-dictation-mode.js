// What stopping a dictation does, chosen in the menu that holding the microphone (or a right
// press on it) opens over it: the words wait in the field for the person to send, they are
// sent by themselves, or they are sent and the answer is read aloud. Kept in this browser
// (`qoqpit.dictationMode`).

import { Menu } from './menu.js';

const KEPT = 'qoqpit.dictationMode';
const HOLD = 500;
export const MODES = [
  ['keep', 'Write, I send it', 'The words wait in the field'],
  ['send', 'Send by itself', 'Stopping sends the words'],
  ['read', 'Send and read aloud', 'The answer is read to you'],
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
  const open = () => {
    if (menu.open) return;
    const chosen = dictationMode(storage);
    menu.show({
      anchor: mic,
      label: 'Dictation',
      above: true,
      focus: 'current',
      items: [{ heading: 'Dictation' }, ...MODES.map(([id, label, description]) => ({
        label,
        description,
        current: id === chosen,
        action: () => storage.setItem(KEPT, id),
      }))],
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
