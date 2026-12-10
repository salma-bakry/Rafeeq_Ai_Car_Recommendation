import react from '@vitejs/plugin-react';
import {defineConfig} from 'vite';

// The dev server runs on http://localhost:5173, one of the origins the
// backend allows in app/config.py (CORS_ORIGINS).
export default defineConfig({
  plugins: [react()],
});
