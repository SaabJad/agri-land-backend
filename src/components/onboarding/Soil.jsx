import SoilQuestionnaire from './SoilQuestionnaire.jsx';

/* Step 5 (s5) — soil & irrigation. Soil pH / organic matter are no longer asked directly — most
   farmers can't state an exact lab value — they're approximated from a short questionnaire
   (see SoilQuestionnaire.jsx) and shown as a labeled estimate. Soil Type is now auto-suggested by
   that same questionnaire but stays editable here in case the farmer knows better. */
export default function Soil({ active, soil, setSoil, onBack, onSave }) {
  if (!active) return null;
  const set = (key) => (e) => setSoil(prev => ({ ...prev, [key]: e.target.value }));
  return (
    <div id="s5">
      <h1 className="stitle">Soil &amp; irrigation</h1>
      <p className="ssub">A few quick questions about your soil — no lab numbers needed, we'll estimate them.</p>
      <div className="sdots"><div className="sd done"></div><div className="sd done"></div><div className="sd done"></div><div className="sd done"></div><div className="sd on"></div></div>
      <SoilQuestionnaire soil={soil} setSoil={setSoil} />
      <div className="fg">
        <label className="flbl">Soil Type <span className="autofill-tag">Suggested</span></label>
        <select className="fin" id="stype" value={soil.stype} onChange={set('stype')}>
          <option>Clay loam</option>
          <option>Sandy loam</option>
          <option>Silty clay</option>
          <option>Loamy sand</option>
        </select>
      </div>
      <div className="fg">
        <label className="flbl">Irrigation Method</label>
        <select className="fin">
          <option>Drip irrigation</option>
          <option>Sprinkler system</option>
          <option>Flood / furrow</option>
          <option>Rain-fed only</option>
        </select>
      </div>
      <div className="fg">
        <label className="flbl">Irrigation Frequency</label>
        <select className="fin">
          <option>Daily</option>
          <option>Every 2–3 days</option>
          <option>Weekly</option>
        </select>
      </div>
      <div className="brow">
        <button className="btns" onClick={onBack}><svg className="ic ic-sm"><use href="#i-arrow-left" /></svg> Back</button>
        <button className="btnp" onClick={onSave}><svg className="ic ic-sm"><use href="#i-check" /></svg> Save Plot</button>
      </div>
    </div>
  );
}
