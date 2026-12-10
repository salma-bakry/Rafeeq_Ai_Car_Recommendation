/**
 * @fileoverview The side panel with every specification of one car.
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

const ROW_NAMES = {
  en: [
    'Price',
    'Year',
    'Condition',
    'Body type',
    'Seats',
    'Transmission',
    'Fuel',
    'Fuel consumption',
    'Engine',
    'Horsepower',
    'Trunk capacity',
    'Airbags',
    'Mileage',
  ],
  ar: [
    'السعر',
    'السنة',
    'الحالة',
    'نوع الهيكل',
    'المقاعد',
    'ناقل الحركة',
    'الوقود',
    'استهلاك الوقود',
    'المحرك',
    'القوة',
    'سعة الصندوق',
    'الوسائد الهوائية',
    'المسافة المقطوعة',
  ],
};

/**
 * Builds the `[name, value]` rows of the details list.
 * @param {!Object} car
 * @param {boolean} ar
 * @return {!Array<!Array<*>>}
 */
function buildRows(car, ar) {
  const names = ROW_NAMES[ar ? 'ar' : 'en'];
  const rows = [
    [names[0], `${formatNumber(car.price_egp)} EGP`],
    [names[1], car.year],
    [names[2], car.condition],
    [names[3], car.body_type],
    [names[4], car.seats],
    [names[5], car.transmission],
    [names[6], car.fuel_type],
    [names[7], formatConsumption(car, 'L/100km')],
    [
      names[8],
      car.engine_cc == null ? '—' : `${formatNumber(car.engine_cc)} cc`,
    ],
    [names[9], car.horsepower == null ? '—' : `${car.horsepower} HP`],
    [
      names[10],
      car.trunk_capacity_l == null
        ? '—'
        : `${formatNumber(car.trunk_capacity_l)} L`,
    ],
    [names[11], car.airbags],
  ];
  if (isUsed(car)) {
    rows.push([names[12], `${formatNumber(car.mileage_km)} km`]);
  }
  return rows;
}

/**
 * @param {{car: !Object, ar: boolean, onClose: function(),
 *     onCompare: function(!Object)}} props
 * @return {!JSX.Element}
 */
export default function CarDetailsPanel({car, ar, onClose, onCompare}) {
  const t = labels[ar ? 'ar' : 'en'];
  return (
    <div
      className="panel-scrim detail-scrim"
      onMouseDown={(event) => event.target === event.currentTarget && onClose()}
    >
      <section
        className="side-panel detail-panel"
        role="dialog"
        aria-modal="true"
        aria-label={`${carTitle(car)} ${t.details}`}
      >
        <header className="panel-head">
          <button className="back-button" onClick={onClose}>
            <Icon name="arrow_back" /> {t.back}
          </button>
          <button
            className="icon-button"
            onClick={onClose}
            aria-label={t.close}
          >
            <Icon name="close" />
          </button>
        </header>
        <div className="panel-content">
          <div className="detail-visual car-visual">
            <div className="visual-grid" />
            <span className="car-placeholder">
              <Icon name="directions_car" />
            </span>
            <CarPhoto
              car={car}
              className="car-photo"
              alt={ar ? `صورة ${carName(car)}` : carName(car)}
            />
            <span className="condition">
              {localizedValue(car.condition, ar)}
            </span>
          </div>
          <div className="eyebrow">
            {car.year} ·{' '}
            {localizedValue(
              car.body_type ||
                car.fuel_type ||
                (ar ? 'السوق المصري' : 'EGYPT MARKET'),
              ar,
            )}
          </div>
          <h1>{carName(car)}</h1>
          <p className="muted">{car.trim || ''}</p>
          <div className="detail-price">
            {formatNumber(car.price_egp)} <small>EGP</small>
          </div>
          <div className="panel-callout">
            <Icon name="auto_awesome" />
            <span>{t.recommended}</span>
          </div>
          <div className="detail-specs">
            {buildRows(car, ar).map(([name, value]) => (
              <div key={name}>
                <span>{name}</span>
                <b>{value == null ? '—' : localizedValue(value, ar)}</b>
              </div>
            ))}
          </div>
          <button
            className="button primary wide"
            onClick={() => onCompare(car)}
          >
            <Icon name="compare_arrows" /> {t.addCompare}
          </button>
          <p className="panel-hint">{t.stays}</p>
        </div>
      </section>
    </div>
  );
}
