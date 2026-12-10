/**
 * @fileoverview The chat session id and the saved messages.
 *
 * Both live in sessionStorage, so a page refresh keeps the conversation
 * but a new browser tab starts a new one.
 */

const SESSION_KEY = 'veygo-session-id';
const MESSAGES_KEY_PREFIX = 'veygo-msgs-';

/**
 * Creates a new random session id.
 * @return {string}
 */
export function createSessionId() {
  return crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`;
}

/**
 * Returns the saved session id, creating and saving one if needed.
 * @return {string}
 */
export function loadSessionId() {
  const id = sessionStorage.getItem(SESSION_KEY) || createSessionId();
  sessionStorage.setItem(SESSION_KEY, id);
  return id;
}

/**
 * Saves a session id as the current one.
 * @param {string} id
 */
export function saveSessionId(id) {
  sessionStorage.setItem(SESSION_KEY, id);
}

/**
 * Loads the saved messages of the current session.
 * @return {?Array<!Object>} The messages, or null if none were saved.
 */
export function loadMessages() {
  try {
    const raw = sessionStorage.getItem(
      MESSAGES_KEY_PREFIX + sessionStorage.getItem(SESSION_KEY),
    );
    const saved = raw && JSON.parse(raw);
    if (Array.isArray(saved) && saved.length) {
      return saved;
    }
  } catch {
    // Unreadable data is treated as "nothing saved".
  }
  return null;
}

/**
 * Saves the messages of a session. Storage errors are ignored.
 * @param {string} sessionId
 * @param {!Array<!Object>} messages
 */
export function saveMessages(sessionId, messages) {
  try {
    sessionStorage.setItem(
      MESSAGES_KEY_PREFIX + sessionId,
      JSON.stringify(messages),
    );
  } catch {
    // Storage may be full or disabled; the chat still works without it.
  }
}
