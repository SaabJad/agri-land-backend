import { useState } from 'react';

/* Analytics — plot-level intelligence. Farm-level aggregates live on the Dashboard;
   everything here answers "how is THIS specific plot doing and where is it heading?" */

const STAGE_MILESTONES = [
  { label:'Germ.',     gdd: 125  },
  { label:'Emerge',   gdd: 200  },
  { label:'Early V.', gdd: 450  },
  { label:'Late V.',  gdd: 700  },
  { label:'Tasseling',gdd: 950  },
  { label:'Grain',    gdd: 1250 },
  { label:'Maturity', gdd: 1400 },
];
const GDD_MAX = 1400;
const PLOT_COLORS = ['#00E676','#2196F3','#FF9800','#E91E63','#9C27B0'];

function hi(agronomy) {
  if (!agronomy?.ndvi || agronomy.lai == null) return null;
  return Math.round(((agronomy.ndvi / 0.85) * 0.5 + (agronomy.lai / 4.5) * 0.5) * 100);
}

/* ── Harvest Forecast card ──────────────────────────────────────────── */
function HarvestCard({ plot, color }) {
  const harvest  = plot.computed?.harvest || {};
  const growth   = plot.computed?.growth  || {};
  const agronomy = plot.computed?.agronomy || {};
  const days     = harvest.daysRemaining;
  const pct      = Math.min(100, Math.max(0, harvest.maturityProgressPct ?? (agronomy.cumulativeGdd != null ? (agronomy.cumulativeGdd / GDD_MAX) * 100 : 0)));
  const r = 44, circ = 2 * Math.PI * r;
  const filled = (pct / 100) * circ;

  return (
    <div style={{ padding:'20px 22px', background:'var(--bg-elev)', borderRadius:'var(--r-lg)', border:'1px solid var(--border)', display:'flex', gap:24, alignItems:'center', flex:'1 1 260px', minWidth:0 }}>
      {/* Arc gauge */}
      <div style={{ flexShrink:0 }}>
        <svg width={110} height={110} viewBox="0 0 110 110">
          <circle cx="55" cy="55" r={r} fill="none" stroke="var(--bg-sunken)" strokeWidth="9"/>
          <circle cx="55" cy="55" r={r} fill="none" stroke={color} strokeWidth="9"
            strokeLinecap="round"
            strokeDasharray={`${filled} ${circ}`}
            transform="rotate(-90 55 55)"
            style={{ transition:'stroke-dasharray 1.4s cubic-bezier(.16,1,.3,1)' }}/>
          <text x="55" y="49" textAnchor="middle" fontSize="18" fontWeight="800" fill="var(--txt)" fontFamily="Inter">
            {pct.toFixed(0)}%
          </text>
          <text x="55" y="65" textAnchor="middle" fontSize="9" fill="var(--txt3)" fontFamily="Inter">MATURE</text>
        </svg>
      </div>

      {/* Info */}
      <div style={{ flex:1, minWidth:0 }}>
        <div style={{ display:'flex', alignItems:'center', gap:8, marginBottom:6 }}>
          <div style={{ width:9, height:9, borderRadius:'50%', background:color, flexShrink:0 }}/>
          <span style={{ fontWeight:700, fontSize:14, color:'var(--txt)', overflow:'hidden', textOverflow:'ellipsis', whiteSpace:'nowrap' }}>
            {plot.name || plot.id}
          </span>
        </div>

        {days != null ? (
          <>
            <div style={{ fontSize:36, fontWeight:800, color, lineHeight:1, marginBottom:4 }}>
              {days}
              <span style={{ fontSize:15, fontWeight:500, color:'var(--txt2)', marginLeft:6 }}>days left</span>
            </div>
            <div style={{ fontSize:12, color:'var(--txt3)', marginBottom:8 }}>
              {harvest.estimatedHarvestDate
                ? `Est. harvest: ${new Date(harvest.estimatedHarvestDate).toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric'})}`
                : 'Harvest date being computed…'}
            </div>
          </>
        ) : (
          <div style={{ fontSize:13, color:'var(--txt3)', marginBottom:8 }}>
            {agronomy.cumulativeGdd != null
              ? `${agronomy.cumulativeGdd.toFixed(0)} GDD accumulated — harvest date pending more data`
              : 'Add a planting date to see harvest forecast'}
          </div>
        )}

        <div style={{ fontSize:11.5, padding:'4px 10px', borderRadius:99, display:'inline-block', background:'var(--bg-sunken)', color:'var(--txt2)', fontWeight:600 }}>
          {growth.stage || 'Unknown stage'}
        </div>
      </div>
    </div>
  );
}

