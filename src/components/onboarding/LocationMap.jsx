import { useEffect, useRef, useState } from 'react';
import { MapContainer, TileLayer, Marker, useMap, useMapEvents } from 'react-leaflet';
import L from 'leaflet';

/* Custom pin icon (reuses the app's own pin glyph) instead of Leaflet's default marker images,
   which break under Vite's asset bundling unless separately configured. */
const pinIcon = L.divIcon({
  className: 'map-pin-icon',
  html: `<svg width="30" height="30" viewBox="0 0 24 24" fill="var(--g-600)" stroke="#fff" stroke-width="1.2">
    <path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3" fill="#fff"/>
  </svg>`,
  iconSize: [30, 30],
  iconAnchor: [15, 28],
});

function ClickToPin({ onPick }) {
  useMapEvents({
    click(e) { onPick(e.latlng); },
  });
  return null;
}

/* Recenters the map whenever lat/lon change from outside (e.g. a search-result pick), without
   fighting the user's own pan/zoom on every render. */
function Recenter({ lat, lon }) {
  const map = useMap();
  const lastRef = useRef(null);
  useEffect(() => {
    const key = `${lat},${lon}`;
    if (lastRef.current === key) return;
    lastRef.current = key;
    if (Number.isFinite(lat) && Number.isFinite(lon)) {
      map.setView([lat, lon], map.getZoom() < 6 ? 13 : map.getZoom());
    }
  }, [lat, lon, map]);
  return null;
}

async function reverseGeocode(lat, lon) {
  const res = await fetch(
    `https://nominatim.openstreetmap.org/reverse?lat=${lat}&lon=${lon}&format=json&zoom=14&addressdetails=1&accept-language=en`,
    { headers: { Accept: 'application/json' } }
  );
  if (!res.ok) throw new Error('Reverse geocoding failed');
  const data = await res.json();
  const a = data.address || {};
  return {
    displayName: data.display_name || '',
    country: a.country || '',
    region: a.state || a.region || a.county || '',
    district: a.city || a.town || a.village || a.county || '',
  };
}

async function searchPlace(query) {
  const res = await fetch(
    `https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(query)}&format=json&limit=5&accept-language=en`,
    { headers: { Accept: 'application/json' } }
  );
  if (!res.ok) throw new Error('Search failed');
  return res.json();
}

/* Map-based location picker for the signup flow: click/drag a pin or search a place name, and the
   resolved lat/lon is reported upward via onPick. Free OpenStreetMap tiles + Nominatim geocoding —
   no API key needed. Nominatim's usage policy caps free use to ~1 req/sec, so search is debounced
   and reverse geocoding only fires once a pin placement settles, not on every drag frame. */
export default function LocationMap({ lat, lon, onPick, onAddressResolved, initialQuery, label = 'Plot Location' }) {
  // Seed from the already-resolved address label (e.g. carried forward from the previous plot) so
  // the box is filled immediately on render, not after a ~1-2s Nominatim round-trip.
  const [query, setQuery] = useState(initialQuery || '');
  const [results, setResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const [address, setAddress] = useState('');
  const debounceRef = useRef(null);

  // Number('') === 0 (not NaN!) — with the empty-string default this component starts with,
  // Number() alone would make hasPosition true and the map would silently center on [0,0] (the
  // Gulf of Guinea, deeply zoomed in) before the farmer ever picks anything, looking broken.
  // parseFloat('') is correctly NaN, which is what we actually want here.
  const numLat = lat === '' || lat == null ? NaN : parseFloat(lat);
  const numLon = lon === '' || lon == null ? NaN : parseFloat(lon);
  const hasPosition = Number.isFinite(numLat) && Number.isFinite(numLon);
  const center = hasPosition ? [numLat, numLon] : [33.8886, 35.4955]; // Lebanon, only as a map fallback view

  useEffect(() => {
    if (!hasPosition) return;
    let cancelled = false;
    reverseGeocode(numLat, numLon)
      .then(result => {
        if (cancelled) return;
        setAddress(result.displayName);
        // Show the resolved place directly in the search box (not just as a caption below the
        // map) — this is what makes a carried-forward or just-picked location visibly "filled
        // in" rather than looking like an empty, unanswered field.
        setQuery(result.displayName);
        onAddressResolved?.(result);
      })
      .catch(() => { if (!cancelled) setAddress(''); });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [numLat?.toFixed(4), numLon?.toFixed(4)]);

  function handleSearchChange(e) {
    const q = e.target.value;
    setQuery(q);
    clearTimeout(debounceRef.current);
    if (q.trim().length < 3) { setResults([]); return; }
    debounceRef.current = setTimeout(async () => {
      setSearching(true);
      try {
        const found = await searchPlace(q);
        setResults(found);
      } catch (_) {
        setResults([]);
      } finally {
        setSearching(false);
      }
    }, 500);
  }

  function pickResult(r) {
    const newLat = parseFloat(r.lat);
    const newLon = parseFloat(r.lon);
    onPick({ lat: newLat, lng: newLon });
    setAddress(r.display_name);
    // Show what was actually picked instead of clearing the box — clearing it after a selection
    // is exactly why this looked like "choosing it does nothing."
    setQuery(r.display_name);
    setResults([]);
  }

  return (
    <div className="fg">
      <label className="flbl">{label}</label>
      <div style={{ position: 'relative', marginBottom: 8 }}>
        <input
          className="fin"
          type="text"
          placeholder="Search for a place (village, town, region)…"
          value={query}
          onChange={handleSearchChange}
        />
        {results.length > 0 && (
          <div style={{
            position: 'absolute', top: '100%', left: 0, right: 0, zIndex: 5000,
            background: 'var(--bg-elev)', border: '1px solid var(--border)',
            borderRadius: 'var(--r-sm)', marginTop: 4, boxShadow: 'var(--sh-3)',
            maxHeight: 200, overflowY: 'auto', pointerEvents: 'auto',
          }}>
            {results.map((r, i) => (
              <div
                key={i}
                // Selecting on mousedown (not click) so this fires before the input's blur event
                // can race with it — the previous onClick+preventDefault-on-mousedown combo still
                // left a window where the dropdown could unmount before the click registered.
                onMouseDown={(e) => { e.preventDefault(); pickResult(r); }}
                style={{ padding: '9px 12px', fontSize: 12.5, cursor: 'pointer', color: 'var(--txt2)', borderBottom: i < results.length - 1 ? '1px solid var(--border)' : 'none' }}
              >
                {r.display_name}
              </div>
            ))}
          </div>
        )}
        {searching && <div style={{ fontSize: 11, color: 'var(--txt3)', marginTop: 4 }}>Searching…</div>}
      </div>

      <div style={{ height: 260, borderRadius: 'var(--r-md)', overflow: 'hidden', border: '1px solid var(--border)' }}>
        <MapContainer center={center} zoom={hasPosition ? 13 : 7} style={{ height: '100%', width: '100%' }}>
          <TileLayer
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          />
          <ClickToPin onPick={onPick} />
          <Recenter lat={numLat} lon={numLon} />
          {hasPosition && (
            <Marker
              position={center}
              icon={pinIcon}
              draggable
              eventHandlers={{ dragend: (e) => onPick(e.target.getLatLng()) }}
            />
          )}
        </MapContainer>
      </div>
      <p className="fg-sub">
        {hasPosition
          ? <>📍 {address || `${numLat.toFixed(4)}, ${numLon.toFixed(4)}`}</>
          : 'Click the map, drag the pin, or search above to set your plot\'s location.'}
      </p>
    </div>
  );
}
