import { useEffect, useRef, useState } from 'react';
import { Preview } from '../../api/api.js';
import { explainStage, fertilizerRecommendation, irrigationAdvice, diseaseRisk } from '../../api/diagnostic.js';
import { useFarmData } from '../../state/FarmDataContext.jsx';
import GreennessSlider from './GreennessSlider.jsx';

const CANOPY_OPTIONS = [
  { value: 'Sparse', icon: 'i-canopy-sparse' },
  { value: 'Average', icon: 'i-canopy-average' },
  { value: 'Dense', icon: 'i-canopy-dense' },
];

/* Step 4 (s4) — AI growth-stage diagnostic. Ports diagnostic.js's runDiagnostic() and
   onboarding.js's loadAutoFields()/detectOverrides() logic verbatim. Auto-filled weather fields
   are real NASA POWER data fetched via Preview.growthStage on entering this step; the farmer can
   edit them, and any edited field becomes an "override" sent later in toUnityPlotPayload(). */

const FIELD_TO_OVERRIDE = {
  ai_temp: 'tempOverrideC',
  ai_humidity: 'humidityOverridePct',
  ai_rainfall: 'rainfallOverrideMm',
  ai_solar: 'solarOverrideMjM2',
  ai_gdd: 'gddOverride',
};

export default function Diagnostic({
  active, plot, plantHeightCategory, setPlantHeightCategory,
  cropGreennessLevel, setCropGreennessLevel, leafCanopyDensity, setLeafCanopyDensity,
  onBack, onContinue, showApiStatus,
}) {
  const { lastPreviewRef, previewBaselineRef, setDiagnosedStage } = useFarmData();

  const [autoFields, setAutoFields] = useState({
    ai_temp: '24.5', ai_humidity: '62', ai_rainfall: '2.1', ai_solar: '21.3', ai_gdd: '824',
  });
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null); // { stage, conf, why: [], fert, irr, dis }
  const [canContinue, setCanContinue] = useState(false);

  const loadedForRef = useRef(null); // tracks which plot coords/date we've auto-loaded fields for

  // loadAutoFields(), called once on entering step 4 (mirrors goStep(4); loadAutoFields();).
  // Keyed on the plot's primitive coords/date rather than object identity — `plot` is a fresh
  // object literal on every parent render, so comparing references would refire this on every
  // keystroke elsewhere in the wizard and spam the NASA POWER API.
  const plotKey = `${plot.lat}|${plot.lon}|${plot.plantDate}`;
  useEffect(() => {
    if (!active) return;
    if (loadedForRef.current === plotKey) return; // already loaded for this plot's coords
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
          ai_temp: preview.weather.tmax,
          ai_humidity: preview.weather.humidity,
          ai_rainfall: preview.weather.rainfall,
          ai_solar: preview.weather.solarRadiation,
          ai_gdd: preview.agronomy.cumulativeGdd,
        };
        previewBaselineRef.current = baseline;
        setAutoFields({
          ai_temp: String(baseline.ai_temp),
          ai_humidity: String(baseline.ai_humidity),
          ai_rainfall: String(baseline.ai_rainfall),
          ai_solar: String(baseline.ai_solar),
          ai_gdd: String(baseline.ai_gdd),
        });
        if (!preview.dataAvailable) {
          showApiStatus?.('Could not fetch live weather data — using estimated defaults', 'pending');
        }
      } catch (e) {
        console.warn('[Preview] growth-stage preview failed:', e.message);
        showApiStatus?.('Could not fetch live weather data — using defaults', 'pending');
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
      if (!isNaN(current) && Math.abs(current - base) > 0.001) {
        overrides[overrideKey] = current;
      }
    });
    return overrides;
  }

  async function runDiagnostic() {
    setRunning(true);
    try {
      const lat = parseFloat(plot.lat) || 33.8886;
      const lon = parseFloat(plot.lon) || 35.4955;
      const date = plot.plantDate || new Date().toISOString().split('T')[0];

      let preview = lastPreviewRef.current;
      const overrides = detectOverrides();
      if (!preview || Object.keys(overrides).length > 0) {
        preview = await Preview.growthStage({
          latitude: lat, longitude: lon, plantingDate: date,
          plantHeightCategory, cropGreennessLevel, leafCanopyDensity,
        });
        lastPreviewRef.current = preview;
      }

      const stageIdx = preview.growth.stageIndex;
      setDiagnosedStage(stageIdx);
      const stageName = preview.growth.stage;
      const modelLabel = preview.growth.model_used === 'ml' ? 'Random Forest' : 'Rule-based estimate';

      setResult({
        stage: stageName,
        conf: `Confidence: ${Math.round(preview.growth.confidence * 100)}% · ${modelLabel}`,
        why: explainStage(preview),
        fert: fertilizerRecommendation(stageIdx),
        // agronomy.soilMoisture is a 0-1 fraction — irrigationAdvice()'s thresholds assume 0-100%.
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
    <div id="s4">
      <h1 className="stitle">AI growth stage diagnostic</h1>
      <p className="ssub">Auto-filled from real weather data for your coordinates — tell us what your plot looks like and our model diagnoses your exact growth stage.</p>
      <div className="sdots"><div className="sd done"></div><div className="sd done"></div><div className="sd done"></div><div className="sd on"></div><div className="sd"></div></div>

      <div className="diag-card">
        <div className="diag-head">
          <div className="diag-ic-wrap"><svg className="ic-lg"><use href="#i-satellite" /></svg></div>
          <div>
            <div className="diag-head-tit">Auto-filled from weather &amp; location</div>
            <div className="diag-head-sub">Pulled live from NASA POWER for your coordinates — edit if your field reading differs</div>
          </div>
        </div>
        <div className="fr3">
          <div className="fg"><label className="flbl"><svg className="ic ic-sm"><use href="#i-thermo" /></svg>Temperature<span className="autofill-tag">Auto</span></label><div className="input-suffix"><input className="fin" type="number" id="ai_temp" value={autoFields.ai_temp} onChange={setField('ai_temp')} step="0.1" /><span className="suf">°C</span></div></div>
          <div className="fg"><label className="flbl"><svg className="ic ic-sm"><use href="#i-droplet" /></svg>Humidity<span className="autofill-tag">Auto</span></label><div className="input-suffix"><input className="fin" type="number" id="ai_humidity" value={autoFields.ai_humidity} onChange={setField('ai_humidity')} step="1" /><span className="suf">%</span></div></div>
          <div className="fg"><label className="flbl"><svg className="ic ic-sm"><use href="#i-cloud-rain" /></svg>Rainfall<span className="autofill-tag">Auto</span></label><div className="input-suffix"><input className="fin" type="number" id="ai_rainfall" value={autoFields.ai_rainfall} onChange={setField('ai_rainfall')} step="0.1" /><span className="suf">mm</span></div></div>
        </div>
        <div className="fr">
          <div className="fg"><label className="flbl"><svg className="ic ic-sm"><use href="#i-sun" /></svg>Solar Radiation<span className="autofill-tag">Auto</span></label><div className="input-suffix"><input className="fin" type="number" id="ai_solar" value={autoFields.ai_solar} onChange={setField('ai_solar')} step="0.1" /><span className="suf">MJ/m²</span></div></div>
          <div className="fg"><label className="flbl"><svg className="ic ic-sm"><use href="#i-flame" /></svg>GDD (Growing Degree Days)<span className="autofill-tag">Auto</span></label><input className="fin" type="number" id="ai_gdd" value={autoFields.ai_gdd} onChange={setField('ai_gdd')} step="1" /></div>
        </div>
      </div>

      <div className="diag-card">
        <div className="diag-head">
          <div className="diag-ic-wrap" style={{ background: 'var(--chip-gold-bg)', color: 'var(--chip-gold-fg)' }}><svg className="ic-lg"><use href="#i-ruler" /></svg></div>
          <div>
            <div className="diag-head-tit">Tell us what your plot looks like</div>
            <div className="diag-head-sub">We can't see your plants yet, so a quick visual description helps the model</div>
          </div>
        </div>
        <p className="fg-sub" style={{ marginTop: -6, marginBottom: 16 }}>
          The growth stage itself is driven mainly by accumulated heat (growing-degree-days) since your planting date above — these three options fine-tune the estimate, but won't flip the predicted stage on their own.
        </p>
        <div className="fg">
          <label className="flbl"><svg className="ic ic-sm"><use href="#i-ruler" /></svg>Plant Height</label>
          <div className="sgrid" id="heightGrid">
            {['Short', 'Medium', 'Tall'].map(v => (
              <div key={v} className={`sc${plantHeightCategory === v ? ' on' : ''}`} onClick={() => setPlantHeightCategory(v)} tabIndex={0} role="button"><div className="scl">{v}</div></div>
            ))}
          </div>
        </div>
        <div className="fg">
          <label className="flbl"><svg className="ic ic-sm"><use href="#i-leaf" /></svg>Leaf Greenness</label>
          <GreennessSlider value={cropGreennessLevel} onChange={setCropGreennessLevel} />
        </div>
        <div className="fg">
          <label className="flbl"><svg className="ic ic-sm"><use href="#i-rows" /></svg>Leaf Canopy Density</label>
          <div className="canopy-grid">
            {CANOPY_OPTIONS.map(opt => (
              <div key={opt.value} className={`canopy-opt${leafCanopyDensity === opt.value ? ' on' : ''}`} onClick={() => setLeafCanopyDensity(opt.value)} tabIndex={0} role="button">
                <svg><use href={`#${opt.icon}`} /></svg>
                <div className="scl">{opt.value}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <button className="btnp" onClick={runDiagnostic} id="diagBtn" disabled={running}>
        {running
          ? (<><svg className="ic"><use href="#i-clock" /></svg> Running model…</>)
          : result
            ? (<><svg className="ic"><use href="#i-zap" /></svg> Re-run Diagnostic</>)
            : (<><svg className="ic"><use href="#i-zap" /></svg> Run AI Growth Stage Diagnostic</>)}
      </button>

      {result && (
        <div id="diagResult" style={{ display: 'block', marginTop: 18 }}>
          <div className="predict-result">
            <div className="predict-stage-label">Predicted Growth Stage</div>
            <div className="predict-stage-val" id="resStage">{result.stage}</div>
            <div className="predict-conf" id="resConf">{result.conf}</div>
          </div>
          <div className="diag-card">
            <div className="diag-head"><div className="diag-ic-wrap"><svg className="ic-lg"><use href="#i-info" /></svg></div><div className="diag-head-tit">Why this stage?</div></div>
            <ul className="why-list" id="whyList">
              {result.why.map((r, i) => (
                <li key={i}><svg className="ic ic-sm"><use href="#i-check" /></svg>{r}</li>
              ))}
            </ul>
          </div>
          <div className="report-block"><div className="report-ic" style={{ background: 'var(--chip-g-bg)', color: 'var(--chip-g-fg)' }}><svg className="ic"><use href="#i-leaf" /></svg></div><div><div className="report-tit">Fertilizer</div><div className="report-txt" id="repFert">{result.fert}</div></div></div>
          <div className="report-block"><div className="report-ic" style={{ background: 'var(--chip-sky-bg)', color: 'var(--chip-sky-fg)' }}><svg className="ic"><use href="#i-droplet" /></svg></div><div><div className="report-tit">Irrigation</div><div className="report-txt" id="repIrr">{result.irr}</div></div></div>
          <div className="report-block"><div className="report-ic" style={{ background: 'var(--chip-red-bg)', color: 'var(--chip-red-fg)' }}><svg className="ic"><use href="#i-bug" /></svg></div><div><div className="report-tit">Disease Risk</div><div className="report-txt" id="repDis">{result.dis}</div></div></div>
        </div>
      )}

      <div className="brow" style={{ marginTop: 16 }}>
        <button className="btns" onClick={onBack}><svg className="ic ic-sm"><use href="#i-arrow-left" /></svg> Back</button>
        <button className="btnp" id="toStep5Btn" onClick={() => onContinue(detectOverrides())} disabled={!canContinue}>Continue <svg className="ic ic-sm"><use href="#i-arrow-right" /></svg></button>
      </div>
    </div>
  );
}
