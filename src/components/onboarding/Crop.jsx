/* Step 3 (s3) — crop picker: 8 crop cards + variety + planting date. Only Corn/Maize is enabled —
   it's the only crop the ML pipeline and Unity rendering actually support today; the rest are
   shown but disabled with a "Coming soon" badge rather than removed, so the roadmap is visible. */
const CROPS = [
  { icon: 'i-corn', label: 'Corn / Maize', sci: 'Zea mays', value: 'Corn', enabled: true },
  { icon: 'i-rows', label: 'Wheat', sci: 'Triticum', value: 'Wheat', enabled: false },
  { icon: 'i-leaf', label: 'Tomato', sci: 'Solanum lyco.', value: 'Tomato', enabled: false },
  { icon: 'i-sun', label: 'Sunflower', sci: 'Helianthus', value: 'Sunflower', enabled: false },
  { icon: 'i-leaf', label: 'Potato', sci: 'Solanum tub.', value: 'Potato', enabled: false },
  { icon: 'i-leaf', label: 'Soybean', sci: 'Glycine max', value: 'Soybean', enabled: false },
  { icon: 'i-leaf', label: 'Grape / Vine', sci: 'Vitis vinifera', value: 'Grape', enabled: false },
  { icon: 'i-leaf', label: 'Olive', sci: 'Olea europaea', value: 'Olive', enabled: false },
];

export default function Crop({ active, crop, setCrop, plantDate, setPlantDate, onBack, onContinue, onSaveChanges }) {
  if (!active) return null;
  const today = new Date().toISOString().split('T')[0];
  const isPlanned = plantDate && plantDate > today;
  return (
    <div id="s3">
      <h1 className="stitle">What are you growing?</h1>
      <p className="ssub">Select your primary crop for tailored AI recommendations. Other crops are coming soon.</p>
      <div className="sdots"><div className="sd done"></div><div className="sd done"></div><div className="sd on"></div><div className="sd"></div><div className="sd"></div></div>
      <div className="sgrid" id="cgrid">
        {CROPS.map(c => (
          <div
            key={c.value}
            className={`sc${crop === c.value ? ' on' : ''}${c.enabled ? '' : ' sc-disabled'}`}
            onClick={() => c.enabled && setCrop(c.value)}
            tabIndex={c.enabled ? 0 : -1}
            role="button"
            aria-disabled={!c.enabled}
          >
            {!c.enabled && <span className="badge-soon">Coming soon</span>}
            <svg className="ic sci"><use href={`#${c.icon}`} /></svg>
            <div className="scl">{c.label}</div>
            <div className="scs">{c.sci}</div>
          </div>
        ))}
      </div>
      <div id="copts">
        <div className="fg">
          <label className="flbl">Variety</label>
          <select className="fin">
            <option>Pioneer P0937 (High yield hybrid)</option>
            <option>Dekalb DKC 63-57 (Drought tolerant)</option>
            <option>Local Heritage variety</option>
            <option>Sweet corn</option>
          </select>
        </div>
        <div className="fg">
          <label className="flbl">Planting Date</label>
          <input className="fin" type="date" value={plantDate} onChange={e => setPlantDate(e.target.value)} />
          {isPlanned && (
            <div style={{ marginTop: 8, padding: '8px 12px', borderRadius: 'var(--r-sm)', background: 'rgba(234,179,8,.12)', border: '1px solid rgba(234,179,8,.3)', color: 'var(--gold-400)', fontSize: 12, display: 'flex', gap: 8, alignItems: 'center' }}>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
              <span><strong>Planned planting</strong> — this plot will be tracked as a future plan. Growth stage diagnostics will run once planting starts.</span>
            </div>
          )}
        </div>
      </div>
      <div className="brow" style={{ gap:8 }}>
        <button className="btns" onClick={onBack}><svg className="ic ic-sm"><use href="#i-arrow-left" /></svg> Back</button>
        {onSaveChanges && (
          <button className="btns" onClick={onSaveChanges} style={{ fontSize:13, fontWeight:700, color:'var(--g-500)', borderColor:'var(--g-500)', whiteSpace:'nowrap' }}>✓ Update</button>
        )}
        <button className="btnp" onClick={onContinue} style={{ flex:1 }}>Continue <svg className="ic ic-sm"><use href="#i-arrow-right" /></svg></button>
      </div>
    </div>
  );
}
