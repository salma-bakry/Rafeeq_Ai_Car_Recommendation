/**
 * @fileoverview The page footer.
 */

import {labels} from '../i18n/translations.js';
import Brand from './Brand.jsx';

/**
 * @param {{ar: boolean, onNavigate: function(string)}} props
 * @return {!JSX.Element}
 */
export default function Footer({ar, onNavigate}) {
  const t = labels[ar ? 'ar' : 'en'];
  const go = (target) => {
    onNavigate(target);
    window.scrollTo({top: 0});
  };
  const link = (target, text) => (
    <a
      href={`#${target}`}
      onClick={(event) => {
        event.preventDefault();
        go(target);
      }}
    >
      {text}
    </a>
  );
  return (
    <footer className="site-footer">
      <div className="footer-inner">
        <div className="footer-brand">
          <Brand onClick={() => go('home')} />
          <p>{t.footerTagline}</p>
        </div>
        <div className="footer-col">
          <span className="footer-label">{t.platform}</span>
          {link('home', t.home)}
          {link('chat', t.assistant)}
        </div>
        <div className="footer-meta">
          <span className="mono">{t.footerCities}</span>
          <span>{t.footerCopy}</span>
        </div>
      </div>
    </footer>
  );
}
