/**
 * @fileoverview A car photo with a remote fallback.
 */

import {useEffect, useState} from 'react';

import {carTitle} from '../utils/format.js';

/**
 * Shows the local photo (`car.image_file`, served from `public/car-images`)
 * and falls back to the remote `car.image_url` if the local file fails.
 * Renders nothing when the car has no photo at all.
 *
 * @param {{car: !Object, alt: (string|undefined),
 *     className: (string|undefined)}} props
 * @return {?JSX.Element}
 */
export default function CarPhoto({car, alt, className = ''}) {
  const local = car.image_file
    ? `${import.meta.env.BASE_URL}${car.image_file.replace(/^\/+/, '')}`
    : '';
  const remote = car.image_url || '';
  const [src, setSrc] = useState(local || remote);

  useEffect(() => setSrc(local || remote), [car.car_id, local, remote]);

  const handleError = () =>
    setSrc((current) => (current === local && remote ? remote : ''));

  if (!src) {
    return null;
  }
  return (
    <img
      className={className}
      src={src}
      alt={alt || carTitle(car)}
      loading="lazy"
      onError={handleError}
    />
  );
}
