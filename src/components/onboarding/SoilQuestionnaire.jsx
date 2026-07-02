
import { useState } from 'react';
import {
  SOIL_COLOR_OPTIONS, SOIL_TEXTURE_OPTIONS, SOIL_DRAINAGE_OPTIONS, COMPOST_OPTIONS,
  estimateSoilFromQuestionnaire,
} from '../../utils/soilHeuristic.js';

/* Visual indicator for an option: a literal color swatch for the soil-color question, or a stack
   of filled/outline droplets for the drainage question (more droplets = slower drainage). Texture
   and compost questions have no visual here at all — their label + sub text already communicate
   the option fully, and a previous generic single-icon treatment for those two was disliked. */
function OptionVisual({ opt }) {
  if (opt.swatch) {
    return <div style={{ width: 30, height: 30, borderRadius: '50%', background: opt.swatch, border: '2px solid var(--border-strong)', margin: '0 auto 10px' }} />;
  }
  if (opt.fill) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', gap: 3, marginBottom: 10 }}>
        {[1, 2, 3].map(i => (
          <svg key={i} className="ic" style={{ width: 16, height: 16, color: i <= opt.fill ? 'var(--sky-600)' : 'var(--border-strong)' }}>
            <use href={`#${opt.icon}`} />
          </svg>
        ))}
      </div>
    );
  }
  return null;
}

function OptionGrid({ options, value, onPick, columns }) {
  return (
    <div className="sgrid" style={columns ? { gridTemplateColumns: `repeat(${columns}, 1fr)` } : undefined}>
      {options.map(opt => (
        <div
          key={opt.value}
          className={`sc${value === opt.value ? ' on' : ''}`}
          onClick={() => onPick(opt.value)}
          tabIndex={0}
          role="button"
        >
          <OptionVisual opt={opt} />
          <div className="scl">{opt.label}</div>
          {opt.sub && <div className="scs">{opt.sub}</div>}
        </div>
      ))}
    </div>
  );
}

/* Most farmers can't state an exact soil pH or organic-matter %, so instead of asking for those
   numbers directly, this asks 4 simple, field-observable questions and approximates the values
   from standard agronomic rules of thumb (see utils/soilHeuristic.js). The result still feeds the
   same soil.sph/soil.som/soil.stype fields Onboarding.jsx already expects downstream. */
export default function SoilQuestionnaire({ soil, setSoil }) {
  const [color, setColor] = useState(soil.color || null);
  const [texture, setTexture] = useState(soil.texture || null);
  const [drainage, setDrainage] = useState(soil.drainage || null);
  const [compostHistory, setCompostHistory] = useState(soil.compostHistory || null);

  const ready = color && texture && drainage && compostHistory;
  const estimate = ready ? estimateSoilFromQuestionnaire({ color, texture, drainage, compostHistory }) : null;

  function update(field, value) {
    const next = { color, texture, drainage, compostHistory, [field]: value };
    if (field === 'color') setColor(value);
    if (field === 'texture') setTexture(value);
    if (field === 'drainage') setDrainage(value);
    if (field === 'compostHistory') setCompostHistory(value);

    if (next.color && next.texture && next.drainage && next.compostHistory) {
      const result = estimateSoilFromQuestionnaire(next);
      setSoil(prev => ({
        ...prev,
        color: next.color, texture: next.texture, drainage: next.drainage, compostHistory: next.compostHistory,
        stype: result.suggestedSoilType,
        sph: String(result.phEstimate),
        som: String(result.organicMatterEstimate),
      }));
    } else {
      setSoil(prev => ({ ...prev, [field]: value }));
    }
  }

  return (
    <div>
      {/* Soil color spans full width (5 swatches in one row) */}
      <div className="fg">
        <label className="flbl">What color is your soil?</label>
        <OptionGrid options={SOIL_COLOR_OPTIONS} value={color} onPick={(v) => update('color', v)} columns={SOIL_COLOR_OPTIONS.length} />
      </div>

      {/* Texture + Drainage side by side */}
      <div className="fr" style={{ gap:16, alignItems:'start' }}>
        <div className="fg" style={{ flex:1 }}>
          <label className="flbl">How does it feel when squeezed?</label>
          <OptionGrid options={SOIL_TEXTURE_OPTIONS} value={texture} onPick={(v) => update('texture', v)} />
        </div>
        <div className="fg" style={{ flex:1 }}>
          <label className="flbl">How quickly does it drain after rain?</label>
          <OptionGrid options={SOIL_DRAINAGE_OPTIONS} value={drainage} onPick={(v) => update('drainage', v)} />
        </div>
      </div>

      {/* Compost — 3 options in a single row */}
      <div className="fg">
        <label className="flbl">How often do you add compost or fertilizer?</label>
        <OptionGrid options={COMPOST_OPTIONS} value={compostHistory} onPick={(v) => update('compostHistory', v)} columns={COMPOST_OPTIONS.length} />
      </div>

      {estimate && (
        <div className="report-block">
          <div className="report-ic" style={{ background: 'var(--chip-g-bg)', color: 'var(--chip-g-fg)' }}>
            <svg className="ic"><use href="#i-flask" /></svg>
          </div>
          <div>
            <div className="report-tit">Estimated soil profile</div>
            <div className="report-txt">
              pH ≈ {estimate.phEstimate} (range {estimate.phRange[0]}–{estimate.phRange[1]}) ·
              {' '}Organic matter ≈ {estimate.organicMatterEstimate}% ·
              {' '}Likely type: {estimate.suggestedSoilType}
              <br />
              <span style={{ fontSize: 11, color: 'var(--txt3)' }}>Estimated from your answers above, not a lab measurement.</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
