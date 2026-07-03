import { useEffect, useState } from 'react';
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

const STAGE_ORDER = ['GERMINATION','EMERGENCE','EARLY_VEGETATIVE','LATE_VEGETATIVE','TASSELING','GRAIN_FILLING','MATURITY'];

// Per-stage visual config: height fraction, stalk/leaf/sky colors
const STAGE_VIS = {
  GERMINATION:     { f:0.10, stalk:'#86EFAC', leaf:'#BBF7D0', skyA:'#052e16', skyB:'#14532d', ground:'#1c2e1a' },
  EMERGENCE:       { f:0.22, stalk:'#4ADE80', leaf:'#86EFAC', skyA:'#052e16', skyB:'#166534', ground:'#1c3020' },
  EARLY_VEGETATIVE:{ f:0.40, stalk:'#22C55E', leaf:'#4ADE80', skyA:'#053321', skyB:'#15803d', ground:'#1a3522' },
  LATE_VEGETATIVE: { f:0.62, stalk:'#16A34A', leaf:'#22C55E', skyA:'#054020', skyB:'#166534', ground:'#183820' },
  TASSELING:       { f:0.82, stalk:'#15803D', leaf:'#16A34A', skyA:'#0a3d1f', skyB:'#14532d', ground:'#18381e' },
  GRAIN_FILLING:   { f:0.93, stalk:'#A16207', leaf:'#CA8A04', skyA:'#1c1208', skyB:'#292400', ground:'#2a1e08' },
  MATURITY:        { f:1.00, stalk:'#92400E', leaf:'#B45309', skyA:'#1c1008', skyB:'#27180a', ground:'#2a1808' },
};

/* Single filled corn-leaf blade. Uses a closed cubic bezier so the shape is wide at the base
   (real corn leaf) and tapers to a point, rather than the thin stroke that looked like a wire. */
function Leaf({ sx, sy, dir, len, rise, fill }) {
  const tx = sx + dir * len, ty = sy - rise;
  // Upper edge: arcs outward and up, then sweeps to tip
  const c1x = sx + dir * len * 0.28, c1y = sy - rise * 1.1;
  const c2x = sx + dir * len * 0.68, c2y = sy - rise * 1.08;
  // Lower edge: a gentler return curve close to the stalk
  const b1x = sx + dir * len * 0.62, b1y = sy - rise * 0.3;
  const b2x = sx + dir * len * 0.28, b2y = sy + 2;
  return (
    <path
      d={`M${sx},${sy} C${c1x},${c1y} ${c2x},${c2y} ${tx},${ty} C${b1x},${b1y} ${b2x},${b2y} ${sx},${sy}Z`}
      fill={fill} opacity="0.92"
    />
  );
}

function MaizePlant({ x, baseY, h, vis, stageIdx }) {
  const sw = Math.max(2.2, h * 0.065);
  const topY = baseY - h;
  const leafLen = h * 0.42, leafRise = h * 0.24;
  // Leaf pairs: 0 for early sprouts, up to 3 for full vegetative
  const pairs = stageIdx < 2 ? 0 : Math.min(3, stageIdx - 1);

  return (
    <g>
      {/* Thick filled stalk — rectangle with rounded ends */}
      <rect x={x - sw / 2} y={topY} width={sw} height={h} rx={sw / 2} fill={vis.stalk} />

      {/* Leaf pairs alternating left / right, nodes spaced up the stalk */}
      {Array.from({ length: pairs }).map((_, i) => {
        const ny = baseY - h * (0.28 + i * 0.22);
        const sc = 1 - i * 0.13;
        return (
          <g key={i}>
            <Leaf sx={x} sy={ny}           dir={-1} len={leafLen*sc}      rise={leafRise*sc}      fill={vis.leaf} />
            <Leaf sx={x} sy={ny-h*0.07}   dir={ 1} len={leafLen*sc*0.88} rise={leafRise*sc*0.88} fill={vis.leaf} />
          </g>
        );
      })}

      {/* Ear (cob) — cylindrical husk shape with silk threads */}
      {stageIdx >= 5 && (
        <g>
          <ellipse cx={x+sw*2.2} cy={baseY-h*0.38} rx={sw*1.2} ry={h*0.09} fill="#C8911A" />
          <line x1={x+sw*3.3} y1={baseY-h*0.38} x2={x+sw*4}   y2={baseY-h*0.29} stroke="#F0D060" strokeWidth="0.9" opacity="0.8"/>
          <line x1={x+sw*3.3} y1={baseY-h*0.35} x2={x+sw*4.3} y2={baseY-h*0.27} stroke="#F0D060" strokeWidth="0.7" opacity="0.65"/>
        </g>
      )}

      {/* Tassel — branched plume extending above the top */}
      {stageIdx >= 4 && (
        <g stroke="#F5D840" strokeLinecap="round">
          <line x1={x} y1={topY}          x2={x}             y2={topY-h*0.15} strokeWidth={sw*0.65}/>
          <line x1={x} y1={topY-h*0.05}  x2={x-h*0.08}      y2={topY-h*0.18} strokeWidth={sw*0.45}/>
          <line x1={x} y1={topY-h*0.05}  x2={x+h*0.09}      y2={topY-h*0.19} strokeWidth={sw*0.45}/>
          <line x1={x} y1={topY-h*0.09}  x2={x-h*0.12}      y2={topY-h*0.21} strokeWidth={sw*0.3}/>
          <line x1={x} y1={topY-h*0.09}  x2={x+h*0.12}      y2={topY-h*0.22} strokeWidth={sw*0.3}/>
        </g>
      )}
    </g>
  );
}

