import { useState } from 'react';

/* Analytics — plot-level intelligence. Farm-level aggregates live on the Dashboard;
   everything here answers "how is THIS specific plot doing and where is it heading?" */

// 7 stages in order — stageIndex from the backend maps to this
const STAGE_ORDER  = ['GERMINATION','EMERGENCE','EARLY_VEGETATIVE','LATE_VEGETATIVE','TASSELING','GRAIN_FILLING','MATURITY'];
const STAGE_LABELS = { GERMINATION:'Germ.',EMERGENCE:'Emerge',EARLY_VEGETATIVE:'Early Veg',LATE_VEGETATIVE:'Late Veg',TASSELING:'Tassel',GRAIN_FILLING:'Grain Fill',MATURITY:'Mature' };
const PLOT_COLORS  = ['#00E676','#2196F3','#FF9800','#E91E63','#9C27B0'];

function hi(a) {
  if (!a?.ndvi || a.lai == null) return null;
  return Math.round(((a.ndvi / 0.85) * 0.5 + (a.lai / 4.5) * 0.5) * 100);
}

/* ── Harvest Forecast ────────────────────────────────────────────── */
function HarvestCard({ plot, color }) {
  const h = plot.computed?.harvest || {};
  const g = plot.computed?.growth  || {};
  const a = plot.computed?.agronomy || {};
  const pct  = Math.min(100, Math.max(0, h.maturityProgressPct ?? (a.cumulativeGdd ? (a.cumulativeGdd / 1400) * 100 : 0)));
  const days = h.daysRemaining;
  const r = 40, circ = 2 * Math.PI * r;

  return (
    <div style={{ flex:'1 1 240px', minWidth:0, padding:'20px 22px', background:'var(--bg-elev)', borderRadius:'var(--r-lg)', border:'1px solid var(--border)', display:'flex', gap:20, alignItems:'center' }}>
      {/* Circular progress */}
      <div style={{ flexShrink:0 }}>
        <svg width={100} height={100} viewBox="0 0 100 100">
          <circle cx="50" cy="50" r={r} fill="none" stroke="var(--bg-sunken)" strokeWidth="8"/>
          <circle cx="50" cy="50" r={r} fill="none" stroke={color} strokeWidth="8"
            strokeLinecap="round"
            strokeDasharray={`${(pct/100)*circ} ${circ}`}
            transform="rotate(-90 50 50)"
            style={{ transition:'stroke-dasharray 1.4s cubic-bezier(.16,1,.3,1)' }}/>
          <text x="50" y="46" textAnchor="middle" fontSize="17" fontWeight="800" fill="var(--txt)" fontFamily="Inter">{pct.toFixed(0)}%</text>
          <text x="50" y="60" textAnchor="middle" fontSize="8" fill="var(--txt3)" fontFamily="Inter">MATURE</text>
        </svg>
      </div>
      <div style={{ flex:1, minWidth:0 }}>
        <div style={{ display:'flex', alignItems:'center', gap:7, marginBottom:8 }}>
          <div style={{ width:9, height:9, borderRadius:'50%', background:color, flexShrink:0 }}/>
          <span style={{ fontWeight:700, fontSize:14, color:'var(--txt)', overflow:'hidden', textOverflow:'ellipsis', whiteSpace:'nowrap' }}>{plot.name || plot.id}</span>
        </div>
        {days != null ? (
          <>
            <div style={{ fontSize:38, fontWeight:800, color, lineHeight:1, marginBottom:2 }}>
              {days}<span style={{ fontSize:14, fontWeight:500, color:'var(--txt3)', marginLeft:5 }}>days left</span>
            </div>
            <div style={{ fontSize:12, color:'var(--txt3)' }}>
              {h.estimatedHarvestDate
                ? `Est. harvest: ${new Date(h.estimatedHarvestDate).toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric'})}`
                : 'Estimating…'}
            </div>
          </>
        ) : (
          <div style={{ fontSize:12.5, color:'var(--txt3)', lineHeight:1.5 }}>
            {a.cumulativeGdd != null
              ? `${a.cumulativeGdd.toFixed(0)} heat units accumulated — harvest date pending more seasons data`
              : 'Set a planting date to unlock harvest forecast'}
          </div>
        )}
        {g.stage && (
          <div style={{ marginTop:8, fontSize:11.5, padding:'3px 10px', borderRadius:99, background:'var(--bg-sunken)', display:'inline-block', color:'var(--txt2)', fontWeight:600 }}>
            Now: {g.stage}
          </div>
        )}
      </div>
    </div>
  );
}