/* ── GDD timeline ───────────────────────────────────────────────────── */
function GDDBar({ plot, color }) {
  const gdd = plot.computed?.agronomy?.cumulativeGdd ?? 0;
  const pct = Math.min(100, (gdd / GDD_MAX) * 100);
  return (
    <div style={{ marginBottom:24 }}>
      {/* Header */}
      <div style={{ display:'flex', justifyContent:'space-between', alignItems:'center', marginBottom:10 }}>
        <div style={{ display:'flex', alignItems:'center', gap:8 }}>
          <div style={{ width:9, height:9, borderRadius:'50%', background:color }}/>
          <span style={{ fontWeight:700, fontSize:13 }}>{plot.name || plot.id}</span>
        </div>
        <span style={{ fontSize:12, color:'var(--txt3)' }}>
          <strong style={{ color }}>{gdd.toFixed(0)}</strong> / {GDD_MAX} GDD
        </span>
      </div>

      {/* Stage label row */}
      <div style={{ position:'relative', height:16, marginBottom:4 }}>
        {STAGE_MILESTONES.map(s => {
          const x = (s.gdd / GDD_MAX) * 100;
          return (
            <span key={s.label} style={{
              position:'absolute', left:`${x}%`, transform:'translateX(-50%)',
              fontSize:9, color: gdd >= s.gdd ? color : 'var(--txt3)',
              fontWeight: gdd >= s.gdd ? 700 : 400, whiteSpace:'nowrap',
            }}>{s.label}</span>
          );
        })}
      </div>

      {/* Bar */}
      <div style={{ position:'relative', height:10, background:'var(--bg-sunken)', borderRadius:5, overflow:'hidden' }}>
        <div style={{ height:'100%', width:`${pct}%`, background:`linear-gradient(90deg, ${color}80, ${color})`, borderRadius:5, transition:'width 1.2s cubic-bezier(.16,1,.3,1)' }}/>
        {/* Milestone ticks */}
        {STAGE_MILESTONES.slice(0,-1).map(s => (
          <div key={s.label} style={{ position:'absolute', top:0, left:`${(s.gdd/GDD_MAX)*100}%`, width:1, height:'100%', background:'var(--bg-card)', opacity:.8 }}/>
        ))}
      </div>

      {/* Current position dot */}
      <div style={{ position:'relative', height:6 }}>
        <div style={{ position:'absolute', left:`calc(${pct}% - 4px)`, top:0, width:8, height:8, borderRadius:'50%', background:color, border:'2px solid var(--bg-card)', transform:'translateY(-5px)' }}/>
      </div>
    </div>
  );
}

