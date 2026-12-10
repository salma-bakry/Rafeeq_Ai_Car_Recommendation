/**
 * @fileoverview The right-hand column: live preferences and guidance.
 */

import {STATIC_COPY} from '../i18n/staticCopy.js';
import {labels} from '../i18n/translations.js';
import {activeRequirements} from '../utils/format.js';
import Icon from './Icon.jsx';

/**
 * @param {{requirements: ?Object, ar: boolean}} props `requirements` are
 *     the latest requirements returned by the backend.
 * @return {!JSX.Element}
 */
export default function SideRail({requirements, ar}) {
  const t = labels[ar ? 'ar' : 'en'];
  const names = STATIC_COPY[ar ? 'ar' : 'en'].requirements;
  const entries = activeRequirements(requirements);
  return (
    <aside className="side-rail">
      <section className="rail-card preferences">
        <div className="rail-title">
          <div>
            <span className="eyebrow">{t.profile}</span>
            <h2>{t.preferences}</h2>
          </div>
          <Icon name="tune" />
        </div>
        {entries.length ? (
          <div className="profile-list">
            {entries.map(([key, value]) => (
              <div key={key}>
                <span>{ar ? names[key] || key : key.replaceAll('_', ' ')}</span>
                <b>{Array.isArray(value) ? value.join(', ') : String(value)}</b>
              </div>
            ))}
          </div>
        ) : (
          <div className="empty-profile">
            <div className="profile-orbit">
              <Icon name="tune" />
            </div>
            <p>{t.empty}</p>
          </div>
        )}
        <div className="rail-foot">
          <Icon name="sync" /> {t.updated}
        </div>
      </section>
      <section className="rail-card guidance">
        <span className="eyebrow teal">{t.howRail}</span>
        <h3>{t.railTitle}</h3>
        <p>{t.railText}</p>
        <div className="guide-step">
          <span>01</span>
          <b>{t.share}</b>
        </div>
        <div className="guide-step">
          <span>02</span>
          <b>{t.exploreMatches}</b>
        </div>
        <div className="guide-step">
          <span>03</span>
          <b>{t.compareShort}</b>
        </div>
      </section>
      <section className="rail-note">
        <Icon name="verified_user" />
        <span>{t.verified}</span>
      </section>
    </aside>
  );
}
