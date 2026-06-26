import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App.jsx';

import 'leaflet/dist/leaflet.css';
import './styles/variables.css';
import './styles/theme-dark.css';
import './styles/animations.css';
import './styles/layout.css';
import './styles/components.css';
import './styles/screens.css';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
