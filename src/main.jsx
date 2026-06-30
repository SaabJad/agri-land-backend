import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App.jsx';

import 'leaflet/dist/leaflet.css';

// Self-hosted fonts for the new "futuristic agri-tech" design system (replaces the Google
// Fonts <link> in index.html — ships with the bundle instead of an external request, and only
// pulls the weights actually used). Only loaded weights are imported, not the whole family.
import '@fontsource/space-grotesk/500.css';
import '@fontsource/space-grotesk/600.css';
import '@fontsource/space-grotesk/700.css';
import '@fontsource/inter/400.css';
import '@fontsource/inter/500.css';
import '@fontsource/inter/600.css';
import '@fontsource/inter/700.css';

import './styles/variables.css';
import './styles/theme-dark.css';
import './styles/animations.css';
import './styles/layout.css';
import './styles/components.css';
import './styles/screens.css';

// New design system — purely additive (--at- prefixed tokens + .at- prefixed component
// classes), does not touch or override anything in the files above. Imported last so it can
// freely use the cascade if a migrated page ever needs to override an old rule.
import './styles/agritech-tokens.css';
import './styles/agritech-components.css';
import './styles/landing.css';
import './styles/logo.css';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
