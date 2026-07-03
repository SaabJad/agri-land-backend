import LocationMap from './LocationMap.jsx';

/* Step 2 (s2) — plot location: name + map-picked lat/lon + width/height. Terrain removed (was
   never sent to the backend). Lat/lon are no longer typed manually — most farmers don't know their
   exact coordinates — they're filled dynamically from wherever the farmer pins/searches on the map. */
export default function Location({ active, plot, setPlot, onBack, onContinue, backLabel, onSaveChanges }) {
  if (!active) return null;
  const set = (key) => (e) => setPlot(prev => ({ ...prev, [key]: e.target.value }));
  const setLatLng = ({ lat, lng }) => setPlot(prev => ({ ...prev, lat, lon: lng }));
  const setAddress = (addr) => setPlot(prev => ({ ...prev, country: addr.country, region: addr.region, district: addr.district, addressLabel: addr.displayName }));

  // Require a real pick before continuing — otherwise downstream code falls back to a hardcoded
  // placeholder coordinate, which silently looks like a real (and misleading) location choice.
  // For a 2nd+ plot this is already true on arrival - the map comes in pre-pinned at the previous
  // plot's location (see Onboarding.jsx's defaultPlotFields/addAnotherPlot), since every plot
  // added in one session is on the same farm. No banner needed for that - the pre-filled map and
  // already-enabled Continue button already make it obvious; still fully editable if this plot is
  // genuinely elsewhere.
  const hasLocation = plot.lat !== '' && plot.lat != null && plot.lon !== '' && plot.lon != null;

  return (
    <div id="s2">
      <h1 className="stitle">Your plot location</h1>
      <p className="ssub">We use this to pull NASA climate &amp; soil data for your exact location.</p>
      <div className="sdots"><div className="sd done"></div><div className="sd on"></div><div className="sd"></div><div className="sd"></div><div className="sd"></div></div>
      <div className="fg"><label className="flbl">Plot Name</label><input className="fin" id="pln" type="text" value={plot.pln} onChange={set('pln')} /></div>
      <LocationMap lat={plot.lat} lon={plot.lon} onPick={setLatLng} onAddressResolved={setAddress}
        initialQuery={plot.addressLabel || [plot.district, plot.region, plot.country].filter(Boolean).join(', ')} />
      <div className="fr">
        <div className="fg"><label className="flbl">Width (m)</label><input className="fin" id="pw" type="number" value={plot.pw} onChange={set('pw')} /></div>
        <div className="fg"><label className="flbl">Height (m)</label><input className="fin" id="ph" type="number" value={plot.ph} onChange={set('ph')} /></div>
      </div>
      <div className="brow" style={{ gap: 8 }}>
        <button className="btns" onClick={onBack}
          style={backLabel ? { flex:'0 0 auto', padding:'10px 18px', fontWeight:700, fontSize:13, whiteSpace:'nowrap' } : {}}>
          <svg className="ic ic-sm"><use href="#i-arrow-left" /></svg> {backLabel || 'Back'}
        </button>
        {onSaveChanges && (
          <button className="btns" onClick={onSaveChanges}
            style={{ flex:'0 0 auto', padding:'10px 18px', fontSize:13, fontWeight:700, color:'var(--g-500)', borderColor:'var(--g-500)', whiteSpace:'nowrap' }}>
            ✓ Update
          </button>
        )}
        <button className="btnp" onClick={onContinue} disabled={!hasLocation}
          style={{ flex:1, padding:'10px 20px' }}
          title={hasLocation ? '' : 'Pick a location on the map first'}>
          Continue <svg className="ic ic-sm"><use href="#i-arrow-right" /></svg>
        </button>
      </div>
    </div>
  );
}
