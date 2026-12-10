/**
 * @fileoverview Small helpers that turn car data into display text.
 */

/**
 * Formats a number with thousands separators, or an em dash when missing.
 * @param {?number|undefined} value
 * @return {string}
 */
export function formatNumber(value) {
  return value == null ? '—' : new Intl.NumberFormat('en-US').format(value);
}

/**
 * Brand, model and trim, for example "Hyundai Tucson GLS".
 * @param {!Object} car
 * @return {string}
 */
export function carTitle(car) {
  return [car.brand, car.model, car.trim].filter(Boolean).join(' ');
}

/**
 * Brand and model only, for example "Hyundai Tucson".
 * @param {!Object} car
 * @return {string}
 */
export function carName(car) {
  return [car.brand, car.model].filter(Boolean).join(' ');
}

/**
 * Fuel or energy consumption with its unit, or an em dash when unknown.
 * @param {!Object} car
 * @param {string=} fallbackUnit Unit to use when the car has none.
 * @return {string}
 */
export function formatConsumption(car, fallbackUnit) {
  if (car.fuel_consumption == null) {
    return '—';
  }
  const unit =
    car.fuel_consumption_unit ||
    fallbackUnit ||
    (car.is_ev ? 'kWh/100km' : 'L/100km');
  return `${car.fuel_consumption} ${unit}`;
}

/**
 * Whether the car is a used car.
 * @param {!Object} car
 * @return {boolean}
 */
export function isUsed(car) {
  return String(car.condition || '').toLowerCase() === 'used';
}

/**
 * The requirements that have a value, as `[name, value]` pairs.
 * @param {?Object} requirements
 * @return {!Array<!Array<*>>}
 */
export function activeRequirements(requirements) {
  if (!requirements) {
    return [];
  }
  return Object.entries(requirements).filter(
    ([, value]) => value != null && (!Array.isArray(value) || value.length),
  );
}