/* ── Health history chart ───────────────────────────────────────────── */
function HealthChart({ selectedPlots }) {
  const plotsWithData = selectedPlots.filter(p => (p.computed?.history || []).length >= 2);
  if (!plotsWithData.length) return (
    <div style={{ padding:'32px 0', textAlign:'center', color:'var(--txt3)', fontSize:13 }}>
      <div style={{ fontSize:32, marginBottom:8 }}>📈</div>
      No history yet — the chart builds automatically with each AI computation run.
    </div>
  );

  const W=560, H=160, PL=36, PR=16, PT=14, PB=28;
  const chartW = W - PL - PR, chartH = H - PT - PB;

  // Align all plots on a shared time axis
  const allDates = [...new Set(plotsWithData.flatMap(p => (p.computed.history || []).map(h => h.date)))].sort();
  const xOf = i => PL + (allDates.length === 1 ? chartW/2 : (i / (allDates.length-1)) * chartW);
  const yOf = v => PT + chartH - (Math.max(0,Math.min(100,v ?? 0)) / 100) * chartH;

  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width:'100%', height:H, display:'block' }}>
      <defs>
        {plotsWithData.map((p, i) => (
          <linearGradient key={p.id} id={`hg${i}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={p.color} stopOpacity=".25"/>
            <stop offset="100%" stopColor={p.color} stopOpacity="0"/>
          </linearGradient>
        ))}
      </defs>

      {/* Y gridlines */}
      {[0,25,50,75,100].map(v => (
        <g key={v}>
          <line x1={PL} y1={yOf(v)} x2={W-PR} y2={yOf(v)} stroke="var(--border)" strokeWidth=".6"/>
          <text x={PL-4} y={yOf(v)+4} textAnchor="end" fontSize="9" fill="var(--txt3)" fontFamily="Inter">{v}</text>
        </g>
      ))}

      {/* Zone bands */}
      <rect x={PL} y={PT}            width={chartW} height={chartH * 0.3} fill="rgba(34,197,94,.05)" rx="2"/>
      <rect x={PL} y={PT+chartH*0.3} width={chartW} height={chartH * 0.3} fill="rgba(234,179,8,.04)" rx="2"/>
      <rect x={PL} y={PT+chartH*0.6} width={chartW} height={chartH * 0.4} fill="rgba(239,68,68,.04)" rx="2"/>

      {plotsWithData.map((p, i) => {
        const hist = p.computed.history;
        const pts = hist.map(h => {
          const di = allDates.indexOf(h.date);
          return { x: xOf(di), y: yOf(h.healthIndex ?? 0) };
        });

        if (pts.length < 2) return null;

        // Smooth bezier line
        const linePath = pts.reduce((acc, pt, j) => {
          if (j === 0) return `M ${pt.x.toFixed(1)},${pt.y.toFixed(1)}`;
          const prev = pts[j-1];
          const cpx = (prev.x + pt.x) / 2;
          return `${acc} C ${cpx.toFixed(1)},${prev.y.toFixed(1)} ${cpx.toFixed(1)},${pt.y.toFixed(1)} ${pt.x.toFixed(1)},${pt.y.toFixed(1)}`;
        }, '');

        const last = pts[pts.length-1];
        const areaPath = `${linePath} L ${last.x.toFixed(1)},${(PT+chartH).toFixed(1)} L ${pts[0].x.toFixed(1)},${(PT+chartH).toFixed(1)} Z`;

        return (
          <g key={p.id}>
            <path d={areaPath} fill={`url(#hg${i})`}/>
            <path d={linePath} fill="none" stroke={p.color} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>
            {pts.map((pt, j) => (
              <circle key={j} cx={pt.x} cy={pt.y} r="4" fill={p.color} stroke="var(--bg-card)" strokeWidth="2"/>
            ))}
          </g>
        );
      })}

      {/* X-axis labels */}
      {allDates.length > 0 && <>
        <text x={xOf(0)} y={H-2} textAnchor="start" fontSize="9" fill="var(--txt3)" fontFamily="Inter">
          {new Date(allDates[0]).toLocaleDateString('en-US',{month:'short',day:'numeric'})}
        </text>
        <text x={xOf(allDates.length-1)} y={H-2} textAnchor="end" fontSize="9" fill="var(--txt3)" fontFamily="Inter">Today</text>
      </>}
    </svg>
  );
}

