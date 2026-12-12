// Where the voice conversation's figure sits (voice-orb.js): Docked by the message field,
// Floating where the person moves it, or Full over the window, chosen in the figure's own
// menu. The place is kept for each session in this browser (`qoqpit.voicePlaces`, the 60
// sessions talked to last), the floating figure's spot with it. A narrow window always shows
// the conversation full.

export const PLACES = [['docked', 'Docked'], ['floating', 'Floating'], ['full', 'Full']];
const KEY = 'qoqpit.voicePlaces';
const KEPT = 60;

function readPlaces(storage) {
  try {
    const value = JSON.parse(storage.getItem(KEY) ?? '{}');
    return value !== null && typeof value === 'object' && !Array.isArray(value) ? value : {};
  } catch {
    return {};
  }
}

// What is kept for `session`: `{ place, spot }`, where `spot` is the floating figure's
// top left corner as shares of the chat card's width and height, or null where it was not
// moved; Floating where no place was kept.
export function placeOf(storage, session) {
  const kept = readPlaces(storage)[session] ?? {};
  const place = PLACES.some(([id]) => id === kept.place) ? kept.place : 'floating';
  const { x, y } = kept.spot ?? {};
  const share = (value) => Number.isFinite(value) && value >= 0 && value <= 1;
  return { place, spot: share(x) && share(y) ? { x, y } : null };
}

// Keep `change` ({ place } or { spot }) for `session`, which becomes the one talked
// to last.
export function keepPlace(storage, session, change) {
  const places = readPlaces(storage);
  const kept = { ...placeOf(storage, session), ...change };
  delete places[session];
  const entries = [...Object.entries(places), [session, kept]].slice(-KEPT);
  try {
    storage.setItem(KEY, JSON.stringify(Object.fromEntries(entries)));
  } catch {
    // Storage is full or off: the place holds until the page is left.
  }
}