/* ── Crop Growth Timeline ────────────────────────────────────────── */
function GDDBar({ plot, color }) {
  const a    = plot.computed?.agronomy || {};
  const g    = plot.computed?.growth   || {};
  const h    = plot.computed?.harvest  || {};
  const gdd  = a.cumulativeGdd ?? 0;
  const pct  = Math.min(100, (gdd / 1400) * 100);
  const si   = g.stageIndex ?? -1;

  return (
    <div style={{ marginBottom:28 }}>
      {/* Row: plot name + harvest countdown */}
      <div style={{ display:'flex', justifyContent:'space-between', alignItems:'center', marginBottom:6 }}>
        <div style={{ display:'flex', alignItems:'center', gap:8 }}>
          <div style={{ width:9, height:9, borderRadius:'50%', background:color, flexShrink:0 }}/>
          <span style={{ fontWeight:700, fontSize:13 }}>{plot.name || plot.id}</span>
          {g.stage && (
            <span style={{ fontSize:11, padding:'2px 8px', borderRadius:99, background:'var(--bg-sunken)', color:'var(--txt3)' }}>
              {g.stage}
            </span>
          )}
        </div>
        {h.daysRemaining != null && (
          <span style={{ fontSize:12, color:'var(--txt3)' }}>
            Harvest in <strong style={{ color }}>{h.daysRemaining}d</strong>
          </span>
        )}
      </div>

      {/* Plain-language description */}
      <div style={{ fontSize:12, color:'var(--txt3)', marginBottom:10 }}>
        Your crop has absorbed <strong style={{ color }}>{pct.toFixed(0)}%</strong> of the total warmth needed to reach full maturity
        <span style={{ color:'var(--txt3)', opacity:.7 }}> ({gdd.toFixed(0)} / 1 400 heat units from NASA weather data)</span>
      </div>

      {/* Stage dots above bar */}
      <div style={{ display:'flex', justifyContent:'space-between', marginBottom:6 }}>
        {STAGE_ORDER.map((code, i) => {
          const reached  = i <= si;
          const isCurrent = i === si;
          return (
            <div key={code} style={{ display:'flex', flexDirection:'column', alignItems:'center', gap:3, flex:1 }}>
              <div style={{
                width: isCurrent ? 13 : 9, height: isCurrent ? 13 : 9, borderRadius:'50%',
                background: reached ? color : 'var(--border)',
                boxShadow: isCurrent ? `0 0 0 2.5px var(--bg-card), 0 0 0 4px ${color}` : 'none',
                transition:'all .3s',
              }}/>
              <span style={{ fontSize:8.5, color: reached ? color : 'var(--txt3)', fontWeight: isCurrent ? 700 : 400, textAlign:'center', lineHeight:1.2 }}>
                {STAGE_LABELS[code]}
              </span>
            </div>
          );
        })}
      </div>

      {/* Progress bar connecting the dots */}
      <div style={{ height:8, background:'var(--bg-sunken)', borderRadius:4, overflow:'hidden' }}>
        <div style={{ height:'100%', width:`${pct}%`, background:`linear-gradient(90deg,${color}60,${color})`, borderRadius:4, transition:'width 1.4s cubic-bezier(.16,1,.3,1)' }}/>
      </div>
    </div>
  );
}

