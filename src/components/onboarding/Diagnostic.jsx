import { useEffect, useRef, useState } from 'react';
import { Preview } from '../../api/api.js';
import { explainStage, fertilizerRecommendation, irrigationAdvice, diseaseRisk } from '../../api/diagnostic.js';
import { useFarmData } from '../../state/FarmDataContext.jsx';
import GreennessSlider from './GreennessSlider.jsx';

const CANOPY_OPTIONS = ['Sparse', 'Average', 'Dense'];

/* Tiny inline canopy illustrations — shows farmers what each option looks like visually
   without requiring them to know agronomic terminology. */
function CanopyIllustration({ type }) {
  if (type === 'Sparse') return (
    <svg width="52" height="38" viewBox="0 0 52 38" fill="none" style={{ marginBottom: 6 }}>
      <rect x="0" y="34" width="52" height="4" rx="2" fill="var(--earth-500)" opacity=".4"/>
      {[8, 26, 44].map(x => (
        <g key={x}>
          <line x1={x} y1="34" x2={x} y2={x === 26 ? 10 : 14} stroke="var(--g-500)" strokeWidth="2" strokeLinecap="round"/>
          <circle cx={x} cy={x === 26 ? 7 : 11} r={x === 26 ? 7 : 6} fill="var(--g-500)" opacity=".35"/>
        </g>
      ))}
    </svg>
  );
  if (type === 'Average') return (
    <svg width="52" height="38" viewBox="0 0 52 38" fill="none" style={{ marginBottom: 6 }}>
      <rect x="0" y="34" width="52" height="4" rx="2" fill="var(--earth-500)" opacity=".4"/>
      {[8, 18, 26, 34, 44].map((x, i) => (
        <g key={x}>
          <line x1={x} y1="34" x2={x} y2={i % 2 === 0 ? 12 : 8} stroke="var(--g-500)" strokeWidth="1.8" strokeLinecap="round"/>
          <circle cx={x} cy={i % 2 === 0 ? 9 : 5} r={i === 2 ? 8 : 6} fill="var(--g-500)" opacity=".5"/>
        </g>
      ))}
    </svg>
  );
  // Dense
  return (
    <svg width="52" height="38" viewBox="0 0 52 38" fill="none" style={{ marginBottom: 6 }}>
      <rect x="0" y="34" width="52" height="4" rx="2" fill="var(--earth-500)" opacity=".4"/>
      {[5,12,19,26,33,40,47].map((x, i) => (
        <g key={x}>
          <line x1={x} y1="34" x2={x} y2={10 - (i % 3) * 2} stroke="var(--g-600)" strokeWidth="1.5" strokeLinecap="round"/>
          <circle cx={x} cy={7 - (i % 3) * 2} r={6} fill="var(--g-500)" opacity=".65"/>
        </g>
      ))}
    </svg>
  );
}

const FIELD_TO_OVERRIDE = {
  ai_temp: 'tempOverrideC', ai_humidity: 'humidityOverridePct',
  ai_rainfall: 'rainfallOverrideMm', ai_solar: 'solarOverrideMjM2', ai_gdd: 'gddOverride',
};

