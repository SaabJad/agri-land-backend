import { useEffect } from 'react';
import { Unity } from '../../api/api.js';
import { useFarmData } from '../../state/FarmDataContext.jsx';
import { useSession } from '../../state/SessionContext.jsx';

/* My Plots tab (inside the merged Plots+Preview section) — real plot cards cross-referenced from
   fd.plots (collected at signup) and fd.computed.computed.plots (the backend's real growth/weather/
   agronomy data for that plot, matched by the plot's own id, which the backend echoes back
   verbatim as `plotId` — see Onboarding.jsx's waitForComputedData() for the same pairing). */
function healthIndexFrom(agronomy) {
  if (!agronomy || agronomy.ndvi == null || agronomy.lai == null) return null;
  return Math.round(((agronomy.ndvi / 0.85) * 0.5 + (agronomy.lai / 4.5) * 0.5) * 100);
}

// Growth-stage index (0-6) drives both plant height and which anatomical features render in the
// mini field illustration below (leaves, tassel, ear, drying color) — mirrors Unity's real 7-stage
// vocabulary so a card "looks like" the stage it reports, not just a taller/shorter generic icon.
const STAGE_ORDER = ['GERMINATION', 'EMERGENCE', 'EARLY_VEGETATIVE', 'LATE_VEGETATIVE', 'TASSELING', 'GRAIN_FILLING', 'MATURITY'];
const STAGE_GROWTH_FRACTION = {
  GERMINATION: 0.1, EMERGENCE: 0.22, EARLY_VEGETATIVE: 0.4, LATE_VEGETATIVE: 0.62,
  TASSELING: 0.82, GRAIN_FILLING: 0.93, MATURITY: 1,
};
// Stalk color drifts from fresh sprout-green toward a dried, golden-tan as the plant matures —
// the single biggest visual cue real maize gives for "near harvest" vs "early growth".
const STAGE_STALK_COLOR = {
  GERMINATION: '#7CE6A6', EMERGENCE: '#5FE08C', EARLY_VEGETATIVE: '#3DDA7A', LATE_VEGETATIVE: '#22C55E',
  TASSELING: '#1FAE52', GRAIN_FILLING: '#C9A227', MATURITY: '#D9B54A',
};

/* One plant, anatomically shaped for its growth stage: a bare sprout pre-vegetative, a leafy
   stalk through vegetative stages, a tassel fan on top once Tasseling hits, and a swelling ear
   bump on the stalk once Grain Filling hits — replacing the old plain stick-line illustration. */
function MaizePlant({ x, baseY, height, color, stageIdx }) {
  const w = Math.max(1.6, height * 0.045);
  const hasLeaves = stageIdx >= 2;
  const hasTassel = stageIdx >= 4;
  const hasEar = stageIdx >= 5;
  const topY = baseY - height;
  return (
    <g>
      <line x1={x} y1={baseY} x2={x} y2={topY} stroke={color} strokeWidth={w} strokeLinecap="round" />
      {hasLeaves && (
        <>
          <path d={`M${x},${baseY - height * 0.65} Q${x - height * 0.32},${baseY - height * 0.78} ${x - height * 0.4},${baseY - height * 0.55}`} fill="none" stroke={color} strokeWidth={w * 0.85} strokeLinecap="round" opacity="0.95" />
          <path d={`M${x},${baseY - height * 0.85} Q${x + height * 0.3},${baseY - height * 0.95} ${x + height * 0.38},${baseY - height * 0.72}`} fill="none" stroke={color} strokeWidth={w * 0.85} strokeLinecap="round" opacity="0.95" />
        </>
      )}
      {hasEar && (
        <ellipse cx={x + w * 1.6} cy={baseY - height * 0.4} rx={w * 0.9} ry={height * 0.1} fill="#E8C547" opacity="0.95" />
      )}
      {hasTassel && (
        <g stroke="#E8C547" strokeWidth={w * 0.6} strokeLinecap="round" opacity="0.95">
          <line x1={x} y1={topY} x2={x} y2={topY - height * 0.16} />
          <line x1={x} y1={topY - height * 0.06} x2={x - height * 0.08} y2={topY - height * 0.18} />
          <line x1={x} y1={topY - height * 0.06} x2={x + height * 0.08} y2={topY - height * 0.18} />
        </g>
      )}
    </g>
  );
}

/* Small top-down "field row" illustration — a row of stage-appropriate maize plants over a
   soil-to-sky gradient backdrop, instead of one static centered icon. */
function FieldThumb({ stageCode }) {
  const stageIdx = Math.max(0, STAGE_ORDER.indexOf(stageCode));
  const fraction = STAGE_GROWTH_FRACTION[stageCode] ?? 0.15;
  const color = STAGE_STALK_COLOR[stageCode] || STAGE_STALK_COLOR.EARLY_VEGETATIVE;
  const plantCount = 7;
  const baseY = 86;
  const maxH = 56;
  return (
    <svg viewBox="0 0 220 110" preserveAspectRatio="xMidYMax slice" style={{ width: '100%', height: '100%' }}>
      <defs>
        <linearGradient id="fieldSky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--teal-400)" stopOpacity="0.45" />
          <stop offset="100%" stopColor="var(--g-500)" stopOpacity="0.3" />
        </linearGradient>
      </defs>
      <rect width="220" height="110" fill="url(#fieldSky)" />
      <circle cx="190" cy="20" r="11" fill="#FFE08A" opacity="0.85" />
      <rect y="92" width="220" height="18" fill="var(--earth-500)" opacity="0.5" />
      {Array.from({ length: plantCount }).map((_, i) => {
        const x = 16 + i * (188 / (plantCount - 1));
        const h = 8 + maxH * fraction * (0.78 + 0.22 * Math.sin(i * 1.7));
        return <MaizePlant key={i} x={x} baseY={baseY} height={h} color={color} stageIdx={stageIdx} />;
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
  const { setFd } = useFarmData();
  const Session = useSession();

  const computedPlots = fd?.computed?.computed?.plots || [];
  const plots = (fd?.plots || []).map(p => ({
    ...p,
    computed: computedPlots.find(c => c.plotId === p.id) || null,
  }));

  // Auto-refresh computed data every 8s while any plot is still pending — picks up the backend's
  // background AI task finishing without requiring the user to reload the whole app.
  const anyPending = plots.some(p => !p.computed);
  useEffect(() => {
    if (!active || !anyPending || !Session.farmId || !Session.userId) return;
    const timer = setInterval(async () => {
      try {
        const fresh = await Unity.getComputed(Session.farmId, Session.userId);
        if (fresh?.computed?.plots?.length) {
          setFd(prev => prev ? { ...prev, computed: fresh } : prev);
        }
      } catch (_) { /* silent — next tick will retry */ }
    }, 8000);
    return () => clearInterval(timer);
  }, [active, anyPending, Session.farmId, Session.userId, setFd]);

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
