import { useState } from 'react';

/* Analytics — plot-level deep dive, deliberately distinct from the Dashboard which shows
   farm-level aggregates. Everything here is filterable per plot and answers the question
   "how is THIS specific plot doing?" rather than "how is the farm doing overall?"       */

const STAGE_GDD = [
  { code: 'GERMINATION',     label: 'Germ.',      gdd: 125  },
  { code: 'EMERGENCE',       label: 'Emerge',     gdd: 200  },
  { code: 'EARLY_VEGETATIVE',label: 'Early Veg',  gdd: 450  },
  { code: 'LATE_VEGETATIVE', label: 'Late Veg',   gdd: 700  },
  { code: 'TASSELING',       label: 'Tasseling',  gdd: 950  },
  { code: 'GRAIN_FILLING',   label: 'Grain Fill', gdd: 1250 },
  { code: 'MATURITY',        label: 'Maturity',   gdd: 1400 },
];
const GDD_MAX = 1400;

const PLOT_COLORS = ['#00E676','#2196F3','#FF9800','#E91E63','#9C27B0'];

function healthIndexFrom(agronomy) {
  if (!agronomy || agronomy.ndvi == null || agronomy.lai == null) return null;
  return Math.round(((agronomy.ndvi / 0.85) * 0.5 + (agronomy.lai / 4.5) * 0.5) * 100);
}

