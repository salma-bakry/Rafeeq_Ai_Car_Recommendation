/**
 * @fileoverview One message of the conversation, with its car cards.
 */

import {STATIC_COPY} from '../i18n/staticCopy.js';
import {labels} from '../i18n/translations.js';
import {localizedValue} from '../i18n/valueLabels.js';
import {activeRequirements} from '../utils/format.js';
import CarCard from './CarCard.jsx';
import Icon from './Icon.jsx';

/**
 * The small chips that show the requirements the backend understood.
 * @param {{requirements: ?Object, ar: boolean}} props
 * @return {?JSX.Element}
 */
function RequirementChips({requirements, ar}) {
  const entries = activeRequirements(requirements);
  if (!entries.length) {
    return null;
  }
  const names = STATIC_COPY[ar ? 'ar' : 'en'].requirements;
  return (
    <div className="requirement-chips">
      {entries.map(([key, value]) => (
        <span key={key}>
          {ar ? names[key] || key : key.replaceAll('_', ' ')}:{' '}
          {Array.isArray(value)
            ? value.map((item) => localizedValue(item, ar)).join(', ')
            : localizedValue(value, ar)}
        </span>
      ))}
    </div>
  );
}

/**
 * @param {{message: !Object, index: number, ar: boolean,
 *     selectedIds: !Array<number>, onDetails: function(!Object),
 *     onCompare: function(!Object)}} props
 *     `message` is `{role: 'user', text}` or an assistant message with
 *     `reply`, `cars` and `requirements`. `selectedIds` are the car ids in
 *     the comparison tray.
 * @return {!JSX.Element}
 */
export default function ChatMessage({
  message,
  index,
  ar,
  selectedIds,
  onDetails,
  onCompare,
}) {
  const t = labels[ar ? 'ar' : 'en'];

  if (message.role === 'user') {
    return (
      <div className="user-row">
        <div className="user-bubble" dir="auto">
          {message.text}
        </div>
      </div>
    );
  }

  const cars = message.cars || [];
  return (
    <div className="assistant-row">
      <div className="assistant-mark">
        <Icon name="auto_awesome" />
      </div>
      <div className="assistant-content">
        <div className="bot-bubble" dir="auto">
          <div className="reply-text">{message.reply}</div>
        </div>
        <RequirementChips requirements={message.requirements} ar={ar} />
        {cars.length > 0 && (
          <div className="results-block">
            <div className="results-title">
              <div>
                <span className="eyebrow teal">{t.personalized}</span>
                <h3>
                  {cars.length} {t.vehicles}
                </h3>
              </div>
              <span className="result-count">
                {String(cars.length).padStart(2, '0')} {t.matches}
              </span>
            </div>
            <div className="cards-grid">
              {cars.map((car, carIndex) => (
                <CarCard
                  key={`${index}-${car.car_id}`}
                  car={car}
                  index={carIndex}
                  ar={ar}
                  onDetails={onDetails}
                  onCompare={onCompare}
                  selected={selectedIds.includes(car.car_id)}
                />
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
