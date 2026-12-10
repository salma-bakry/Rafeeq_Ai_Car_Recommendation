/**
 * @fileoverview The chat page: conversation, suggestions, composer and the
 * side rail with the live preferences.
 */

import ChatMessage from '../components/ChatMessage.jsx';
import CompareTray from '../components/CompareTray.jsx';
import Icon from '../components/Icon.jsx';
import SideRail from '../components/SideRail.jsx';
import {STATIC_COPY} from '../i18n/staticCopy.js';
import {labels} from '../i18n/translations.js';

/**
 * @param {{
 *   ar: boolean,
 *   messages: !Array<!Object>,
 *   busy: boolean,
 *   apiError: string,
 *   draft: string,
 *   onDraftChange: function(string),
 *   onSend: function(string=),
 *   inputRef: !Object,
 *   endRef: !Object,
 *   selectedCars: !Array<!Object>,
 *   onShowDetails: function(!Object),
 *   onToggleCompare: function(!Object),
 *   onClearCompare: function(),
 *   onOpenCompare: function(),
 * }} props
 * @return {!JSX.Element}
 */
export default function ChatPage({
  ar,
  messages,
  busy,
  apiError,
  draft,
  onDraftChange,
  onSend,
  inputRef,
  endRef,
  selectedCars,
  onShowDetails,
  onToggleCompare,
  onClearCompare,
  onOpenCompare,
}) {
  const t = labels[ar ? 'ar' : 'en'];
  const copy = STATIC_COPY[ar ? 'ar' : 'en'];

  const latestReply = [...messages]
    .reverse()
    .find((message) => message.role === 'assistant');
  const latestWithRequirements = [...messages]
    .reverse()
    .find((message) => message.role === 'assistant' && message.requirements);
  const shownCars = latestReply?.cars?.length || 0;
  const prompts = shownCars
    ? copy.prompts.refine.slice(0, shownCars >= 2 ? 3 : 2)
    : copy.prompts.start;

  return (
    <main className="main-shell" id="chat">
      <div className="page-heading">
        <div>
          <span className="eyebrow teal">{t.pageEyebrow}</span>
          <h1>{t.pageTitle}</h1>
          <p>{t.pageSub}</p>
        </div>
        <div className="market-tag">
          <Icon name="location_on" /> {ar ? copy.egypt : 'EGYPT'}{' '}
          <span className="tag-line" /> EGP
        </div>
      </div>
      <div className="workspace">
        <section className="chat-shell">
          <div className="chat-header">
            <div className="advisor-mark">
              <Icon name="auto_awesome" />
            </div>
            <div className="advisor-title">
              <h2>{t.advisor}</h2>
              <p>{t.advisorSub}</p>
            </div>
            <span className="online">
              <i />
              {t.online}
            </span>
          </div>
          <div className="chat-stream" aria-live="polite">
            {messages.map((message, index) => (
              <ChatMessage
                key={index}
                message={message}
                index={index}
                ar={ar}
                selectedIds={selectedCars.map((car) => car.car_id)}
                onDetails={onShowDetails}
                onCompare={onToggleCompare}
              />
            ))}
            {busy && (
              <div className="assistant-row">
                <div className="assistant-mark">
                  <Icon name="auto_awesome" />
                </div>
                <div className="typing">
                  <span />
                  <span />
                  <span />
                  <em>{t.typing}</em>
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>
          <div className="suggestions">
            <span className="eyebrow">{t.tryAsking}</span>
            <div className="prompt-list">
              {prompts.map((prompt) => (
                <button
                  key={prompt}
                  disabled={busy}
                  onClick={() => onSend(prompt)}
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
          <form
            className="composer"
            onSubmit={(event) => {
              event.preventDefault();
              onSend();
            }}
          >
            <div className="input-wrap">
              <Icon name="chat_bubble_outline" />
              <input
                ref={inputRef}
                value={draft}
                onChange={(event) => onDraftChange(event.target.value)}
                disabled={busy}
                placeholder={t.placeholder}
                aria-label={t.placeholder}
              />
              <span className="enter-hint">&#8629;</span>
            </div>
            <button
              className="send-button"
              disabled={busy || !draft.trim()}
              aria-label={ar ? copy.send : 'Send message'}
            >
              <Icon name={busy ? 'progress_activity' : 'arrow_upward'} />
            </button>
          </form>
          <div className="composer-note">
            {apiError && <span className="error-note">{apiError}</span>}
            <span>
              <Icon name="lock" /> {t.private}
            </span>
            <span>{t.mistakes}</span>
          </div>
        </section>
        <SideRail requirements={latestWithRequirements?.requirements} ar={ar} />
      </div>
      {selectedCars.length > 0 && (
        <CompareTray
          cars={selectedCars}
          ar={ar}
          onClear={onClearCompare}
          onOpen={onOpenCompare}
        />
      )}
    </main>
  );
}
