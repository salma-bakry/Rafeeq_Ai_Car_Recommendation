/**
 * @fileoverview The bar at the bottom that lists the cars chosen to compare.
 */

import {labels} from '../i18n/translations.js';
import {carName} from '../utils/format.js';
import Icon from './Icon.jsx';

/**
 * @param {{cars: !Array<!Object>, ar: boolean, onClear: function(),
 *     onOpen: function()}} props `cars` are the selected cars (at most
 *     two). The compare button is enabled when two are selected.
 * @return {!JSX.Element}
 */
export default function CompareTray({cars, ar, onClear, onOpen}) {
  const t = labels[ar ? 'ar' : 'en'];
  const ready = cars.length === 2;
  return (
    <div className="compare-tray">
      <div className="tray-copy">
        <Icon name="compare_arrows" />
        <span>
          <b>
            {cars.length} {t.selected}
          </b>
          <small>{cars.map(carName).join(' · ')}</small>
        </span>
      </div>
      <div className="tray-actions">
        <button className="text-button" onClick={onClear}>
          {t.clear}
        </button>
        <button className="button primary" disabled={!ready} onClick={onOpen}>
          {t.compare} {ready ? '(2)' : ''}
          <Icon name="arrow_forward" />
        </button>
      </div>
    </div>
  );
}
