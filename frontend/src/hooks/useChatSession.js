/**
 * @fileoverview State and actions of one chat conversation.
 */

import {useEffect, useRef, useState} from 'react';

import {sendChatMessage} from '../api/chatApi.js';
import {STATIC_COPY} from '../i18n/staticCopy.js';
import {
  createSessionId,
  loadMessages,
  loadSessionId,
  saveMessages,
  saveSessionId,
} from '../utils/session.js';

/**
 * Creates the first assistant message of a conversation.
 * @param {string} language `'en'` or `'ar'`.
 * @return {!Object}
 */
function createWelcomeMessage(language) {
  return {
    role: 'assistant',
    reply: STATIC_COPY[language].welcome,
    cars: [],
    requirements: null,
    meta: {},
  };
}

/**
 * Keeps the messages of the conversation and talks to the backend.
 *
 * @param {{language: string, inputRef: !Object,
 *     onLanguageDetected: function(string), onReset: function()}} options
 *     `language` is the page language (`'en'` or `'ar'`), used for error
 *     texts. `inputRef` is the message box to focus after each reply.
 *     `onLanguageDetected` is called with the language of the user's
 *     message as detected by the backend. `onReset` is called when a new
 *     chat starts.
 * @return {{messages: !Array<!Object>, busy: boolean, apiError: string,
 *     send: function(string): boolean, startNewChat: function()}}
 */
export default function useChatSession({
  language,
  inputRef,
  onLanguageDetected,
  onReset,
}) {
  const [sessionId, setSessionId] = useState(loadSessionId);
  const [messages, setMessages] = useState(
    () => loadMessages() || [createWelcomeMessage('en')],
  );
  const [busy, setBusy] = useState(false);
  const [apiError, setApiError] = useState('');
  // The id of the current session, readable inside async callbacks. A reply
  // that arrives after "New chat" belongs to an old session and is ignored.
  const sessionRef = useRef(sessionId);

  useEffect(() => {
    saveMessages(sessionId, messages);
  }, [messages, sessionId]);

  const deliver = async (message) => {
    const sentFrom = sessionId;
    setApiError('');
    setMessages((old) => [...old, {role: 'user', text: message}]);
    setBusy(true);
    try {
      const reply = await sendChatMessage(sentFrom, message);
      if (sessionRef.current !== sentFrom) {
        return;
      }
      const detected = reply.meta.language;
      if (detected === 'ar' || detected === 'en') {
        onLanguageDetected(detected);
      }
      setMessages((old) => [...old, {role: 'assistant', ...reply}]);
    } catch (error) {
      if (sessionRef.current !== sentFrom) {
        return;
      }
      const copy = STATIC_COPY[language];
      setMessages((old) => [
        ...old,
        {
          role: 'assistant',
          reply: copy.networkError,
          cars: [],
          requirements: null,
          meta: {},
        },
      ]);
      setApiError(`${copy.sendError}: ${error.message}`);
    } finally {
      if (sessionRef.current === sentFrom) {
        setBusy(false);
        inputRef.current?.focus();
      }
    }
  };

  /**
   * Sends a message unless it is empty or a reply is still pending.
   * @param {string} text
   * @return {boolean} Whether the message was sent.
   */
  const send = (text) => {
    const message = text.trim();
    if (!message || busy) {
      return false;
    }
    deliver(message);
    return true;
  };

  /** Starts a new conversation with a new session id. */
  const startNewChat = () => {
    const id = createSessionId();
    sessionRef.current = id;
    setBusy(false);
    setSessionId(id);
    saveSessionId(id);
    setMessages([createWelcomeMessage(language)]);
    setApiError('');
    onReset();
  };

  return {messages, busy, apiError, send, startNewChat};
}