/* Field thumbnail — realistic maize row for a given growth stage. Each card renders its own
   self-contained SVG with a stage-appropriate color palette so two different-stage plots on the
   same screen look visibly and meaningfully different. */
function FieldThumb({ stageCode }) {
  const stageIdx = Math.max(0, STAGE_ORDER.indexOf(stageCode ?? ''));
  const vis = STAGE_VIS[stageCode] ?? STAGE_VIS.EARLY_VEGETATIVE;
  const N = 7, baseY = 84, maxH = 60;
  const gradId = `fg-${stageCode ?? 'none'}`;
  return (
    <svg viewBox="0 0 220 112" preserveAspectRatio="xMidYMax slice" style={{ width:'100%', height:'100%', display:'block' }}>
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%"   stopColor={vis.skyA}/>
          <stop offset="100%" stopColor={vis.skyB}/>
        </linearGradient>
      </defs>
      {/* Sky */}
      <rect width="220" height="112" fill={`url(#${gradId})`}/>
      {/* Sun — shifts amber for grain/maturity stages */}
      <circle cx="188" cy="17" r="9" fill={stageIdx >= 5 ? '#FFC040' : '#FFF0A0'} opacity="0.9"/>
      {/* Ground */}
      <rect y="88" width="220" height="24" fill={vis.ground}/>
      {/* Furrow lines in soil */}
      {Array.from({length:8}).map((_,i)=>(
        <line key={i} x1={10+i*28} y1="88" x2={10+i*28} y2="112" stroke="#000" strokeWidth="0.6" opacity="0.25"/>
      ))}
      {/* Plants */}
      {Array.from({length:N}).map((_,i) => {
        const x = 16 + i*(188/(N-1));
        const h = 10 + maxH * vis.f * (0.82 + 0.18 * Math.sin(i*2.3 + 0.5));
        return <MaizePlant key={i} x={x} baseY={baseY} h={h} vis={vis} stageIdx={stageIdx}/>;
      })}
    </svg>
  );
}