/* ── Water balance (soil moisture trend as proxy) ──────────────────── */
function WaterBalanceSection({ selectedPlots }) {
  return (
    <div style={{ display:'grid', gridTemplateColumns:'repeat(auto-fill,minmax(280px,1fr))', gap:14 }}>
      {selectedPlots.map(p => {
        const w = p.computed?.weather || {};
        const a = p.computed?.agronomy || {};
        const rain  = w.rainfall ?? null;
        const et    = a.evapotranspiration ?? null;
        const sm    = a.soilMoisture != null ? Math.round(a.soilMoisture * 100) : null;
        const bal   = (rain != null && et != null) ? rain - et : null;
        const hist  = (p.computed?.history || []).filter(h => h.soilMoisture != null);

        return (
          <div key={p.id} style={{ padding:'16px 18px', background:'var(--bg-elev)', borderRadius:'var(--r-lg)', border:'1px solid var(--border)' }}>
            <div style={{ display:'flex', alignItems:'center', gap:8, marginBottom:14 }}>
              <div style={{ width:9, height:9, borderRadius:'50%', background: p.color }}/>
              <span style={{ fontWeight:700, fontSize:13 }}>{p.name || p.id}</span>
            </div>

            {/* Key figures */}
            <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr 1fr', gap:10, marginBottom:14 }}>
              {[
                { label:'Soil Moisture', value: sm != null ? `${sm}%` : '—', color: sm != null ? (sm < 40 ? 'var(--red-400)' : sm > 70 ? 'var(--sky-400)' : 'var(--g-400)') : 'var(--txt3)' },
                { label:'Evaporation', value: et != null ? `${et.toFixed(1)} mm/d` : '—', color:'var(--gold-400)' },
                { label:'Today\'s Rain', value: rain != null ? `${rain.toFixed(1)} mm` : '—', color:'var(--sky-400)' },
              ].map(s => (
                <div key={s.label} style={{ textAlign:'center', padding:'8px 4px', background:'var(--bg-sunken)', borderRadius:'var(--r-sm)' }}>
                  <div style={{ fontSize:15, fontWeight:700, color:s.color }}>{s.value}</div>
                  <div style={{ fontSize:9.5, color:'var(--txt3)', marginTop:3, lineHeight:1.3 }}>{s.label}</div>
                </div>
              ))}
            </div>

            {/* Daily balance */}
            {bal != null && (
              <div style={{ display:'flex', alignItems:'center', gap:8, padding:'7px 10px', borderRadius:'var(--r-sm)', background: bal >= 0 ? 'rgba(34,197,94,.1)' : 'rgba(239,68,68,.1)', marginBottom:10 }}>
                <span style={{ fontSize:16 }}>{bal >= 0 ? '💧' : '🏜️'}</span>
                <span style={{ fontSize:12, color: bal >= 0 ? 'var(--g-400)' : 'var(--red-400)', fontWeight:600 }}>
                  {bal >= 0 ? `+${bal.toFixed(1)} mm surplus today` : `${bal.toFixed(1)} mm deficit today`}
                </span>
              </div>
            )}

            {/* Soil moisture mini-trend from history */}
            {hist.length >= 2 && (() => {
              const vals = hist.map(h => Math.round(h.soilMoisture * 100));
              const mn = Math.min(...vals), mx = Math.max(...vals), rng = mx - mn || 1;
              const pts = vals.map((v, i) => `${(i / (vals.length-1)) * 100},${100 - ((v - mn) / rng) * 80}`).join(' ');
              return (
                <div>
                  <div style={{ fontSize:10, color:'var(--txt3)', marginBottom:4 }}>Soil moisture trend</div>
                  <svg viewBox="0 0 100 100" style={{ width:'100%', height:44, overflow:'visible' }} preserveAspectRatio="none">
                    <polyline points={pts} fill="none" stroke="var(--sky-500)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>
                    {vals.map((v, i) => (
                      <circle key={i} cx={(i/(vals.length-1))*100} cy={100-((v-mn)/rng)*80} r="3.5" fill="var(--sky-500)" stroke="var(--bg-card)" strokeWidth="1.5"/>
                    ))}
                  </svg>
                </div>
              );
            })()}
          </div>
        );
      })}
    </div>
  );
}

