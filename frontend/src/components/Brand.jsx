/**
 * @fileoverview The VEYGO logo link shown in the header and footer.
 */

/**
 * @param {{onClick: (function()|undefined)}} props `onClick` is called when
 *     the logo is clicked.
 * @return {!JSX.Element}
 */
export default function Brand({onClick}) {
  return (
    <a
      className="brand"
      href="#chat"
      onClick={(event) => {
        event.preventDefault();
        onClick?.();
      }}
    >
      <svg width="34" height="34" viewBox="0 0 36 36" fill="none">
        <path
          d="M5 9L18 29L31 9"
          stroke="currentColor"
          strokeWidth="2.75"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M12 9L18 19L24 9"
          stroke="#42A9FF"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span>VEYGO</span>
    </a>
  );
}
