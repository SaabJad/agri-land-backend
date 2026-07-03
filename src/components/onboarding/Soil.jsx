import { useState } from 'react';
import SoilQuestionnaire from './SoilQuestionnaire.jsx';

/* Step 5 (s5) — soil & irrigation. All fields stacked vertically, content centered. */
export default function Soil({ active, soil, setSoil, onBack, onSave, onDiscard, onSaveChanges, isEditing }) {
  const [err, setErr] = useState('');
  if (!active) return null;

  const set = (key) => (e) => setSoil(prev => ({ ...prev, [key]: e.target.value }));

  function handleSave() {
    // Skip questionnaire validation when editing — answers may not be stored for plots
    // created before this field was introduced, blocking the farmer from saving updates.
    if (!isEditing && (!soil.color || !soil.texture || !soil.drainage || !soil.compostHistory)) {
      setErr('Please answer all four soil questions above before saving.');
      return;
    }
    if (!soil.irrigationMethod) {
      setErr('Please select an Irrigation Method before saving.');
      return;
    }
    if (!soil.irrigationFrequency) {
      setErr('Please select an Irrigation Frequency before saving.');
      return;
    }
    if (!soil?.fertilization?.nitrogenLevel) {
      setErr('Please select a Nitrogen Level before saving.');
      return;
    }
    setErr('');
    onSave();
  }

  return (
    <div id="s5">
      <h1 className="stitle">Soil &amp; irrigation</h1>
      <p className="ssub">A few quick questions about your soil — no lab numbers needed, we'll estimate them.</p>
      <div className="sdots"><div className="sd done"></div><div className="sd done"></div><div className="sd done"></div><div className="sd done"></div><div className="sd on"></div></div>

      {/* Wide centered container — 720px so soil color labels stay on one line */}
      <div style={{ maxWidth: 720, margin: '0 auto' }}>
        <SoilQuestionnaire soil={soil} setSoil={setSoil} />

        {/* 4 dropdowns in a 2×2 grid */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 20px' }}>
          <div className="fg">
            <label className="flbl">Soil Type <span className="autofill-tag">Suggested</span></label>
            <select className="fin" value={soil.stype} onChange={set('stype')}>
              <option>Clay loam</option>
              <option>Sandy loam</option>
              <option>Silty clay</option>
              <option>Loamy sand</option>
            </select>
          </div>
          <div className="fg">
            <label className="flbl">Irrigation Method</label>
            <select className="fin" value={soil.irrigationMethod || ''} onChange={set('irrigationMethod')}>
              <option value="">Select method…</option>
              <option value="drip">Drip irrigation</option>
              <option value="sprinkler">Sprinkler system</option>
              <option value="flood">Flood / furrow</option>
              <option value="rainfed">Rain-fed only</option>
            </select>
          </div>
          <div className="fg">
            <label className="flbl">Last Irrigation Date</label>
            <div style={{ fontSize:11, color:'var(--txt3)', marginBottom:5 }}>Helps predict your next irrigation cycle</div>
            <input className="fin" type="date" max={new Date().toISOString().split('T')[0]}
              value={soil.lastIrrigationDate || ''} onChange={set('lastIrrigationDate')} />
          </div>
          <div className="fg">
            <label className="flbl">Irrigation Frequency</label>
            <div style={{ fontSize:11, color:'var(--txt3)', marginBottom:5 }}>How often you normally irrigate</div>
            <select className="fin" value={soil.irrigationFrequency || ''} onChange={set('irrigationFrequency')}>
              <option value="">Select frequency…</option>
              <option value="daily">Daily</option>
              <option value="every2-3">Every 2–3 days</option>
              <option value="weekly">Weekly</option>
            </select>
          </div>
          <div className="fg">
            <label className="flbl">Nitrogen Level <span style={{ fontSize: 10, color: 'var(--txt3)' }}>(self-assessed)</span></label>
            <select className="fin" value={soil?.fertilization?.nitrogenLevel || ''} onChange={e => setSoil(prev => ({ ...prev, fertilization: { ...prev.fertilization, nitrogenLevel: e.target.value } }))}>
              <option value="">Select level…</option>
              <option value="low">Low — soil looks pale / little growth</option>
              <option value="medium">Medium — typical / uncertain</option>
              <option value="high">High — applied fertilizer recently</option>
            </select>
          </div>
        </div>

        {err && (
          <div style={{ padding: '10px 14px', borderRadius: 'var(--r-sm)', background: 'rgba(239,68,68,.12)', border: '1px solid rgba(239,68,68,.3)', color: 'var(--red-400)', fontSize: 13, marginBottom: 8 }}>
            ⚠ {err}
          </div>
        )}

        <div className="brow" style={{ gap:8 }}>
          <button className="btns" onClick={onBack}><svg className="ic ic-sm"><use href="#i-arrow-left" /></svg> Back</button>
          {onSaveChanges && (
            <button className="btns" onClick={onSaveChanges} style={{ fontSize:13, fontWeight:700, color:'var(--g-500)', borderColor:'var(--g-500)', whiteSpace:'nowrap' }}>✓ Update</button>
          )}
          <button className="btnp" onClick={handleSave} style={{ flex:1 }}><svg className="ic ic-sm"><use href="#i-check" /></svg> Save Plot</button>
        </div>

        {/* Discard — styled as a clear danger action, visually separate from Save */}
        <div style={{ display: 'flex', justifyContent: 'center', marginTop: 20 }}>
          <button
            onClick={onDiscard}
            style={{
              display: 'flex', alignItems: 'center', gap: 7,
              padding: '9px 20px', borderRadius: 'var(--r-lg)',
              border: '1.5px solid rgba(239,68,68,.35)',
              background: 'rgba(239,68,68,.07)',
              color: 'var(--red-400)', fontSize: 13, fontWeight: 600,
              cursor: 'pointer', transition: 'all .15s',
            }}
            onMouseEnter={e => { e.currentTarget.style.background = 'rgba(239,68,68,.15)'; e.currentTarget.style.borderColor = 'rgba(239,68,68,.6)'; }}
            onMouseLeave={e => { e.currentTarget.style.background = 'rgba(239,68,68,.07)'; e.currentTarget.style.borderColor = 'rgba(239,68,68,.35)'; }}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/>
            </svg>
            Discard this plot
          </button>
        </div>
      </div>
    </div>
  );
}