/* ── Main ───────────────────────────────────────────────────────────── */
export default function Analytics({ active, fd }) {
  const [selectedIds, setSelectedIds] = useState(null);

  const computedPlots = fd?.computed?.computed?.plots || [];
  const allPlots = (fd?.plots || []).map((p, i) => ({
    ...p,
    computed: computedPlots.find(c => c.plotId === p.id) || null,
    color: PLOT_COLORS[i % PLOT_COLORS.length],
  }));

  const selectedPlots = selectedIds
    ? allPlots.filter(p => selectedIds.includes(p.id))
    : allPlots;

  function togglePlot(id) {
    if (!selectedIds) {
      setSelectedIds([id]);
    } else if (selectedIds.includes(id)) {
      const next = selectedIds.filter(i => i !== id);
      setSelectedIds(next.length ? next : null);
    } else {
      setSelectedIds([...selectedIds, id]);
    }
  }

  const Card = ({ title, sub, children, delay = 1 }) => (
    <div className={`cc au delay-${delay}`} style={{ marginBottom: 16 }}>
      <div className="ch" style={{ marginBottom: 16 }}>
        <div>
          <div className="ct">{title}</div>
          {sub && <div className="cst">{sub}</div>}
        </div>
        {/* Per-plot color legend */}
        {selectedPlots.length > 1 && (
          <div style={{ display:'flex', gap:12, flexWrap:'wrap' }}>
            {selectedPlots.map(p => (
              <div key={p.id} style={{ display:'flex', alignItems:'center', gap:5, fontSize:11, color:'var(--txt3)' }}>
                <div style={{ width:20, height:3, borderRadius:2, background: p.color }}/>
                {p.name || p.id}
              </div>
            ))}
          </div>
        )}
      </div>
      {children}
    </div>
  );

  return (
    <div id="scr-analy" className={`scr${active === 'analy' ? ' on' : ''}`}>
      <div className="pg">
        <div style={{ display:'flex', alignItems:'flex-start', justifyContent:'space-between', marginBottom:20, gap:12, flexWrap:'wrap' }}>
          <div>
            <div className="dg">Plot Intelligence</div>
            <div className="dt">Analytics</div>
            <div style={{ fontSize:12, color:'var(--txt3)', marginTop:4 }}>All data is plot-level. Switch between plots using the filter below.</div>
          </div>
        </div>

        {/* Plot filter */}
        {allPlots.length > 1 && (
          <div style={{ display:'flex', gap:8, flexWrap:'wrap', marginBottom:20, padding:'10px 14px', background:'var(--bg-elev)', borderRadius:'var(--r-md)', border:'1px solid var(--border)', alignItems:'center' }}>
            <span style={{ fontSize:11, color:'var(--txt3)', fontWeight:600, marginRight:4 }}>VIEW:</span>
            {[{ id: null, name: 'All Plots', color: 'var(--g-500)' }, ...allPlots].map(p => {
              const on = p.id === null ? !selectedIds : selectedIds?.includes(p.id);
              return (
                <button key={p.id ?? 'all'} onClick={() => p.id === null ? setSelectedIds(null) : togglePlot(p.id)}
                  style={{
                    padding:'5px 14px', borderRadius:99, fontSize:12, fontWeight:600, cursor:'pointer',
                    border: on ? `1.5px solid ${p.color}` : '1.5px solid var(--border)',
                    background: on ? `${typeof p.color === 'string' && p.color.startsWith('var') ? 'var(--g-50)' : p.color + '18'}` : 'var(--bg-sunken)',
                    color: on ? (typeof p.color === 'string' && p.color.startsWith('#') ? p.color : 'var(--g-600)') : 'var(--txt2)',
                    display:'flex', alignItems:'center', gap:6,
                  }}>
                  {p.id !== null && <div style={{ width:7, height:7, borderRadius:'50%', background: p.color }}/>}
                  {p.name || p.id}
                </button>
              );
            })}
          </div>
        )}

        {allPlots.length === 0 ? (
          <div style={{ textAlign:'center', padding:'60px 20px', color:'var(--txt3)' }}>
            <div style={{ fontSize:40, marginBottom:12 }}>🌱</div>
            <div style={{ fontSize:15, fontWeight:700, color:'var(--txt2)', marginBottom:8 }}>No plots yet</div>
            <div style={{ fontSize:13 }}>Add your first plot from My Plots to unlock analytics.</div>
          </div>
        ) : (
          <>
            {/* 1 — Harvest Forecast ──────────────────────────────── */}
            <Card title="Harvest Forecast" sub="Estimated harvest date, days remaining and maturity progress — computed from real GDD accumulation" delay={1}>
              <div style={{ display:'flex', flexWrap:'wrap', gap:14 }}>
                {selectedPlots.map(p => <HarvestCard key={p.id} plot={p} color={p.color}/>)}
              </div>
            </Card>

            {/* 2 — GDD Timeline ──────────────────────────────────── */}
            <Card title="Crop Growth Timeline" sub="GDD accumulated since planting date (from NASA POWER temperatures) mapped to the 7 maize growth stages" delay={2}>
              {selectedPlots.map(p => <GDDBar key={p.id} plot={p} color={p.color}/>)}
            </Card>

            {/* 3 — Plot Comparison (2+) ──────────────────────────── */}
            {selectedPlots.length >= 2 && (
              <Card title="Plot Comparison" sub="Side-by-side metrics across your selected plots" delay={3}>
                <div style={{ overflowX:'auto' }}>
                  <table style={{ width:'100%', borderCollapse:'collapse', fontSize:13 }}>
                    <thead>
                      <tr style={{ borderBottom:'1px solid var(--border)' }}>
                        {['Plot','Stage','GDD','Health','Moisture','Harvest in'].map(h => (
                          <th key={h} style={{ padding:'8px 12px', textAlign:'left', fontSize:11, textTransform:'uppercase', letterSpacing:'.05em', color:'var(--txt3)', fontWeight:700, whiteSpace:'nowrap' }}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {selectedPlots.map(p => {
                        const g = p.computed?.growth || {};
                        const a = p.computed?.agronomy || {};
                        const health = hi(a);
                        const moist = a.soilMoisture != null ? Math.round(a.soilMoisture*100) : null;
                        const days = p.computed?.harvest?.daysRemaining;
                        return (
                          <tr key={p.id} style={{ borderBottom:'1px solid var(--border)' }}>
                            <td style={{ padding:'10px 12px' }}>
                              <div style={{ display:'flex', alignItems:'center', gap:8 }}>
                                <div style={{ width:9, height:9, borderRadius:'50%', background: p.color, flexShrink:0 }}/>
                                <span style={{ fontWeight:700 }}>{p.name || p.id}</span>
                              </div>
                            </td>
                            <td style={{ padding:'10px 12px', color:'var(--txt2)' }}>{g.stage || '—'}</td>
                            <td style={{ padding:'10px 12px', fontWeight:600 }}>{a.cumulativeGdd?.toFixed(0) ?? '—'}</td>
                            <td style={{ padding:'10px 12px' }}>
                              <span style={{ color: health >= 70 ? 'var(--g-500)' : health >= 40 ? 'var(--gold-500)' : health != null ? 'var(--red-500)' : 'var(--txt3)', fontWeight:600 }}>
                                {health != null ? `${health}/100` : '—'}
                              </span>
                            </td>
                            <td style={{ padding:'10px 12px', color: moist != null && moist < 40 ? 'var(--gold-500)' : 'var(--txt2)' }}>
                              {moist != null ? `${moist}%` : '—'}
                            </td>
                            <td style={{ padding:'10px 12px', color: p.color, fontWeight:700 }}>
                              {days != null ? `${days}d` : '—'}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </Card>
            )}

            {/* 4 — Health Score History ──────────────────────────── */}
            <Card title="Health Score History" sub="Plot health (0–100) across all AI computation runs — see if your crop is improving or declining over time" delay={4}>
              <HealthChart selectedPlots={selectedPlots} />
            </Card>

            {/* 5 — Water Balance ─────────────────────────────────── */}
            <Card title="Water Balance" sub="Soil moisture level, today's evaporation vs rainfall, and moisture trend from past computation snapshots" delay={5}>
              <WaterBalanceSection selectedPlots={selectedPlots} />
            </Card>

            {/* 6 — Fertilization ─────────────────────────────────── */}
            <Card title="Fertilization Status" sub="Nitrogen need and recommended action — derived from your plot's growth stage and nitrogen level" delay={6}>
              <div style={{ display:'flex', flexDirection:'column', gap:10 }}>
                {selectedPlots.map(p => {
                  const f = p.computed?.fertilizationSchedule;
                  const g = p.computed?.growth || {};
                  return (
                    <div key={p.id} className="rc">
                      <div className={`rci ${f?.needsFertilization ? (f.urgency==='high'?'d':f.urgency==='medium'?'a':'g') : 'g'}`}>
                        <svg className="ic"><use href="#i-leaf" /></svg>
                      </div>
                      <div style={{ flex:1 }}>
                        <div className="rct" style={{ display:'flex', alignItems:'center', gap:8 }}>
                          <div style={{ width:8, height:8, borderRadius:'50%', background: p.color, flexShrink:0 }}/>
                          {p.name || p.id}
                          {g.stage && <span style={{ fontSize:11, color:'var(--txt3)' }}>· {g.stage}</span>}
                        </div>
                        <div className="rcd">
                          {f
                            ? (f.recommendedAction || f.reason || (f.needsFertilization ? 'Fertilization recommended.' : 'No fertilization needed at this stage.'))
                            : 'No data yet — complete the diagnostic step for this plot.'}
                        </div>
                      </div>
                      {f && (
                        <span className={`mbadge ${f.needsFertilization ? (f.urgency==='high'?'bd':f.urgency==='medium'?'bw':'bg') : 'bg'}`}>
                          {f.needsFertilization ? (f.urgency || 'Needed') : 'OK'}
                        </span>
                      )}
                    </div>
                  );
                })}
              </div>
            </Card>
          </>
        )}
      </div>
    </div>
  );
}
