/* My Plots tab (inside the merged Plots+Preview section) — real plot cards cross-referenced from
   fd.plots (collected at signup) and fd.computed.computed.plots (the backend's real growth/weather/
   agronomy data for that plot, matched by the plot's own id, which the backend echoes back
   verbatim as `plotId` — see Onboarding.jsx's waitForComputedData() for the same pairing). */
function healthIndexFrom(agronomy) {
  if (!agronomy || agronomy.ndvi == null || agronomy.lai == null) return null;
  return Math.round(((agronomy.ndvi / 0.85) * 0.5 + (agronomy.lai / 4.5) * 0.5) * 100);
}

// Growth-stage index (0-6) drives plant height in the mini field illustration below, so a plot
// further along visually looks further along, instead of every card showing the same flat icon.
const STAGE_GROWTH_FRACTION = {
  GERMINATION: 0.12, EMERGENCE: 0.25, EARLY_VEGETATIVE: 0.42, LATE_VEGETATIVE: 0.62,
  TASSELING: 0.8, GRAIN_FILLING: 0.92, MATURITY: 1,
};

/* Small top-down "field row" illustration instead of one static centered icon — a row of plant
   silhouettes whose height reflects the plot's real growth-stage progress, over a soil-to-sky
   gradient backdrop. */
function FieldThumb({ stageCode }) {
  const fraction = STAGE_GROWTH_FRACTION[stageCode] ?? 0.15;
  const plantCount = 7;
  const baseY = 86;
  const maxH = 52;
  return (
    <svg viewBox="0 0 220 110" preserveAspectRatio="xMidYMax slice" style={{ width: '100%', height: '100%' }}>
      <defs>
        <linearGradient id="fieldSky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--teal-400)" stopOpacity="0.5" />
          <stop offset="100%" stopColor="var(--g-500)" stopOpacity="0.35" />
        </linearGradient>
      </defs>
      <rect width="220" height="110" fill="url(#fieldSky)" />
      <rect y="92" width="220" height="18" fill="var(--earth-500)" opacity="0.45" />
      {Array.from({ length: plantCount }).map((_, i) => {
        const x = 16 + i * (188 / (plantCount - 1));
        const h = 10 + maxH * fraction * (0.75 + 0.25 * Math.sin(i * 1.7));
        return (
          <g key={i} stroke="#fff" strokeWidth="2.2" strokeLinecap="round" opacity="0.92">
            <line x1={x} y1={baseY} x2={x} y2={baseY - h} />
            {fraction > 0.3 && (
              <>
                <line x1={x} y1={baseY - h * 0.55} x2={x - 6} y2={baseY - h * 0.7} />
                <line x1={x} y1={baseY - h * 0.75} x2={x + 6} y2={baseY - h * 0.9} />
              </>
            )}
          </g>
        );
      })}
    </svg>
  );
}

function PlotCard({ plot, index, onOpenAddPlot }) {
  const computed = plot.computed;
  const growth = computed?.growth || {};
  const agronomy = computed?.agronomy || {};
  const health = healthIndexFrom(agronomy);
  const moisture = agronomy.soilMoisture != null ? Math.round(agronomy.soilMoisture * 100) : null;
  const stage = growth.stage || 'Pending';
  const hasData = !!computed;

  return (
    <div className={`pcard au delay-${(index % 4) + 1}`}>
      <div className="pthumb" style={{ background: 'var(--bg-sunken)', padding: 0 }}>
        <FieldThumb stageCode={growth.stageCode} />
        <div className="phbar"><div className="phf" style={{ width: health != null ? `${health}%` : '0%' }}></div></div>
      </div>
      <div className="pbody">
        <div className="pn">{plot.name || `Plot ${index + 1}`}</div>
        <div className="pty">{plot.crop || 'Corn'} · {(plot.widthM && plot.heightM) ? `${((plot.widthM * plot.heightM) / 10000).toFixed(1)} ha` : '—'}</div>
        <div className="pstats">
          <div className="ps"><div className="psv">{health ?? '—'}</div><div className="psl">Health</div></div>
          <div className="ps"><div className="psv">{moisture != null ? `${moisture}%` : '—'}</div><div className="psl">Moisture</div></div>
          <div className="ps"><div className="psv">{stage}</div><div className="psl">Stage</div></div>
        </div>
        {!hasData && <div className="fg-sub" style={{ marginTop: 8 }}>Still computing real data for this plot…</div>}
      </div>
    </div>
  );
}

export default function Plots({ active, fd, onOpenAddPlot }) {
  const computedPlots = fd?.computed?.computed?.plots || [];
  const plots = (fd?.plots || []).map(p => ({
    ...p,
    computed: computedPlots.find(c => c.plotId === p.id) || null,
  }));

  return (
    <div id="scr-plots" className={`scr${active === 'plots' ? ' on' : ''}`}>
      <div className="pg" style={{ paddingTop: 64 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 24, flexWrap: 'wrap', gap: 12 }}>
          <div><div className="dg">Farm Management</div><div className="dt">My Plots</div></div>
          <button className="btnp" style={{ width: 'auto', padding: '12px 20px' }} onClick={onOpenAddPlot}>
            <svg className="ic ic-sm"><use href="#i-plus" /></svg> Add Plot
          </button>
        </div>
        {plots.length === 0 ? (
          <button className="addp" onClick={onOpenAddPlot} style={{ width: '100%' }}>
            <svg className="ic-xl"><use href="#i-plus" /></svg>
            <span style={{ fontSize: 14, fontWeight: 700 }}>Add your first plot</span>
            <span style={{ fontSize: 12 }}>Click to configure</span>
          </button>
        ) : (
          <div className="pgrid">
            {plots.map((p, i) => <PlotCard key={p.id || i} plot={p} index={i} onOpenAddPlot={onOpenAddPlot} />)}
            <button className="addp" onClick={onOpenAddPlot}>
              <svg className="ic-xl"><use href="#i-plus" /></svg>
              <span style={{ fontSize: 14, fontWeight: 700 }}>Add New Plot</span>
              <span style={{ fontSize: 12 }}>Click to configure</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
