/**
 * @fileoverview Build-time settings of the frontend.
 */

/**
 * Base URL of the backend API. Set VITE_API_URL in frontend/.env to change
 * it; it defaults to the local FastAPI server.
 * @const {string}
 */
export const API_URL = (
  import.meta.env.VITE_API_URL || 'http://localhost:8000'
).replace(/\/$/, '');