export default function Diagnostic({
  active, plot, plantHeightCategory, setPlantHeightCategory,
  cropGreennessLevel, setCropGreennessLevel, leafCanopyDensity, setLeafCanopyDensity,
  onBack, onContinue, showApiStatus, editingHasData, onSaveChanges,
}) {
  const { lastPreviewRef, previewBaselineRef, setDiagnosedStage } = useFarmData();

  const [autoFields, setAutoFields] = useState({
    ai_temp: '24.5', ai_humidity: '62', ai_rainfall: '2.1', ai_solar: '21.3', ai_gdd: '824',
  });
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  // When editing an existing plot that already has a diagnosed stage, Continue is enabled
  // by default — no need to re-run the diagnostic just to proceed.
  const [canContinue, setCanContinue] = useState(!!editingHasData);

  const loadedForRef = useRef(null);
  const plotKey = `${plot.lat}|${plot.lon}|${plot.plantDate}`;

  useEffect(() => {
    if (!active) return;
    if (loadedForRef.current === plotKey) return;
    loadedForRef.current = plotKey;
    (async () => {
      const lat = parseFloat(plot.lat) || 33.8886;
      const lon = parseFloat(plot.lon) || 35.4955;
      const date = plot.plantDate || new Date().toISOString().split('T')[0];
      try {
        const preview = await Preview.growthStage({
          latitude: lat, longitude: lon, plantingDate: date,
          plantHeightCategory, cropGreennessLevel, leafCanopyDensity,
        });
        lastPreviewRef.current = preview;
        const baseline = {
          ai_temp: preview.weather.tmax, ai_humidity: preview.weather.humidity,
          ai_rainfall: preview.weather.rainfall, ai_solar: preview.weather.solarRadiation,
          ai_gdd: preview.agronomy.cumulativeGdd,
        };
        previewBaselineRef.current = baseline;
        setAutoFields({
          ai_temp: String(baseline.ai_temp), ai_humidity: String(baseline.ai_humidity),
          ai_rainfall: String(baseline.ai_rainfall), ai_solar: String(baseline.ai_solar),
          ai_gdd: String(baseline.ai_gdd),
        });
        if (!preview.dataAvailable) showApiStatus?.('Could not fetch live weather — using estimated defaults', 'pending');
      } catch (e) {
        console.warn('[Preview] failed:', e.message);
        showApiStatus?.('Could not fetch live weather — using defaults', 'pending');
      }
    })();
  }, [active, plotKey, plantHeightCategory, cropGreennessLevel, leafCanopyDensity, showApiStatus, lastPreviewRef, previewBaselineRef]);

  function detectOverrides() {
    const baseline = previewBaselineRef.current;
    if (!baseline) return {};
    const overrides = {};
    Object.entries(FIELD_TO_OVERRIDE).forEach(([inputId, overrideKey]) => {
      const current = parseFloat(autoFields[inputId]);
      const base = baseline[inputId];
      if (!isNaN(current) && Math.abs(current - base) > 0.001) overrides[overrideKey] = current;
    });
    return overrides;
  }

  async function runDiagnostic() {
    setRunning(true);
    try {
      const lat = parseFloat(plot.lat) || 33.8886;
      const lon = parseFloat(plot.lon) || 35.4955;
      const date = plot.plantDate || new Date().toISOString().split('T')[0];
      // Always re-fetch with ALL current parameters — plant height/greenness/density affect
      // confidence even though they don't change the GDD-based stage, and the old cache
      // condition was preventing re-fetches when only these visual inputs changed.
      const overrides = detectOverrides();
      const preview = await Preview.growthStage({
        latitude: lat, longitude: lon, plantingDate: date,
        plantHeightCategory, cropGreennessLevel, leafCanopyDensity,
      });
      lastPreviewRef.current = preview;
      const stageIdx = preview.growth.stageIndex;
      setDiagnosedStage(stageIdx);
      const stageName = preview.growth.stage;
      const modelLabel = preview.growth.model_used === 'ml' ? 'Random Forest' : preview.growth.model_used === 'nasa_gdd' ? 'GDD + Days model' : 'Rule-based estimate';
      setResult({
        stage: stageName,
        conf: `Confidence: ${Math.round(preview.growth.confidence * 100)}% · ${modelLabel}`,
        why: explainStage(preview),
        fert: fertilizerRecommendation(stageIdx),
        irr: irrigationAdvice(preview.agronomy.soilMoisture * 100, preview.weather.humidity),
        dis: diseaseRisk(preview.weather.humidity, preview.weather.rainfall),
      });
      setCanContinue(true);
    } catch (e) {
      console.error('[Diagnostic]', e);
      showApiStatus?.(`Diagnostic failed: ${e.message}`, 'err');
    } finally {
      setRunning(false);
    }
  }

  if (!active) return null;
  const setField = (id) => (e) => setAutoFields(prev => ({ ...prev, [id]: e.target.value }));

  return (
    /* Break out of the constrained onboarding container so the two cards can span the
       full viewport width side by side — the centering trick uses a negative left margin
       to counteract the parent's centered positioning. */
    <div id="s4" style={{ width:'100vw', position:'relative', left:'50%', transform:'translateX(-50%)', padding:'0 32px', boxSizing:'border-box' }}>
      <div style={{ maxWidth:900, margin:'0 auto' }}>
        <h1 className="stitle">AI growth stage diagnostic</h1>
        <p className="ssub">Auto-filled from real weather data for your coordinates — tell us what your plot looks like and our model diagnoses your exact growth stage.</p>
        <div className="sdots"><div className="sd done"></div><div className="sd done"></div><div className="sd done"></div><div className="sd on"></div><div className="sd"></div></div>
      </div>

      {/* Two cards side by side, equal height */}
      <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:20, alignItems:'stretch', maxWidth:1200, margin:'0 auto' }}>

        {/* LEFT — Auto-filled weather */}
        <div className="diag-card" style={{ margin:0 }}>
          <div className="diag-head">
            <div className="diag-ic-wrap"><svg className="ic-lg"><use href="#i-satellite" /></svg></div>
            <div>
              <div className="diag-head-tit">Auto-filled from weather &amp; location</div>
              <div className="diag-head-sub">Pulled live from NASA POWER — edit if your field reading differs</div>
            </div>
          </div>
          <div className="fr">
            <div className="fg"><label className="flbl"><svg className="ic ic-sm"><use href="#i-thermo" /></svg>Temperature<span className="autofill-tag">Auto</span></label><div className="input-suffix"><input className="fin" type="number" value={autoFields.ai_temp} onChange={setField('ai_temp')} step="0.1"/><span className="suf">°C</span></div></div>
            <div className="fg"><label className="flbl"><svg className="ic ic-sm"><use href="#i-droplet" /></svg>Humidity<span className="autofill-tag">Auto</span></label><div className="input-suffix"><input className="fin" type="number" value={autoFields.ai_humidity} onChange={setField('ai_humidity')} step="1"/><span className="suf">%</span></div></div>
          </div>
          <div className="fr">
            <div className="fg"><label className="flbl"><svg className="ic ic-sm"><use href="#i-cloud-rain" /></svg>Rainfall<span className="autofill-tag">Auto</span></label><div className="input-suffix"><input className="fin" type="number" value={autoFields.ai_rainfall} onChange={setField('ai_rainfall')} step="0.1"/><span className="suf">mm</span></div></div>
            <div className="fg"><label className="flbl"><svg className="ic ic-sm"><use href="#i-sun" /></svg>Solar Radiation<span className="autofill-tag">Auto</span></label><div className="input-suffix"><input className="fin" type="number" value={autoFields.ai_solar} onChange={setField('ai_solar')} step="0.1"/><span className="suf">MJ/m²</span></div></div>
          </div>
          <div className="fg"><label className="flbl"><svg className="ic ic-sm"><use href="#i-flame" /></svg>GDD (Growing Degree Days)<span className="autofill-tag">Auto</span></label><input className="fin" type="number" value={autoFields.ai_gdd} onChange={setField('ai_gdd')} step="1"/></div>
        </div>

        {/* RIGHT — Plot appearance (options stacked vertically) */}
        <div className="diag-card" style={{ margin:0 }}>
          <div className="diag-head">
            <div className="diag-ic-wrap" style={{ background:'var(--chip-gold-bg)', color:'var(--chip-gold-fg)' }}><svg className="ic-lg"><use href="#i-ruler" /></svg></div>
            <div>
              <div className="diag-head-tit">Tell us what your plot looks like</div>
              <div className="diag-head-sub">A quick visual description fine-tunes the model's estimate</div>
            </div>
          </div>

          {/* Plant Height — segmented control style (no gaps between buttons) */}
          <div className="fg">
            <label className="flbl"><svg className="ic ic-sm"><use href="#i-ruler" /></svg>Plant Height</label>
            <div style={{ display:'flex', border:'1.5px solid var(--border)', borderRadius:'var(--r-lg)', overflow:'hidden' }}>
              {['Short','Medium','Tall'].map((v, i) => (
                <div key={v}
                  onClick={() => setPlantHeightCategory(v)}
                  tabIndex={0} role="button"
                  style={{
                    flex:1, padding:'11px 8px', textAlign:'center', cursor:'pointer',
                    fontWeight:700, fontSize:13, color: plantHeightCategory===v ? 'var(--g-600)' : 'var(--txt)',
                    background: plantHeightCategory===v ? 'var(--g-50)' : 'var(--bg-elev)',
                    borderRight: i < 2 ? '1px solid var(--border)' : 'none',
                    transition:'all .15s',
                  }}>
                  {v}
                </div>
              ))}
            </div>
          </div>

          {/* Leaf Greenness */}
          <div className="fg">
            <label className="flbl"><svg className="ic ic-sm"><use href="#i-leaf" /></svg>Leaf Greenness</label>
            <GreennessSlider value={cropGreennessLevel} onChange={setCropGreennessLevel} />
          </div>

          {/* Crop Cover — plain card tiles, no green gaps */}
          <div className="fg">
            <label className="flbl">
              <svg className="ic ic-sm"><use href="#i-rows" /></svg>
              Crop Cover
              <span style={{ fontSize:11, fontWeight:400, color:'var(--txt3)', marginLeft:6 }}>How much of the soil is shaded by your plants</span>
            </label>
            <div style={{ display:'grid', gridTemplateColumns:'repeat(3,1fr)', gap:6 }}>
              {CANOPY_OPTIONS.map(v => (
                <div key={v}
                  onClick={() => setLeafCanopyDensity(v)}
                  tabIndex={0} role="button"
                  style={{
                    padding:'10px 6px 8px', borderRadius:'var(--r-md)', cursor:'pointer', textAlign:'center',
                    border: leafCanopyDensity===v ? '2px solid var(--g-500)' : '1.5px solid var(--border)',
                    background: leafCanopyDensity===v ? 'var(--g-50)' : 'var(--bg-elev)',
                    transition:'all .15s',
                  }}>
                  <CanopyIllustration type={v} />
                  <div style={{ fontSize:12, fontWeight:700, color: leafCanopyDensity===v ? 'var(--g-600)' : 'var(--txt)' }}>{v}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Constrained wrapper for run button, results and navigation */}
      <div style={{ maxWidth:900, margin:'0 auto' }}>
        {plot.plantDate && plot.plantDate > new Date().toISOString().split('T')[0] ? (
          <div style={{ padding:'12px 16px', borderRadius:'var(--r-md)', background:'rgba(234,179,8,.1)', border:'1px solid rgba(234,179,8,.3)', color:'var(--gold-400)', fontSize:13, textAlign:'center', marginTop:16 }}>
            ⏳ <strong>Planned planting date</strong> — the growth stage diagnostic can't run until planting starts. Save this plot and come back once you've planted.
          </div>
        ) : (
          <div style={{ display:'flex', justifyContent:'center', marginTop:16 }}>
            <button className="btnp" onClick={runDiagnostic} disabled={running}
              style={{ width:'auto', minWidth:260, padding:'12px 32px' }}>
              {running
                ? (<><svg className="ic"><use href="#i-clock" /></svg> Running model…</>)
                : result
                  ? (<><svg className="ic"><use href="#i-zap" /></svg> Re-run Diagnostic</>)
                  : (<><svg className="ic"><use href="#i-zap" /></svg> Run AI Growth Stage Diagnostic</>)}
            </button>
          </div>
        )}

        {result && (
          <div style={{ marginTop:18 }}>
            <div className="predict-result">
              <div className="predict-stage-label">Predicted Growth Stage</div>
              <div className="predict-stage-val">{result.stage}</div>
              <div className="predict-conf">{result.conf}</div>
            </div>
            <div className="diag-card">
              <div className="diag-head"><div className="diag-ic-wrap"><svg className="ic-lg"><use href="#i-info" /></svg></div><div className="diag-head-tit">Why this stage?</div></div>
              <ul className="why-list">{result.why.map((r, i) => <li key={i}><svg className="ic ic-sm"><use href="#i-check" /></svg>{r}</li>)}</ul>
            </div>
            <div className="report-block"><div className="report-ic" style={{ background:'var(--chip-g-bg)', color:'var(--chip-g-fg)' }}><svg className="ic"><use href="#i-leaf" /></svg></div><div><div className="report-tit">Fertilizer</div><div className="report-txt">{result.fert}</div></div></div>
            <div className="report-block"><div className="report-ic" style={{ background:'var(--chip-sky-bg)', color:'var(--chip-sky-fg)' }}><svg className="ic"><use href="#i-droplet" /></svg></div><div><div className="report-tit">Irrigation</div><div className="report-txt">{result.irr}</div></div></div>
            <div className="report-block"><div className="report-ic" style={{ background:'var(--chip-red-bg)', color:'var(--chip-red-fg)' }}><svg className="ic"><use href="#i-bug" /></svg></div><div><div className="report-tit">Disease Risk</div><div className="report-txt">{result.dis}</div></div></div>
          </div>
        )}

        <div style={{ display:'flex', gap:12, justifyContent:'center', marginTop:16 }}>
          <button className="btns" onClick={onBack} style={{ width:'auto', padding:'12px 24px' }}>
            <svg className="ic ic-sm"><use href="#i-arrow-left" /></svg> Back
          </button>
          {onSaveChanges && (
            <button className="btns" onClick={onSaveChanges} style={{ fontSize:13, fontWeight:700, color:'var(--g-500)', borderColor:'var(--g-500)', whiteSpace:'nowrap', padding:'12px 20px' }}>✓ Update</button>
          )}
          <button className="btnp" onClick={() => onContinue(detectOverrides())} disabled={!canContinue}
            style={{ width:'auto', minWidth:160, padding:'12px 32px' }}>
            Continue <svg className="ic ic-sm"><use href="#i-arrow-right" /></svg>
          </button>
        </div>
      </div>
    </div>
  );
}