/* ── Health Score History ────────────────────────────────────────── */
function HealthChart({ selectedPlots }) {
  const withData = selectedPlots.filter(p => (p.computed?.history || []).length >= 2);
  if (!withData.length) return (
    <div style={{ padding:'32px 0', textAlign:'center', color:'var(--txt3)', fontSize:13 }}>
      <div style={{ fontSize:32, marginBottom:8 }}>📈</div>
      Not enough history yet — revisit after 2+ AI computation runs.
    </div>
  );

  const W=560, H=170, PL=36, PR=80, PT=14, PB=28;  // PR=80 leaves room for plot name labels
  const cW = W-PL-PR, cH = H-PT-PB;
  const allDates = [...new Set(withData.flatMap(p => (p.computed.history||[]).map(h => h.date)))].sort();
  const xOf = i => PL + (allDates.length===1 ? cW/2 : (i/(allDates.length-1))*cW);
  const yOf = v => PT + cH - (Math.max(0,Math.min(100,v??0))/100)*cH;

  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width:'100%', height:H, display:'block', overflow:'visible' }}>
      <defs>
        {withData.map((p,i) => (
          <linearGradient key={p.id} id={`hg${i}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={p.color} stopOpacity=".22"/>
            <stop offset="100%" stopColor={p.color} stopOpacity="0"/>
          </linearGradient>
        ))}
      </defs>

      {/* Y gridlines + labels */}
      {[0,25,50,75,100].map(v => (
        <g key={v}>
          <line x1={PL} y1={yOf(v)} x2={W-PR} y2={yOf(v)} stroke="var(--border)" strokeWidth=".6"/>
          <text x={PL-5} y={yOf(v)+4} textAnchor="end" fontSize="9" fill="var(--txt3)" fontFamily="Inter">{v}</text>
        </g>
      ))}

      {/* Zone backgrounds */}
      <rect x={PL} y={PT}         width={cW} height={cH*.3} fill="rgba(34,197,94,.05)"/>
      <rect x={PL} y={PT+cH*.3}   width={cW} height={cH*.3} fill="rgba(234,179,8,.04)"/>
      <rect x={PL} y={PT+cH*.6}   width={cW} height={cH*.4} fill="rgba(239,68,68,.04)"/>

      {withData.map((p,i) => {
        const hist = p.computed.history;
        const pts  = hist.map(h => ({ x: xOf(allDates.indexOf(h.date)), y: yOf(h.healthIndex??0) }));
        if (pts.length < 2) return null;

        const linePath = pts.reduce((acc, pt, j) => {
          if (j===0) return `M${pt.x.toFixed(1)},${pt.y.toFixed(1)}`;
          const prev = pts[j-1], cpx = (prev.x+pt.x)/2;
          return `${acc} C${cpx.toFixed(1)},${prev.y.toFixed(1)} ${cpx.toFixed(1)},${pt.y.toFixed(1)} ${pt.x.toFixed(1)},${pt.y.toFixed(1)}`;
        }, '');
        const last = pts[pts.length-1];
        const areaPath = `${linePath} L${last.x.toFixed(1)},${PT+cH} L${pts[0].x.toFixed(1)},${PT+cH} Z`;

        return (
          <g key={p.id}>
            <path d={areaPath} fill={`url(#hg${i})`}/>
            <path d={linePath} fill="none" stroke={p.color} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>
            {pts.map((pt,j) => <circle key={j} cx={pt.x} cy={pt.y} r="4" fill={p.color} stroke="var(--bg-card)" strokeWidth="2"/>)}
            {/* Plot name label at end of line */}
            <rect x={last.x+8} y={last.y-10} width={Math.min(68, (p.name||'').length*6.5+8)} height={18} rx="9" fill={p.color} fillOpacity=".15"/>
            <text x={last.x+16} y={last.y+3} fontSize="10" fill={p.color} fontFamily="Inter" fontWeight="700">{p.name || p.id}</text>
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

/* ── Water Balance ───────────────────────────────────────────────── */
/* How it's calculated (not random):
   - Soil moisture: NASA POWER GWETROOT satellite/model root-zone soil moisture, 0–1 fraction
   - Evapotranspiration (ET): Hargreaves-style formula: 0.0135 × solar_radiation × (temp + 17.8) × humidity_factor / 2.45
   - Daily balance: today's rainfall (NASA PRECTOTCORR) minus today's ET
   - Soil moisture trend: history[] snapshots saved each time AI computation runs */
function WaterCard({ plot }) {
  const w    = plot.computed?.weather   || {};
  const a    = plot.computed?.agronomy  || {};
  const hist = (plot.computed?.history  || []).filter(h => h.soilMoisture != null);
  const rain = w.rainfall ?? null;
  const et   = a.evapotranspiration ?? null;
  const sm   = a.soilMoisture != null ? Math.round(a.soilMoisture*100) : null;
  const bal  = (rain != null && et != null) ? rain - et : null;
  const c    = plot.color;

  return (
    <div style={{ flex:'1 1 260px', minWidth:0, padding:'18px 20px', background:'var(--bg-elev)', borderRadius:'var(--r-lg)', border:'1px solid var(--border)' }}>
      {/* Plot header */}
      <div style={{ display:'flex', alignItems:'center', gap:8, marginBottom:14 }}>
        <div style={{ width:9, height:9, borderRadius:'50%', background:c }}/>
        <span style={{ fontWeight:700, fontSize:13 }}>{plot.name || plot.id}</span>
      </div>

      {/* Three key numbers */}
      <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr 1fr', gap:8, marginBottom:12 }}>
        {[
          { label:'Soil Moisture', value: sm != null ? `${sm}%` : '—', color: sm==null?'var(--txt3)':sm<40?'var(--red-400)':sm>70?'var(--sky-400)':'var(--g-400)', note:'NASA POWER' },
          { label:'Evaporation', value: et != null ? `${et.toFixed(1)} mm/d` : '—', color:'var(--gold-400)', note:'Hargreaves formula' },
          { label:'Rainfall', value: rain != null ? `${rain.toFixed(1)} mm` : '—', color:'var(--sky-400)', note:'NASA POWER' },
        ].map(s => (
          <div key={s.label} style={{ textAlign:'center', padding:'8px 4px', background:'var(--bg-sunken)', borderRadius:'var(--r-sm)' }}>
            <div style={{ fontSize:16, fontWeight:700, color:s.color, lineHeight:1 }}>{s.value}</div>
            <div style={{ fontSize:9.5, color:'var(--txt3)', marginTop:4, lineHeight:1.3 }}>{s.label}</div>
          </div>
        ))}
      </div>

      {/* Today's balance */}
      {bal != null && (
        <div style={{ display:'flex', alignItems:'center', gap:8, padding:'8px 12px', borderRadius:'var(--r-sm)', background: bal>=0?'rgba(34,197,94,.1)':'rgba(239,68,68,.1)', marginBottom:hist.length>=2?12:0 }}>
          <span style={{ fontSize:18 }}>{bal>=0?'💧':'🏜️'}</span>
          <span style={{ fontSize:12.5, color: bal>=0?'var(--g-400)':'var(--red-400)', fontWeight:600 }}>
            {bal>=0 ? `+${bal.toFixed(1)} mm water surplus today` : `${bal.toFixed(1)} mm water deficit today`}
          </span>
        </div>
      )}

      {/* Soil moisture trend from history snapshots */}
      {hist.length >= 2 && (() => {
        const vals = hist.map(h => Math.round(h.soilMoisture*100));
        const mn=Math.min(...vals), mx=Math.max(...vals), rng=mx-mn||1;
        const pts = vals.map((v,i) => `${((i/(vals.length-1))*100).toFixed(1)},${(100-((v-mn)/rng)*80).toFixed(1)}`).join(' ');
        return (
          <>
            <div style={{ fontSize:10.5, color:'var(--txt3)', marginBottom:4 }}>Soil moisture trend (past runs)</div>
            <svg viewBox="0 0 100 90" style={{ width:'100%', height:50, overflow:'visible' }} preserveAspectRatio="none">
              <polyline points={pts} fill="none" stroke="var(--sky-500)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>
              {vals.map((v,i) => (
                <circle key={i} cx={((i/(vals.length-1))*100).toFixed(1)} cy={(100-((v-mn)/rng)*80).toFixed(1)} r="3.5" fill="var(--sky-500)" stroke="var(--bg-elev)" strokeWidth="1.5"/>
              ))}
            </svg>
            <div style={{ display:'flex', justifyContent:'space-between', fontSize:9.5, color:'var(--txt3)' }}>
              <span>{vals[0]}%</span><span>Today: {vals[vals.length-1]}%</span>
            </div>
          </>
        );
      })()}
    </div>
  );
}

/* ── Main ────────────────────────────────────────────────────────── */
export default function Analytics({ active, fd }) {
  const [selectedIds, setSelectedIds] = useState(null);

  const computedPlots = fd?.computed?.computed?.plots || [];
  const allPlots = (fd?.plots || []).map((p,i) => ({
    ...p,
    computed: computedPlots.find(c => c.plotId === p.id) || null,
    color: PLOT_COLORS[i % PLOT_COLORS.length],
  }));

  const selectedPlots = selectedIds ? allPlots.filter(p => selectedIds.includes(p.id)) : allPlots;

  function togglePlot(id) {
    if (!selectedIds) { setSelectedIds([id]); return; }
    const next = selectedIds.includes(id) ? selectedIds.filter(i=>i!==id) : [...selectedIds, id];
    setSelectedIds(next.length ? next : null);
  }

  const Section = ({ title, sub, children, delay=1 }) => (
    <div className={`cc au delay-${delay}`} style={{ marginBottom:16 }}>
      <div className="ch" style={{ marginBottom:18, alignItems:'flex-start' }}>
        <div>
          <div className="ct">{title}</div>
          {sub && <div className="cst" style={{ marginTop:3 }}>{sub}</div>}
        </div>
      </div>
      {children}
    </div>
  );

  return (
    <div id="scr-analy" className={`scr${active==='analy'?' on':''}`}>
      <div className="pg">
        <div style={{ marginBottom:20 }}>
          <div className="dg">Plot Intelligence</div>
          <div className="dt">Analytics</div>
          <div style={{ fontSize:12.5, color:'var(--txt3)', marginTop:4 }}>
            All data is plot-level — different from the farm-level overview on the Dashboard.
          </div>
        </div>

        {/* Plot filter */}
        {allPlots.length > 1 && (
          <div style={{ display:'flex', gap:8, flexWrap:'wrap', marginBottom:20, padding:'10px 14px', background:'var(--bg-elev)', borderRadius:'var(--r-md)', border:'1px solid var(--border)', alignItems:'center' }}>
            <span style={{ fontSize:11, color:'var(--txt3)', fontWeight:600 }}>FILTER BY PLOT:</span>
            <button onClick={() => setSelectedIds(null)} style={{ padding:'5px 14px', borderRadius:99, fontSize:12, fontWeight:600, cursor:'pointer', border: !selectedIds?'1.5px solid var(--g-500)':'1.5px solid var(--border)', background: !selectedIds?'var(--g-50)':'var(--bg-sunken)', color: !selectedIds?'var(--g-600)':'var(--txt2)' }}>
              All Plots
            </button>
            {allPlots.map(p => {
              const on = selectedIds?.includes(p.id);
              return (
                <button key={p.id} onClick={() => togglePlot(p.id)} style={{ padding:'5px 14px', borderRadius:99, fontSize:12, fontWeight:600, cursor:'pointer', border: on?`1.5px solid ${p.color}`:'1.5px solid var(--border)', background: on?`${p.color}18`:'var(--bg-sunken)', color: on?p.color:'var(--txt2)', display:'flex', alignItems:'center', gap:6 }}>
                  <div style={{ width:7, height:7, borderRadius:'50%', background:p.color }}/>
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
        ) : (<>

          {/* 1 — Harvest Forecast */}
          <Section title="Harvest Forecast" sub="Estimated harvest date and days remaining — computed from real temperature accumulation since your planting date" delay={1}>
            <div style={{ display:'flex', flexWrap:'wrap', gap:14 }}>
              {selectedPlots.map(p => <HarvestCard key={p.id} plot={p} color={p.color}/>)}
            </div>
          </Section>

          {/* 2 — Crop Growth Timeline */}
          <Section title="Crop Growth Timeline" sub="How far along each plot is — based on the warmth (heat units) your crops have absorbed since planting, from real NASA weather data" delay={2}>
            {selectedPlots.map(p => <GDDBar key={p.id} plot={p} color={p.color}/>)}
          </Section>

          {/* 3 — Plot Comparison (2+ plots) */}
          {selectedPlots.length >= 2 && (
            <Section title="Plot Comparison" sub="Side-by-side metrics — quickly see which plot needs attention" delay={3}>
              <div style={{ overflowX:'auto' }}>
                <table style={{ width:'100%', borderCollapse:'collapse', fontSize:13 }}>
                  <thead>
                    <tr style={{ borderBottom:'1px solid var(--border)' }}>
                      {['Plot','Stage','Heat Units','Health','Moisture','Harvest in'].map(h => (
                        <th key={h} style={{ padding:'8px 12px', textAlign:'left', fontSize:11, textTransform:'uppercase', letterSpacing:'.05em', color:'var(--txt3)', fontWeight:700, whiteSpace:'nowrap' }}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {selectedPlots.map(p => {
                      const g=p.computed?.growth||{}, a=p.computed?.agronomy||{};
                      const health=hi(a), moist=a.soilMoisture!=null?Math.round(a.soilMoisture*100):null, days=p.computed?.harvest?.daysRemaining;
                      return (
                        <tr key={p.id} style={{ borderBottom:'1px solid var(--border)' }}>
                          <td style={{ padding:'10px 12px' }}>
                            <div style={{ display:'flex', alignItems:'center', gap:8 }}>
                              <div style={{ width:9, height:9, borderRadius:'50%', background:p.color, flexShrink:0 }}/>
                              <span style={{ fontWeight:700 }}>{p.name||p.id}</span>
                            </div>
                          </td>
                          <td style={{ padding:'10px 12px', color:'var(--txt2)' }}>{g.stage||'—'}</td>
                          <td style={{ padding:'10px 12px', fontWeight:600 }}>{a.cumulativeGdd?.toFixed(0)??'—'}</td>
                          <td style={{ padding:'10px 12px' }}>
                            <span style={{ color:health>=70?'var(--g-500)':health>=40?'var(--gold-500)':health!=null?'var(--red-500)':'var(--txt3)', fontWeight:600 }}>
                              {health!=null?`${health}/100`:'—'}
                            </span>
                          </td>
                          <td style={{ padding:'10px 12px', color:moist!=null&&moist<40?'var(--gold-500)':'var(--txt2)' }}>{moist!=null?`${moist}%`:'—'}</td>
                          <td style={{ padding:'10px 12px', color:p.color, fontWeight:700 }}>{days!=null?`${days}d`:'—'}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Section>
          )}

          {/* 4 — Health Score History */}
          <Section title="Health Score History" sub="0–100 score derived from NDVI and LAI (leaf density) — saved each time the AI runs. Each line is one plot." delay={4}>
            <HealthChart selectedPlots={selectedPlots}/>
          </Section>

          {/* 5 — Water Balance */}
          <Section title="Water Balance" sub="Soil moisture from NASA satellite data · Evaporation calculated using the Hargreaves formula · Balance = today's rainfall minus evaporation" delay={5}>
            <div style={{ display:'flex', flexWrap:'wrap', gap:14 }}>
              {selectedPlots.map(p => <WaterCard key={p.id} plot={{ ...p, color: p.color }}/>)}
            </div>
          </Section>

          {/* 6 — Fertilization */}
          <Section title="Fertilization Status" sub="Nitrogen requirement and recommended action — computed from your plot's current growth stage and the nitrogen level you reported" delay={6}>
            <div style={{ display:'flex', flexDirection:'column', gap:10 }}>
              {selectedPlots.map(p => {
                const f=p.computed?.fertilizationSchedule, g=p.computed?.growth||{};
                return (
                  <div key={p.id} className="rc">
                    <div className={`rci ${f?.needsFertilization?(f.urgency==='high'?'d':f.urgency==='medium'?'a':'g'):'g'}`}>
                      <svg className="ic"><use href="#i-leaf"/></svg>
                    </div>
                    <div style={{ flex:1 }}>
                      <div className="rct" style={{ display:'flex', alignItems:'center', gap:8 }}>
                        <div style={{ width:8, height:8, borderRadius:'50%', background:p.color, flexShrink:0 }}/>
                        {p.name||p.id}
                        {g.stage&&<span style={{ fontSize:11, color:'var(--txt3)' }}>· {g.stage}</span>}
                      </div>
                      <div className="rcd">
                        {f?(f.recommendedAction||f.reason||'No fertilization needed at this stage.')
                          :'Complete the AI diagnostic to get a fertilization recommendation.'}
                      </div>
                    </div>
                    {f&&<span className={`mbadge ${f.needsFertilization?(f.urgency==='high'?'bd':f.urgency==='medium'?'bw':'bg'):'bg'}`}>{f.needsFertilization?(f.urgency||'Needed'):'OK'}</span>}
                  </div>
                );
              })}
            </div>
          </Section>
        </>)}
      </div>
    </div>
  );
}
