/**
 * @fileoverview Entry point: loads the styles and mounts the app.
 */

import {createRoot} from 'react-dom/client';

import App from './App.jsx';
import './styles/style.css';
import './styles/home.css';
import './styles/car-images.css';

createRoot(document.getElementById('root')).render(<App />);
