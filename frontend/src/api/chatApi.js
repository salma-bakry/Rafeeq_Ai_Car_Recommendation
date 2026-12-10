/**
 * @fileoverview The only place where the frontend talks to the backend.
 */

import {API_URL} from '../config.js';

/**
 * @typedef {{
 *   reply: string,
 *   cars: !Array<!Object>,
 *   requirements: ?Object,
 *   meta: !Object,
 * }} ChatResponse
 */

/**
 * Sends one chat message to `POST /chat`.
 *
 * The backend keeps the conversation state, keyed by the session id.
 *
 * @param {string} sessionId Identifies the conversation.
 * @param {string} message What the user typed.
 * @return {!Promise<!ChatResponse>} The reply and the recommended cars.
 * @throws {Error} If the request fails or the response has no reply text.
 */
export async function sendChatMessage(sessionId, message) {
  const response = await fetch(`${API_URL}/chat`, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({session_id: sessionId, message}),
  });
  if (!response.ok) {
    throw new Error(`Chat service returned ${response.status}`);
  }
  const data = await response.json();
  if (!data || typeof data.reply !== 'string') {
    throw new Error('The chat response is missing reply text');
  }
  return {
    reply: data.reply,
    cars: Array.isArray(data.cars) ? data.cars : [],
    requirements: data.requirements || null,
    meta: data.meta || {},
  };
}
