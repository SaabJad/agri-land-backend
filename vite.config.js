import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { VitePWA } from 'vite-plugin-pwa';

// In-memory store for the current farm context — updated via POST /dev/farm-context
// after every successful login, so the Unity WebGL build gets real farm data instead
// of the stale demo farm_structure.json from StreamingAssets.
let farmContext = null;

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['icon-192.png', 'icon-512.png', 'apple-touch-icon.png'],
      manifest: {
        name: 'AgriLand — Smart Farming',
        short_name: 'AgriLand',
        description: 'AI-powered smart farming intelligence',
        theme_color: '#00E676',
        background_color: '#0A0A0A',
        display: 'standalone',
        orientation: 'portrait',
        start_url: '/',
        icons: [
          { src: '/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any maskable' },
        ],
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,ico,png,svg,woff2}'],
        globIgnores: ['**/unity-build/**', '**/new-build/**'],
        maximumFileSizeToCacheInBytes: 5 * 1024 * 1024,
      },
    }),
    {
      name: 'unity-farm-proxy',
      configureServer(server) {
        // Frontend POSTs { farmId, userId } here after login/signup
        server.middlewares.use('/dev/farm-context', (req, res) => {
          if (req.method !== 'POST') { res.writeHead(405); res.end(); return; }
          let body = '';
          req.on('data', chunk => { body += chunk; });
          req.on('end', () => {
            try { farmContext = JSON.parse(body); } catch (_) {}
            res.writeHead(200, { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' });
            res.end('{}');
          });
        });

        // Intercept Unity's request for farm_structure.json and serve real backend data
        server.middlewares.use((req, res, next) => {
          if (!req.url?.includes('farm_structure.json')) return next();
          if (!farmContext?.farmId || !farmContext?.userId) return next(); // serve static file

          const backendUrl = `https://agri-land-backend-production.up.railway.app/api/v1/unity/farms/${farmContext.farmId}/full?user_id=${farmContext.userId}`;
          fetch(backendUrl)
            .then(r => r.ok ? r.json() : null)
            .then(data => {
              if (!data) return next();
              res.writeHead(200, { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' });
              res.end(JSON.stringify(data));
            })
            .catch(() => next());
        });
      }
    }
  ],
  server: {
    open: true,
    headers: {
      // Google OAuth popup uses window.opener to post the auth result back.
      // Vite's default COOP: same-origin blocks that communication entirely.
      // same-origin-allow-popups lets the popup talk back while still isolating
      // cross-origin frames — the right setting for OAuth popup flows.
      'Cross-Origin-Opener-Policy': 'same-origin-allow-popups',
      'Cross-Origin-Embedder-Policy': 'unsafe-none',
    },
  },
});