/* ── GDD Progress Bar for one plot ───────────────────────────────── */
function GDDTimeline({ plot, color }) {
  const gdd   = plot.computed?.agronomy?.cumulativeGdd ?? 0;
  const pct   = Math.min(100, (gdd / GDD_MAX) * 100);
  const harvest = plot.computed?.harvest;
  const stage = plot.computed?.growth?.stage || '—';

  return (
    <div style={{ marginBottom: 28 }}>
      {/* Plot header */}
      <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', marginBottom: 10 }}>
        <div style={{ display:'flex', alignItems:'center', gap: 10 }}>
          <div style={{ width:10, height:10, borderRadius:'50%', background: color, flexShrink:0 }}/>
          <span style={{ fontWeight:700, fontSize:14, color:'var(--txt)' }}>{plot.name || plot.id}</span>
          <span style={{ fontSize:12, padding:'2px 8px', borderRadius:99, background:'var(--bg-sunken)', color:'var(--txt3)' }}>{stage}</span>
        </div>
        <div style={{ fontSize:12, color:'var(--txt3)', textAlign:'right' }}>
          {harvest?.estimatedHarvestDate ? (
            <>
              <span style={{ color:'var(--g-400)', fontWeight:600 }}>
                {harvest.daysRemaining != null ? `${harvest.daysRemaining}d to harvest` : ''}
              </span>
              {harvest.estimatedHarvestDate && (
                <span style={{ marginLeft:8 }}>
                  {new Date(harvest.estimatedHarvestDate).toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'})}
                </span>
              )}
            </>
          ) : <span>Harvest date unknown</span>}
        </div>
      </div>

      {/* GDD bar */}
      <div style={{ position:'relative', height:28, background:'var(--bg-sunken)', borderRadius:14, overflow:'hidden' }}>
        {/* Filled portion */}
        <div style={{ position:'absolute', left:0, top:0, height:'100%', width:`${pct}%`, background:`linear-gradient(90deg,${color}66,${color})`, borderRadius:14, transition:'width 1.2s cubic-bezier(.16,1,.3,1)' }}/>
        {/* Stage boundary markers */}
        {STAGE_GDD.slice(0,-1).map(s => {
          const x = (s.gdd / GDD_MAX) * 100;
          return <div key={s.code} style={{ position:'absolute', top:0, left:`${x}%`, width:1.5, height:'100%', background:'var(--bg-card)', opacity:0.7 }}/>;
        })}
        {/* Current GDD label */}
        <div style={{ position:'absolute', top:0, left:`${Math.max(0, pct - 0.5)}%`, height:'100%', width:2, background:'#fff', opacity:0.9 }}/>
        <div style={{ position:'absolute', inset:0, display:'flex', alignItems:'center', paddingLeft:12, fontSize:11, fontWeight:700, color:'#fff', mixBlendMode:'difference' }}>
          {gdd.toFixed(0)} GDD · {pct.toFixed(0)}% to maturity
        </div>
      </div>

      {/* Stage labels below bar */}
      <div style={{ position:'relative', height:18, marginTop:4 }}>
        {STAGE_GDD.map(s => {
          const x = (s.gdd / GDD_MAX) * 100;
          return (
            <span key={s.code} style={{
              position:'absolute', left:`${x}%`, transform:'translateX(-50%)',
              fontSize:9, color: gdd >= s.gdd ? color : 'var(--txt3)',
              fontWeight: gdd >= s.gdd ? 700 : 400, whiteSpace:'nowrap',
            }}>{s.label}</span>
          );
        })}
      </div>

      {/* Maturity progress bar (compact) */}
      {harvest?.maturityProgressPct != null && (
        <div style={{ marginTop:4 }}>
          <div className="mbar" style={{ height:4 }}>
            <div className="mbarf cg" style={{ width:`${harvest.maturityProgressPct}%`, height:4 }}/>
          </div>
        </div>
      )}
    </div>
  );
}

/* ── Health History line chart ─────────────────────────────────────── */
function HealthHistoryChart({ selectedPlots }) {
  const plotsWithHistory = selectedPlots.filter(p => (p.computed?.history || []).length >= 2);
  if (plotsWithHistory.length === 0) return (
    <div style={{ padding:'20px 0', textAlign:'center', color:'var(--txt3)', fontSize:13 }}>
      No history yet — chart fills in after each AI computation run. Check back soon.
    </div>
  );

  const W = 560, H = 120, PAD_L = 32, PAD_R = 16, PAD_T = 12, PAD_B = 22;
  const toY = v => PAD_T + (H - PAD_T - PAD_B) - (Math.max(0,Math.min(100,v)) / 100) * (H - PAD_T - PAD_B);

  // Collect all dates across selected plots for x-axis
  const allDates = [...new Set(plotsWithHistory.flatMap(p => (p.computed?.history || []).map(h => h.date)))].sort();
  const toX = i => PAD_L + (allDates.length === 1 ? (W - PAD_L - PAD_R) / 2 : (i / (allDates.length - 1)) * (W - PAD_L - PAD_R));

  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width:'100%', height:H, overflow:'visible' }}>
      {/* Grid lines */}
      {[0,25,50,75,100].map(v => (
        <g key={v}>
          <line x1={PAD_L} y1={toY(v)} x2={W-PAD_R} y2={toY(v)} stroke="var(--border)" strokeWidth=".6"/>
          <text x={PAD_L-4} y={toY(v)+3.5} textAnchor="end" fontSize="8" fill="var(--txt3)" fontFamily="Inter">{v}</text>
        </g>
      ))}

      {plotsWithHistory.map((plot, pi) => {
        const color = PLOT_COLORS[pi % PLOT_COLORS.length];
        const hist = plot.computed.history;
        const pts = hist.map(h => {
          const di = allDates.indexOf(h.date);
          return [toX(di), toY(h.healthIndex ?? 0)];
        });
        const linePath = pts.map(([x,y],i) => `${i===0?'M':'L'}${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
        return (
          <g key={plot.id}>
            <path d={linePath} fill="none" stroke={color} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>
            {pts.map(([x,y], i) => (
              <circle key={i} cx={x} cy={y} r="4" fill={color} stroke="var(--bg-card)" strokeWidth="1.5"/>
            ))}
          </g>
        );
      })}

      {/* X-axis date labels (first + last) */}
      {allDates.length > 0 && (
        <>
          <text x={toX(0)} y={H} textAnchor="start" fontSize="8.5" fill="var(--txt3)" fontFamily="Inter">
            {new Date(allDates[0]).toLocaleDateString('en-US',{month:'short',day:'numeric'})}
          </text>
          <text x={toX(allDates.length-1)} y={H} textAnchor="end" fontSize="8.5" fill="var(--txt3)" fontFamily="Inter">
            Today
          </text>
        </>
      )}
    </svg>
  );
}

/* ── Main component ────────────────────────────────────────────────── */
export default function Analytics({ active, fd }) {
  const [selectedIds, setSelectedIds] = useState(null); // null = all

  const computedPlots = fd?.computed?.computed?.plots || [];
  const allPlots = (fd?.plots || []).map((p, pi) => ({
    ...p,
    computed: computedPlots.find(c => c.plotId === p.id) || null,
    color: PLOT_COLORS[pi % PLOT_COLORS.length],
  }));

  // Filtered plots based on selection
  const selectedPlots = selectedIds
    ? allPlots.filter(p => selectedIds.includes(p.id))
    : allPlots;

  function togglePlot(id) {
    if (!selectedIds) {
      setSelectedIds([id]);
    } else if (selectedIds.includes(id)) {
      const next = selectedIds.filter(i => i !== id);
      setSelectedIds(next.length === 0 ? null : next);
    } else {
      setSelectedIds([...selectedIds, id]);
    }
  }

  return (
    <div id="scr-analy" className={`scr${active === 'analy' ? ' on' : ''}`}>
      <div className="pg">
        <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', marginBottom:8 }}>
          <div>
            <div className="dg">Plot Intelligence</div>
            <div className="dt">Analytics</div>
          </div>
          {allPlots.length > 0 && (
            <div style={{ fontSize:11.5, color:'var(--txt3)' }}>
              {selectedIds ? `Showing ${selectedPlots.length} of ${allPlots.length} plot${allPlots.length>1?'s':''}` : 'Showing all plots'}
            </div>
          )}
        </div>

        {/* ── Plot filter ─────────────────────────────────────────── */}
        {allPlots.length > 1 && (
          <div style={{ display:'flex', gap:8, flexWrap:'wrap', marginBottom:24, padding:'12px 14px', background:'var(--bg-elev)', borderRadius:'var(--r-md)', border:'1px solid var(--border)' }}>
            <span style={{ fontSize:12, color:'var(--txt3)', alignSelf:'center', marginRight:4 }}>Filter:</span>
            <button
              onClick={() => setSelectedIds(null)}
              style={{
                padding:'5px 14px', borderRadius:99, fontSize:12, fontWeight:600, cursor:'pointer',
                border: !selectedIds ? '1.5px solid var(--g-500)' : '1.5px solid var(--border)',
                background: !selectedIds ? 'var(--g-50)' : 'var(--bg-sunken)',
                color: !selectedIds ? 'var(--g-600)' : 'var(--txt2)',
              }}>All Plots</button>
            {allPlots.map(p => {
              const on = selectedIds?.includes(p.id);
              return (
                <button key={p.id} onClick={() => togglePlot(p.id)} style={{
                  padding:'5px 14px', borderRadius:99, fontSize:12, fontWeight:600, cursor:'pointer',
                  border: on ? `1.5px solid ${p.color}` : '1.5px solid var(--border)',
                  background: on ? `${p.color}18` : 'var(--bg-sunken)',
                  color: on ? p.color : 'var(--txt2)',
                  display:'flex', alignItems:'center', gap:6,
                }}>
                  <div style={{ width:7, height:7, borderRadius:'50%', background: p.color }}/>
                  {p.name || p.id}
                </button>
              );
            })}
          </div>
        )}

        {allPlots.length === 0 ? (
          <div style={{ textAlign:'center', padding:'60px 0', color:'var(--txt3)' }}>
            <div style={{ fontSize:14, fontWeight:600, color:'var(--txt2)', marginBottom:8 }}>No plots yet</div>
            <div style={{ fontSize:13 }}>Add your first plot from the My Plots tab to see analytics here.</div>
          </div>
        ) : (
          <>
            {/* ── Section 1: GDD Progress Timeline ───────────────── */}
            <div className="cc au delay-1" style={{ marginBottom:16 }}>
              <div className="ch" style={{ marginBottom:20 }}>
                <div>
                  <div className="ct">Crop Growth Timeline</div>
                  <div className="cst">GDD accumulated vs the 1 400° target for full maize maturity — from real NASA POWER temperature data</div>
                </div>
              </div>
              {selectedPlots.map(p => (
                <GDDTimeline key={p.id} plot={p} color={p.color} />
              ))}
            </div>

            {/* ── Section 2: Plot Comparison (2+ plots) ──────────── */}
            {selectedPlots.length >= 2 && (
              <div className="cc au delay-2" style={{ marginBottom:16 }}>
                <div className="ct" style={{ marginBottom:14 }}>Plot Comparison</div>
                <div style={{ overflowX:'auto' }}>
                  <table style={{ width:'100%', borderCollapse:'collapse', fontSize:13 }}>
                    <thead>
                      <tr style={{ borderBottom:'1px solid var(--border)' }}>
                        {['Plot','Stage','Confidence','GDD','Health','Moisture','Days to Harvest'].map(h => (
                          <th key={h} style={{ padding:'8px 12px', textAlign:'left', fontSize:11, textTransform:'uppercase', letterSpacing:'.05em', color:'var(--txt3)', fontWeight:700 }}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {selectedPlots.map(p => {
                        const g = p.computed?.growth || {};
                        const a = p.computed?.agronomy || {};
                        const h = healthIndexFrom(a);
                        const moisture = a.soilMoisture != null ? Math.round(a.soilMoisture * 100) : null;
                        return (
                          <tr key={p.id} style={{ borderBottom:'1px solid var(--border)' }}>
                            <td style={{ padding:'10px 12px', fontWeight:700 }}>
                              <div style={{ display:'flex', alignItems:'center', gap:8 }}>
                                <div style={{ width:8, height:8, borderRadius:'50%', background: p.color }}/>
                                {p.name || p.id}
                              </div>
                            </td>
                            <td style={{ padding:'10px 12px', color:'var(--txt2)' }}>{g.stage || '—'}</td>
                            <td style={{ padding:'10px 12px', color: g.confidence >= 0.8 ? 'var(--g-500)' : 'var(--gold-500)' }}>
                              {g.confidence != null ? `${Math.round(g.confidence * 100)}%` : '—'}
                            </td>
                            <td style={{ padding:'10px 12px' }}>{a.cumulativeGdd?.toFixed(0) ?? '—'}</td>
                            <td style={{ padding:'10px 12px' }}>
                              <span style={{ color: h >= 70 ? 'var(--g-500)' : h >= 40 ? 'var(--gold-500)' : 'var(--red-500)' }}>
                                {h != null ? `${h}/100` : '—'}
                              </span>
                            </td>
                            <td style={{ padding:'10px 12px', color: moisture != null && moisture < 40 ? 'var(--gold-500)' : 'var(--txt2)' }}>
                              {moisture != null ? `${moisture}%` : '—'}
                            </td>
                            <td style={{ padding:'10px 12px', color:'var(--g-400)', fontWeight:600 }}>
                              {p.computed?.harvest?.daysRemaining != null ? `${p.computed.harvest.daysRemaining}d` : '—'}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* ── Section 3: Health Score History ────────────────── */}
            <div className="cc au delay-3" style={{ marginBottom:16 }}>
              <div className="ch" style={{ marginBottom:12 }}>
                <div>
                  <div className="ct">Health Score History</div>
                  <div className="cst">Real snapshots saved each time the AI runs — shows whether your crop is improving or declining</div>
                </div>
                <div style={{ display:'flex', gap:14 }}>
                  {selectedPlots.map((p, i) => (
                    <div key={p.id} style={{ display:'flex', alignItems:'center', gap:5, fontSize:11, color:'var(--txt3)' }}>
                      <div style={{ width:20, height:3, borderRadius:2, background: p.color }}/>
                      {p.name || p.id}
                    </div>
                  ))}
                </div>
              </div>
              <HealthHistoryChart selectedPlots={selectedPlots} />
            </div>

            {/* ── Section 4: Water Balance ────────────────────────── */}
            <div className="cc au delay-4" style={{ marginBottom:16 }}>
              <div className="ct" style={{ marginBottom:14 }}>Daily Water Balance</div>
              <div style={{ display:'grid', gridTemplateColumns:'repeat(auto-fill,minmax(260px,1fr))', gap:12 }}>
                {selectedPlots.map(p => {
                  const w = p.computed?.weather || {};
                  const a = p.computed?.agronomy || {};
                  const et = a.evapotranspiration;
                  const rain = w.rainfall;
                  const balance = (rain != null && et != null) ? (rain - et) : null;
                  return (
                    <div key={p.id} style={{ padding:'14px 16px', background:'var(--bg-sunken)', borderRadius:'var(--r-md)', border:'1px solid var(--border)' }}>
                      <div style={{ display:'flex', alignItems:'center', gap:8, marginBottom:12 }}>
                        <div style={{ width:8, height:8, borderRadius:'50%', background: p.color }}/>
                        <span style={{ fontWeight:700, fontSize:13 }}>{p.name || p.id}</span>
                      </div>
                      <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr 1fr', gap:8 }}>
                        {[
                          { label:'Rainfall', value: rain != null ? `${rain.toFixed(1)} mm` : '—', color:'var(--sky-400)' },
                          { label:'Evaporation', value: et != null ? `${et.toFixed(1)} mm` : '—', color:'var(--gold-400)' },
                          { label:'Balance', value: balance != null ? `${balance >= 0 ? '+' : ''}${balance.toFixed(1)} mm` : '—', color: balance == null ? 'var(--txt3)' : balance >= 0 ? 'var(--g-400)' : 'var(--red-400)' },
                        ].map(stat => (
                          <div key={stat.label} style={{ textAlign:'center' }}>
                            <div style={{ fontSize:16, fontWeight:700, color:stat.color }}>{stat.value}</div>
                            <div style={{ fontSize:10, color:'var(--txt3)', marginTop:3 }}>{stat.label}</div>
                          </div>
                        ))}
                      </div>
                      {balance != null && (
                        <div style={{ marginTop:10, fontSize:11.5, color: balance >= 0 ? 'var(--g-400)' : 'var(--gold-400)' }}>
                          {balance >= 0 ? '✓ Water surplus today' : '⚠ Evaporation exceeds rainfall — soil drying'}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            {/* ── Section 5: Fertilization Status ────────────────── */}
            <div className="cc au delay-5">
              <div className="ct" style={{ marginBottom:14 }}>Fertilization &amp; Nitrogen Status</div>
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
                          <div style={{ width:7, height:7, borderRadius:'50%', background: p.color, flexShrink:0 }}/>
                          {p.name || p.id}
                          {g.stage && <span style={{ fontSize:11, color:'var(--txt3)' }}>· {g.stage}</span>}
                        </div>
                        <div className="rcd">
                          {f ? (f.recommendedAction || f.reason || 'No action needed.') : 'No data yet — add your plot\'s planting date and location for a real recommendation.'}
                        </div>
                      </div>
                      {f && (
                        <span className={`mbadge ${f.needsFertilization ? (f.urgency==='high'?'bd':f.urgency==='medium'?'bw':'bg') : 'bg'}`}>
                          {f.needsFertilization ? f.urgency || 'needed' : 'OK'}
                        </span>
                      )}
                    </div>
                  );
                })}
                {selectedPlots.length === 0 && (
                  <div style={{ color:'var(--txt3)', fontSize:13 }}>Select a plot to see its fertilization status.</div>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
