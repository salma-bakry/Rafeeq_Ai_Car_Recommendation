/**
 * @fileoverview The landing page: hero, how it works and a chat preview.
 */

import Icon from '../components/Icon.jsx';
import {labels} from '../i18n/translations.js';

// Hero photo lives in public/hero-car.jpg (MG7, background darkened to match the Veygo theme)
const heroImage = `${import.meta.env.BASE_URL}hero-car.jpg`;
const ico = (name) => <Icon name={name} />;

/**
 * @param {{onStart: function(), ar: boolean}} props `onStart` opens the chat
 *     page.
 * @return {!JSX.Element}
 */
export default function HomePage({onStart, ar}) {
  const t = labels[ar ? 'ar' : 'en'];
  return (
    <main className="home-page" dir={ar ? 'rtl' : 'ltr'}>
      {/* HERO */}
      <section className="hp-band hp-hero">
        <div className="hp-glow" aria-hidden="true">
          <div />
        </div>
        <div className="hp-wrap hp-hero-grid">
          <div className="hp-hero-copy">
            <div className="hp-pill">
              <span
                className="hp-dot"
                role="status"
                aria-label="Egypt market"
              />
              <span className="hp-label">{t.homeEyebrow}</span>
            </div>
            <h1 className="hp-display">{t.heroTitle}</h1>
            <p className="hp-body-lg">{t.heroSubtitle}</p>
            <div className="hp-actions">
              <button className="hp-btn hp-btn-primary" onClick={onStart}>
                {ico('auto_awesome')}
                <span>{t.heroCta}</span>
              </button>
              <button className="hp-btn hp-btn-secondary" onClick={onStart}>
                <span>{t.explore}</span>
              </button>
            </div>
          </div>
          <div className="hp-hero-art">
            <div className="hp-hero-frame">
              <img
                src={heroImage}
                onError={(e) => {
                  e.currentTarget.style.visibility = 'hidden';
                }}
                alt={
                  ar
                    ? 'سيارة MG7 خضراء فاخرة في استوديو داكن'
                    : 'Green MG7 luxury sedan in a dark studio'
                }
              />
              <div className="hp-hero-fade" aria-hidden="true" />
            </div>
            <div className="hp-floor-line" aria-hidden="true" />
          </div>
        </div>
      </section>

      {/* INTRO */}
      <section className="hp-band hp-band-low hp-bordered">
        <div className="hp-wrap hp-intro-grid">
          <div className="hp-stack">
            <span className="hp-label hp-teal">{t.built}</span>
            <h2 className="hp-headline">{t.builtTitle}</h2>
            <p className="hp-body-lg hp-prose">{t.builtText}</p>
          </div>
          <div className="hp-stats">
            <div>
              <span>{t.statMarket}</span>
              <b className="c-primary">{ar ? 'مصر' : 'Egypt'}</b>
            </div>
            <div>
              <span>{t.statCurrency}</span>
              <b className="c-secondary">EGP</b>
            </div>
            <div>
              <span>{t.statLanguages}</span>
              <b>EN / AR</b>
            </div>
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section className="hp-band">
        <div className="hp-wrap hp-col">
          <div className="hp-stack hp-narrow">
            <span className="hp-label hp-teal">{t.how}</span>
            <h2 className="hp-headline">{t.howTitle}</h2>
          </div>
          <div className="hp-steps">
            <article className="hp-card">
              <div className="hp-icon">{ico('forum')}</div>
              <header>
                <h3>{t.stepOne}</h3>
                <p className="c-primary">{t.stepOneTag}</p>
              </header>
              <p className="hp-body-md">{t.stepOneText}</p>
            </article>
            <article className="hp-card">
              <div className="hp-icon blue">{ico('neurology')}</div>
              <header>
                <h3>{t.stepTwo}</h3>
                <p className="c-secondary">{t.stepTwoTag}</p>
              </header>
              <p className="hp-body-md">{t.stepTwoText}</p>
            </article>
            <article className="hp-card">
              <div className="hp-icon">{ico('compare_arrows')}</div>
              <header>
                <h3>{t.stepThree}</h3>
                <p className="c-primary">{t.stepThreeTag}</p>
              </header>
              <p className="hp-body-md">{t.stepThreeText}</p>
            </article>
          </div>
        </div>
      </section>

      {/* AI ASSISTANT PROMO */}
      <section className="hp-band hp-band-low hp-bordered">
        <div className="hp-wrap hp-ai-grid">
          <div className="hp-stack">
            <span className="hp-label hp-teal">{t.aiEyebrow}</span>
            <h2 className="hp-headline">{t.aiTitle}</h2>
            <p className="hp-body-lg">{t.aiBody}</p>
            <div className="hp-cta-row">
              <button className="hp-btn hp-btn-primary" onClick={onStart}>
                {ico('auto_awesome')}
                <span>{t.aiCta}</span>
              </button>
            </div>
          </div>
          <div className="hp-chat-preview">
            <div className="hp-chat-head">
              <div className="hp-chat-id">
                <div className="hp-icon sm">{ico('smart_toy')}</div>
                <span>{t.aiName}</span>
              </div>
              <span className="hp-mono-tag">{t.aiBadge}</span>
            </div>
            <div className="hp-chat-body">
              <div className="hp-msg ai" dir="auto">
                <p>{t.aiQuestion}</p>
              </div>
              <div className="hp-msg user" dir="auto">
                <p>{t.aiAnswer}</p>
              </div>
            </div>
            <div className="hp-extracted">
              <span className="hp-label muted">{t.aiExtracted}</span>
              <span className="hp-chip c-primary">
                {ar ? '1,500,000 جنيه' : '1,500,000 EGP'}
              </span>
              <span className="hp-chip">{ar ? '5 مقاعد' : '5 Seats'}</span>
              <span className="hp-chip c-secondary">
                {ar ? 'قيادة داخل المدينة' : 'City Driving'}
              </span>
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}
