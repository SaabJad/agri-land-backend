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

export default function Crop({ active, crop, setCrop, plantDate, setPlantDate, onBack, onContinue }) {
  if (!active) return null;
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
        <div className="fg"><label className="flbl">Planting Date</label><input className="fin" type="date" id="plantDate" value={plantDate} onChange={e => setPlantDate(e.target.value)} /></div>
      </div>
      <div className="brow">
        <button className="btns" onClick={onBack}><svg className="ic ic-sm"><use href="#i-arrow-left" /></svg> Back</button>
        <button className="btnp" onClick={onContinue}>Continue <svg className="ic ic-sm"><use href="#i-arrow-right" /></svg></button>
      </div>
    </div>
  );
}
