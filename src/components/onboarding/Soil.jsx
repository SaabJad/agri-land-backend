import { useState } from 'react';
import SoilQuestionnaire from './SoilQuestionnaire.jsx';

/* Step 5 (s5) — soil & irrigation. Cannot be skipped — soil questionnaire answers are required
   to derive pH/organic matter/soil type for the AI pipeline. Irrigation fields are grouped in a
   compact two-column row to reduce scroll. */
export default function Soil({ active, soil, setSoil, onBack, onSave }) {
  const [err, setErr] = useState('');
  if (!active) return null;

  const set = (key) => (e) => setSoil(prev => ({ ...prev, [key]: e.target.value }));

  function handleSave() {
    // Require all 4 questionnaire fields before saving — without them, pH/OM/soil type are
    // meaningless defaults that would silently give every plot the same starting values.
    if (!soil.color || !soil.texture || !soil.drainage || !soil.compostHistory) {
      setErr('Please answer all four soil questions above before saving.');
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

      <SoilQuestionnaire soil={soil} setSoil={setSoil} />

      {/* Soil type + irrigation side by side */}
      <div className="fr">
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
      </div>

      <div className="fr">
        <div className="fg">
          <label className="flbl">Irrigation Frequency</label>
          <select className="fin" value={soil.irrigationFrequency || ''} onChange={set('irrigationFrequency')}>
            <option value="">Select frequency…</option>
            <option value="daily">Daily</option>
            <option value="every2-3">Every 2–3 days</option>
            <option value="weekly">Weekly</option>
          </select>
        </div>
        <div className="fg">
          <label className="flbl">Nitrogen Level <span className="fg-sub" style={{ fontSize: 10, display: 'inline' }}>(self-assessed)</span></label>
          <select className="fin" value={soil.nitrogenLevel || ''} onChange={e => setSoil(prev => ({ ...prev, fertilization: { ...prev.fertilization, nitrogenLevel: e.target.value } }))}>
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

      <div className="brow">
        <button className="btns" onClick={onBack}><svg className="ic ic-sm"><use href="#i-arrow-left" /></svg> Back</button>
        <button className="btnp" onClick={handleSave}><svg className="ic ic-sm"><use href="#i-check" /></svg> Save Plot</button>
      </div>
    </div>
  );
}
