/**
 * @fileoverview The top bar: logo, page links, language and "New chat".
 */

import {labels} from '../i18n/translations.js';
import Brand from './Brand.jsx';
import Icon from './Icon.jsx';

/**
 * @param {{page: string, ar: boolean, onNavigate: function(string),
 *     onToggleLanguage: function(), onNewChat: function()}} props
 *     `page` is `'home'` or `'chat'`.
 * @return {!JSX.Element}
 */
export default function Header({
  page,
  ar,
  onNavigate,
  onToggleLanguage,
  onNewChat,
}) {
  const t = labels[ar ? 'ar' : 'en'];
  const link = (target, text) => (
    <a
      className={page === target ? 'active' : ''}
      href={`#${target}`}
      onClick={(event) => {
        event.preventDefault();
        onNavigate(target);
      }}
    >
      {text}
    </a>
  );
  return (
    <header className="topbar">
      <div className="nav-inner">
        <Brand
          onClick={() => {
            onNavigate('home');
            window.scrollTo({top: 0, behavior: 'smooth'});
          }}
        />
        <nav>
          {link('home', t.home)}
          {link('chat', t.assistant)}
        </nav>
        <div className="nav-actions">
          <button className="lang-toggle" onClick={onToggleLanguage}>
            {ar ? 'EN' : 'AR'}
          </button>
          <button className="new-chat" onClick={onNewChat}>
            <Icon name="add" />
            <span>{t.newChat}</span>
          </button>
        </div>
      </div>
    </header>
  );
}
