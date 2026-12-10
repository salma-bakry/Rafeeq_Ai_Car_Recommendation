/**
 * @fileoverview A Material Symbols icon.
 */

/**
 * @param {{name: string, className: (string|undefined)}} props `name` is
 *     the Material Symbols icon name, for example `directions_car`.
 * @return {!JSX.Element}
 */
export default function Icon({name, className = ''}) {
  return (
    <span
      className={`material-symbols-outlined ${className}`}
      aria-hidden="true"
    >
      {name}
    </span>
  );
}