function PlotCard({ plot, index, farmId, onDelete, onRename }) {
  const computed = plot.computed;
  const growth = computed?.growth || {};
  const agronomy = computed?.agronomy || {};
  const health = healthIndexFrom(agronomy);
  const moisture = agronomy.soilMoisture != null ? Math.round(agronomy.soilMoisture * 100) : null;
  const stage = growth.stage || 'Pending';
  const hasData = !!computed;

  const [menuOpen, setMenuOpen] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [newName, setNewName] = useState(plot.name || `Plot ${index + 1}`);
  const [busy, setBusy] = useState(false);

  async function handleDelete() {
    if (!window.confirm(`Delete "${plot.name || `Plot ${index + 1}`}"? This cannot be undone.`)) return;
    if (!plot.dbPlotId || !farmId) return;
    setBusy(true);
    try {
      await fetch(`${window.__AGRILAND_API__ || 'https://agri-land-backend-production.up.railway.app/api/v1'}/unity/farms/${farmId}/plots/${plot.dbPlotId}`, { method: 'DELETE' });
      onDelete(plot.id);
    } catch (_) { alert('Could not delete plot — try again.'); }
    finally { setBusy(false); setMenuOpen(false); }
  }

  async function handleRename(e) {
    e.preventDefault();
    if (!plot.dbPlotId || !farmId || !newName.trim()) return;
    setBusy(true);
    try {
      await fetch(`${window.__AGRILAND_API__ || 'https://agri-land-backend-production.up.railway.app/api/v1'}/unity/farms/${farmId}/plots/${plot.dbPlotId}/rename`, {
        method: 'PATCH', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: newName.trim() }),
      });
      onRename(plot.id, newName.trim());
    } catch (_) { alert('Could not rename plot — try again.'); }
    finally { setBusy(false); setRenaming(false); setMenuOpen(false); }
  }

  return (
    <div className={`pcard au delay-${(index % 4) + 1}`} style={{ position:'relative' }}>
      <div className="pthumb" style={{ background: 'var(--bg-sunken)', padding: 0 }}>
        <FieldThumb stageCode={growth.stageCode} />
        <div className="phbar"><div className="phf" style={{ width: health != null ? `${health}%` : '0%' }}></div></div>
      </div>
      <div className="pbody">
        <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', gap:8 }}>
          {renaming ? (
            <form onSubmit={handleRename} style={{ display:'flex', gap:6, flex:1 }}>
              <input className="fin" style={{ flex:1, fontSize:13, padding:'4px 8px' }} value={newName}
                onChange={e => setNewName(e.target.value)} autoFocus disabled={busy} />
              <button type="submit" className="btns" style={{ padding:'4px 10px', fontSize:12 }} disabled={busy}>Save</button>
              <button type="button" className="btns" style={{ padding:'4px 10px', fontSize:12 }} onClick={() => setRenaming(false)}>✕</button>
            </form>
          ) : (
            <div className="pn">{plot.name || `Plot ${index + 1}`}</div>
          )}
          {/* ⋮ menu */}
          <div style={{ position:'relative', flexShrink:0 }}>
            <button onClick={() => setMenuOpen(o => !o)} style={{ background:'none', border:'none', color:'var(--txt3)', cursor:'pointer', fontSize:18, lineHeight:1, padding:'2px 6px' }} title="Plot options">⋮</button>
            {menuOpen && (
              <div style={{ position:'absolute', right:0, top:'100%', zIndex:99, background:'var(--bg-elev)', border:'1px solid var(--border)', borderRadius:'var(--r-md)', boxShadow:'var(--sh-3)', minWidth:130, overflow:'hidden' }}>
                <button onClick={() => { setRenaming(true); setNewName(plot.name || `Plot ${index + 1}`); setMenuOpen(false); }}
                  style={{ display:'flex', alignItems:'center', gap:8, width:'100%', padding:'9px 14px', background:'none', border:'none', cursor:'pointer', fontSize:13, color:'var(--txt)', textAlign:'left' }}>
                  ✏️ Rename
                </button>
                <button onClick={handleDelete} disabled={busy}
                  style={{ display:'flex', alignItems:'center', gap:8, width:'100%', padding:'9px 14px', background:'none', border:'none', cursor:'pointer', fontSize:13, color:'var(--red-400)', textAlign:'left' }}>
                  🗑 Delete
                </button>
              </div>
            )}
          </div>
        </div>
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
            {plots.map((p, i) => (
          <PlotCard key={p.id || i} plot={p} index={i} farmId={Session.farmId}
            onDelete={(plotId) => setFd(prev => prev ? { ...prev, plots: prev.plots.filter(pl => pl.id !== plotId) } : prev)}
            onRename={(plotId, name) => setFd(prev => prev ? { ...prev, plots: prev.plots.map(pl => pl.id === plotId ? {...pl, name} : pl) } : prev)}
          />
        ))}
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
