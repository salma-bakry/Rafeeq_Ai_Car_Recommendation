/**
 * @fileoverview One recommended car in the results grid.
 */

import {labels} from '../i18n/translations.js';
import {localizedValue} from '../i18n/valueLabels.js';
import {
  carName,
  carTitle,
  formatConsumption,
  formatNumber,
  isUsed,
} from '../utils/format.js';
import CarPhoto from './CarPhoto.jsx';
import Icon from './Icon.jsx';

/**
 * Builds the `[icon, label, value]` rows of the card's spec grid.
 * @param {!Object} car
 * @param {boolean} ar Whether the page is in Arabic.
 * @return {!Array<!Array<*>>}
 */
function buildSpecs(car, ar) {
  const trunk =
    car.trunk_capacity_l == null
      ? null
      : `${formatNumber(car.trunk_capacity_l)} L`;
  const power = car.horsepower == null ? null : `${car.horsepower} HP`;
  return [
    ['event_seat', ar ? 'المقاعد' : 'SEATS', car.seats],
    ['settings', ar ? 'ناقل الحركة' : 'TRANSMISSION', car.transmission],
    ['local_gas_station', ar ? 'الوقود' : 'FUEL', car.fuel_type],
    ['luggage', ar ? 'الصندوق' : 'TRUNK', trunk],
    ['air', ar ? 'الوسائد الهوائية' : 'AIRBAGS', car.airbags],
    ['speed', ar ? 'القوة' : 'POWER', power],
    ['eco', ar ? 'استهلاك الطاقة' : 'EFFICIENCY', formatConsumption(car)],
  ];
}

/**
 * @param {{car: !Object, index: number, selected: boolean, ar: boolean,
 *     onDetails: function(!Object), onCompare: function(!Object)}} props
 *     `index` is the zero-based rank; `selected` tells whether the car is
 *     in the comparison tray.
 * @return {!JSX.Element}
 */
export default function CarCard({
  car,
  index,
  selected,
  ar,
  onDetails,
  onCompare,
}) {
  const t = labels[ar ? 'ar' : 'en'];
  const used = isUsed(car);
  const overBudgetHint = ar
    ? 'السماح بترشيح سيارات يزيد سعرها حتى ١٠٪ عن الميزانية'
    : 'Included because recommendations may be up to 10% above your budget';

  return (
    <article className="car-card">
      <div className="car-visual">
        <div className="visual-grid" />
        <span className="car-placeholder">
          <Icon name="directions_car" />
        </span>
        <CarPhoto
          car={car}
          className="car-photo"
          alt={ar ? `صورة ${carName(car)}` : carName(car)}
        />
        <span className="rank">{String(index + 1).padStart(2, '0')}</span>
        <span className={`condition ${used ? 'used' : ''}`}>
          {localizedValue(car.condition, ar) || '—'}
        </span>
      </div>
      <div className="car-body">
        <div className="car-heading">
          <div>
            <div className="eyebrow">
              {car.year || '—'} ·{' '}
              {car.body_type ||
                car.fuel_type ||
                (ar ? 'السوق المصري' : 'EGYPT MARKET')}
            </div>
            <h3>{carTitle(car)}</h3>
          </div>
          {car.over_budget_pct > 0 && (
            <span className="over-budget" title={overBudgetHint}>
              +{Number(car.over_budget_pct).toFixed(1)}%
            </span>
          )}
        </div>
        <div className="price">
          {formatNumber(car.price_egp)} <small>{ar ? 'جنيه' : 'EGP'}</small>
        </div>
        <div className="spec-grid">
          {buildSpecs(car, ar).map(([icon, label, value]) => (
            <div className="spec" key={label}>
              <Icon name={icon} />
              <div>
                <span>{label}</span>
                <b>{value == null ? '—' : localizedValue(value, ar)}</b>
              </div>
            </div>
          ))}
          {used && (
            <div className="spec">
              <Icon name="distance" />
              <div>
                <span>{ar ? 'المسافة' : 'MILEAGE'}</span>
                <b>
                  {formatNumber(car.mileage_km)} {ar ? 'كم' : 'km'}
                </b>
              </div>
            </div>
          )}
          {car.engine_cc != null && (
            <div className="spec">
              <Icon name="engineering" />
              <div>
                <span>{ar ? 'المحرك' : 'ENGINE'}</span>
                <b>{formatNumber(car.engine_cc)} cc</b>
              </div>
            </div>
          )}
        </div>
        <div className="card-actions">
          <button className="button primary" onClick={() => onDetails(car)}>
            {t.view}
            <Icon name="arrow_forward" />
          </button>
          <button
            className={`button outline ${selected ? 'chosen' : ''}`}
            onClick={() => onCompare(car)}
          >
            <Icon name={selected ? 'check' : 'compare_arrows'} />
            {t.compare}
          </button>
        </div>
      </div>
    </article>
  );
}
