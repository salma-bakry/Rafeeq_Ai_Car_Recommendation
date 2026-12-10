/**
 * @fileoverview The side panel that compares two cars row by row.
 */

import {labels} from '../i18n/translations.js';
import {
  carName,
  formatConsumption,
  formatNumber,
  isUsed,
} from '../utils/format.js';
import CarPhoto from './CarPhoto.jsx';
import Icon from './Icon.jsx';

/**
 * The comparison rows. Each row has an English label, an Arabic label and
 * a function that reads the value from a car.
 * @const {!Array<{en: string, ar: string, read: function(!Object): *}>}
 */
const ROWS = [
  {en: 'Price', ar: 'السعر', read: (c) => `${formatNumber(c.price_egp)} EGP`},
  {en: 'Year', ar: 'السنة', read: (c) => c.year},
  {en: 'Condition', ar: 'الحالة', read: (c) => c.condition},
  {en: 'Body type', ar: 'نوع الهيكل', read: (c) => c.body_type},
  {en: 'Seats', ar: 'المقاعد', read: (c) => c.seats},
  {en: 'Transmission', ar: 'ناقل الحركة', read: (c) => c.transmission},
  {en: 'Fuel type', ar: 'نوع الوقود', read: (c) => c.fuel_type},
  {
    en: 'Fuel / energy economy',
    ar: 'استهلاك الوقود / الطاقة',
    read: (c) => formatConsumption(c),
  },
  {
    en: 'Engine',
    ar: 'المحرك',
    read: (c) =>
      c.engine_cc == null ? '—' : `${formatNumber(c.engine_cc)} cc`,
  },
  {
    en: 'Horsepower',
    ar: 'القوة',
    read: (c) => (c.horsepower == null ? '—' : `${c.horsepower} HP`),
  },
  {
    en: 'Trunk capacity',
    ar: 'سعة الصندوق',
    read: (c) =>
      c.trunk_capacity_l == null
        ? '—'
        : `${formatNumber(c.trunk_capacity_l)} L`,
  },
  {en: 'Airbags', ar: 'الوسائد الهوائية', read: (c) => c.airbags},
  {
    en: 'Mileage',
    ar: 'المسافة المقطوعة',
    read: (c) => (isUsed(c) ? `${formatNumber(c.mileage_km)} km` : '—'),
  },
];

/**
 * @param {{cars: !Array<!Object>, ar: boolean, onClose: function()}} props
 * @return {!JSX.Element}
 */
export default function ComparePanel({cars, ar, onClose}) {
  const t = labels[ar ? 'ar' : 'en'];
  return (
    <div
      className="panel-scrim"
      onMouseDown={(event) => event.target === event.currentTarget && onClose()}
    >
      <section
        className="side-panel compare-panel"
        role="dialog"
        aria-modal="true"
        aria-label={t.compareTitle}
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
          <div className="eyebrow">
            {ar ? 'مقارنة تفصيلية' : 'HEAD-TO-HEAD TELEMETRY'}
          </div>
          <h1>{t.compareTitle}</h1>
          <p className="muted">{t.compareSub}</p>
          <div className="compare-table">
            <div className="compare-row compare-header">
              <b>{t.specification}</b>
              {cars.map((car) => (
                <div key={car.car_id}>
                  <span className="mini-car">
                    <Icon name="directions_car" />
                    <CarPhoto
                      car={car}
                      className="compare-photo"
                      alt={carName(car)}
                    />
                  </span>
                  <b>{carName(car)}</b>
                  <small>{formatNumber(car.price_egp)} EGP</small>
                </div>
              ))}
            </div>
            {ROWS.map((row) => (
              <div className="compare-row" key={row.en}>
                <b>{ar ? row.ar : row.en}</b>
                {cars.map((car) => (
                  <span key={car.car_id}>{row.read(car) ?? '—'}</span>
                ))}
              </div>
            ))}
          </div>
          <div className="panel-callout">
            <Icon name="forum" />
            <span>{t.askCompare}</span>
          </div>
        </div>
      </section>
    </div>
  );
}
