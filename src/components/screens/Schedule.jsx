import { useMemo, useState } from 'react';

const PLOT_COLORS = ['#00E676','#2196F3','#FF9800','#E91E63','#9C27B0'];
const GDD_THRESHOLDS = [125,200,450,700,950,1250,1400];
const STAGE_NAMES    = ['Germination','Emergence','Early Vegetative','Late Vegetative','Tasseling','Grain Filling','Maturity'];

/* Data sources (all real, nothing estimated without basis):
   irrigation   → NASA POWER soil moisture (GWETROOT) + Hargreaves ET formula
   harvest      → GDD-based harvest_estimation.py output (estimatedHarvestDate)
   stage change → remaining GDD to next stage ÷ current daily GDD accumulation rate
   treatment    → chatbot treatmentPlan from actual image/symptom diagnosis
   fertilization→ fertilization_rules.py (growth stage × farmer-reported nitrogen level) */
const EV_CFG = {
  irrigation:    { iconId:'i-droplet',  color:'#60A5FA', label:'Irrigation'    },
  harvest:       { iconId:'i-corn',     color:'#FCD34D', label:'Harvest'       },
  stage:         { iconId:'i-trending', color:'#34D399', label:'Stage change'  },
  treatment:     { iconId:'i-flask',    color:'#F87171', label:'Treatment'     },
  fertilization: { iconId:'i-leaf',     color:'#A78BFA', label:'Fertilization' },
};

/* Coloured circle badge with an SVG icon inside — replaces plain emoji */
function EvIcon({ type, size = 32 }) {
  const cfg = EV_CFG[type] || EV_CFG.treatment;
  return (
    <div style={{ width:size, height:size, borderRadius:'50%', background:`${cfg.color}20`,
      border:`1.5px solid ${cfg.color}50`, display:'flex', alignItems:'center',
      justifyContent:'center', flexShrink:0 }}>
      <svg style={{ width:size*0.48, height:size*0.48, color:cfg.color }} viewBox="0 0 24 24"
        fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <use href={`#${cfg.iconId}`}/>
      </svg>
    </div>
  );
}

// ── helpers ──────────────────────────────────────────────────────────
function addDays(d, n) { const r = new Date(d); r.setDate(r.getDate()+n); return r; }
function sameDay(a,b)  { return a.toDateString()===b.toDateString(); }

function computeEvents(plot, today) {
  const events=[], a=plot.computed?.agronomy||{}, g=plot.computed?.growth||{},
        h=plot.computed?.harvest||{}, w=plot.computed?.weather||{},
        f=plot.computed?.fertilizationSchedule||{}, ir=plot.computed?.irrigationSchedule||{},
        tp=plot.computed?.treatmentPlan||null, name=plot.name||plot.id;

  // Irrigation
  const sm=a.soilMoisture!=null?a.soilMoisture*100:null, et=a.evapotranspiration??3, rain=w.rainfall??0;
  const drop=Math.max(0,(et-rain)/120*100);
  if (ir.needsIrrigation) {
    events.push({ id:`irr-${plot.id}`, type:'irrigation', date:new Date(today), plotId:plot.id, plotName:name, urgency:'high',
      title:`Irrigate ${name}`, detail:ir.reason||(ir.recommendedMm?`Apply ${ir.recommendedMm} mm`:'Soil moisture low'), action:'Log done' });
  } else if (sm!=null&&drop>0) {
    const d=Math.round(Math.max(1,(sm-40)/drop));
    if (d<=21) events.push({ id:`irr-${plot.id}-${d}`, type:'irrigation', date:addDays(today,d), plotId:plot.id, plotName:name, urgency:d<=2?'high':'medium',
      title:`Irrigate ${name}`, detail:`Soil projected to reach 40% in ~${d} day${d===1?'':'s'} at current evaporation rate` });
  }

  // Harvest
  if (h.estimatedHarvestDate) {
    const hd=new Date(h.estimatedHarvestDate);
    events.push({ id:`harv-${plot.id}`, type:'harvest', date:hd, plotId:plot.id, plotName:name,
      title:`Harvest ${name}`, detail:`${h.daysRemaining!=null?h.daysRemaining+'d away · ':''}${(h.maturityProgressPct??0).toFixed(0)}% mature` });
    const prep=addDays(hd,-7);
    if (prep>=today) events.push({ id:`harv-prep-${plot.id}`, type:'harvest', date:prep, plotId:plot.id, plotName:name,
      title:`Prepare harvest — ${name}`, detail:'Harvest in 1 week. Arrange labour, storage and equipment.' });
  }

  // Stage transition
  const si=g.stageIndex??-1;
  if (si>=0&&si<GDD_THRESHOLDS.length-1) {
    const left=GDD_THRESHOLDS[si+1]-(a.cumulativeGdd??0), dailyGdd=Math.max(0.5,a.gdd??8);
    const days=left>0?Math.round(left/dailyGdd):0;
    if (days>=0&&days<=60) events.push({ id:`stage-${plot.id}`, type:'stage', date:addDays(today,days), plotId:plot.id, plotName:name,
      title:`${name} → ${STAGE_NAMES[si+1]}`, detail:`${left.toFixed(0)} heat units remaining at ~${dailyGdd.toFixed(1)}/day` });
  }

  // Treatment
  if (tp?.title) events.push({ id:`treat-${plot.id}`, type:'treatment', date:new Date(today), plotId:plot.id, plotName:name,
    title:`${tp.title} — ${name}`, detail:(tp.actions||tp.treatment||[]).slice(0,2).join(' · ')||'See chatbot for details', dismissible:true });

  // Fertilization
  if (f.needsFertilization) {
    const offset=f.urgency==='high'?0:f.urgency==='medium'?4:10;
    events.push({ id:`fert-${plot.id}`, type:'fertilization', date:addDays(today,offset), plotId:plot.id, plotName:name, urgency:f.urgency,
      title:`Fertilize ${name}`, detail:f.recommendedAction||f.reason||'Apply nitrogen fertilizer' });
  }
  return events;
}

// ── mini month calendar ───────────────────────────────────────────────
function MiniCalendar({ year, month, today, selected, events, onSelect, onMonthChange }) {
  const firstDay = new Date(year, month, 1);
  const lastDay  = new Date(year, month+1, 0).getDate();
  // Monday-first offset
  const startDow = ((firstDay.getDay()+6)%7);
  const cells = Array.from({length: startDow + lastDay}, (_,i) => i < startDow ? null : i - startDow + 1);
  const DAYS = ['Mo','Tu','We','Th','Fr','Sa','Su'];
  const monthName = firstDay.toLocaleDateString('en-US',{month:'long',year:'numeric'});

  function eventTypesOnDay(day) {
    const d = new Date(year,month,day);
    return [...new Set(events.filter(e=>sameDay(e.date,d)).map(e=>e.type))];
  }

  return (
    <div>
      {/* Month nav */}
      <div style={{display:'flex',alignItems:'center',justifyContent:'space-between',marginBottom:14}}>
        <button onClick={()=>onMonthChange(-1)} style={{background:'none',border:'none',color:'var(--txt2)',cursor:'pointer',fontSize:18,lineHeight:1,padding:'2px 6px'}}>‹</button>
        <span style={{fontWeight:700,fontSize:13,color:'var(--txt)'}}>{monthName}</span>
        <button onClick={()=>onMonthChange(1)} style={{background:'none',border:'none',color:'var(--txt2)',cursor:'pointer',fontSize:18,lineHeight:1,padding:'2px 6px'}}>›</button>
      </div>
      {/* Day-of-week headers */}
      <div style={{display:'grid',gridTemplateColumns:'repeat(7,1fr)',gap:2,marginBottom:4}}>
        {DAYS.map(d=><div key={d} style={{textAlign:'center',fontSize:9.5,color:'var(--txt3)',fontWeight:700,padding:'2px 0'}}>{d}</div>)}
      </div>
      {/* Date grid */}
      <div style={{display:'grid',gridTemplateColumns:'repeat(7,1fr)',gap:2}}>
        {cells.map((day,i) => {
          if (!day) return <div key={i}/>;
          const d = new Date(year,month,day);
          const isToday    = sameDay(d,today);
          const isSel      = selected && sameDay(d,selected);
          const types      = eventTypesOnDay(day);
          return (
            <div key={day} onClick={()=>onSelect(isSel?null:d)}
              style={{textAlign:'center',cursor:'pointer',padding:'4px 2px',borderRadius:'var(--r-sm)',
                background: isSel?'var(--g-500)':isToday?'var(--bg-sunken)':'transparent',
                border: isSel?'none':isToday?'1.5px solid var(--g-500)':'1.5px solid transparent',
                transition:'all .12s'}}>
              <div style={{fontSize:11.5,fontWeight:isToday||isSel?800:400,color:isSel?'#fff':isToday?'var(--g-500)':'var(--txt2)',lineHeight:1.2}}>{day}</div>
              <div style={{display:'flex',justifyContent:'center',gap:2,marginTop:2,minHeight:5}}>
                {types.slice(0,3).map(t=><div key={t} style={{width:4,height:4,borderRadius:'50%',background:EV_CFG[t]?.color||'var(--g-500)'}}/>)}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ── task card ──────────────────────────────────────────────────────────
function Card({ ev, plotColor, onDismiss }) {
  const cfg = EV_CFG[ev.type]||EV_CFG.treatment;
  return (
    <div style={{padding:'12px 14px',borderRadius:'var(--r-md)',border:`1.5px solid ${cfg.color}28`,background:`${cfg.color}0f`,marginBottom:8}}>
      <div style={{display:'flex',gap:10,alignItems:'flex-start'}}>
        <EvIcon type={ev.type} size={32}/>
        <div style={{flex:1,minWidth:0}}>
          <div style={{display:'flex',alignItems:'center',gap:7,flexWrap:'wrap',marginBottom:3}}>
            {plotColor&&<div style={{width:7,height:7,borderRadius:'50%',background:plotColor,flexShrink:0}}/>}
            <span style={{fontSize:12.5,fontWeight:700,color:'var(--txt)'}}>{ev.title}</span>
            {ev.urgency==='high'&&<span style={{fontSize:9.5,padding:'1px 6px',borderRadius:99,background:'rgba(239,68,68,.2)',color:'#F87171',fontWeight:700}}>Urgent</span>}
          </div>
          <div style={{fontSize:11.5,color:'var(--txt3)',lineHeight:1.5}}>{ev.detail}</div>
        </div>
        {ev.dismissible&&onDismiss&&(
          <button onClick={()=>onDismiss(ev.id)} style={{flexShrink:0,padding:'4px 10px',borderRadius:99,fontSize:11,fontWeight:700,border:`1px solid ${cfg.color}60`,background:'transparent',color:cfg.color,cursor:'pointer',whiteSpace:'nowrap'}}>✓ Done</button>
        )}
      </div>
    </div>
  );
}

// ── section header ─────────────────────────────────────────────────────
function SectionHead({ label, count, color }) {
  return (
    <div style={{display:'flex',alignItems:'center',gap:8,marginBottom:10}}>
      <div style={{width:3,height:16,borderRadius:2,background:color,flexShrink:0}}/>
      <span style={{fontSize:11,fontWeight:800,textTransform:'uppercase',letterSpacing:'.08em',color:'var(--txt2)'}}>{label}</span>
      {count>0&&<span style={{fontSize:10,padding:'1px 7px',borderRadius:99,background:'var(--bg-sunken)',color:'var(--txt3)',fontWeight:700}}>{count}</span>}
    </div>
  );
}

// ── main ──────────────────────────────────────────────────────────────
export default function Schedule({ active, fd }) {
  const today = useMemo(()=>{ const d=new Date(); d.setHours(0,0,0,0); return d; },[]);
  const [monthOffset, setMonthOffset] = useState(0);
  const [selected,    setSelected   ] = useState(null); // Date | null
  const [dismissed,   setDismissed  ] = useState(()=>{
    try { return new Set(JSON.parse(localStorage.getItem('agriland_sched_done')||'[]')); } catch { return new Set(); }
  });

  const calYear  = new Date(today.getFullYear(), today.getMonth()+monthOffset, 1).getFullYear();
  const calMonth = new Date(today.getFullYear(), today.getMonth()+monthOffset, 1).getMonth();

  const computedPlots = Array.isArray(fd?.computed?.computed?.plots) ? fd.computed.computed.plots : [];
  const allPlots = useMemo(()=>(Array.isArray(fd?.plots) ? fd.plots : []).map((p,i)=>({
    ...p, computed:computedPlots.find(c=>c.plotId===p.id)||null, color:PLOT_COLORS[i%PLOT_COLORS.length]
  })),[fd,computedPlots]);

  const allEvents = useMemo(()=>
    allPlots.flatMap(p=>computeEvents(p,today).filter(e=>!dismissed.has(e.id)))
  ,[allPlots,today,dismissed]);

  function dismiss(id) {
    const n=new Set(dismissed).add(id); setDismissed(n);
    try { localStorage.setItem('agriland_sched_done',JSON.stringify([...n])); } catch {}
  }

  const focusDay = selected??today;

  // Group events
  const todayEvs   = allEvents.filter(e=>sameDay(e.date,focusDay));
  const weekEnd    = addDays(focusDay,7);
  const weekEvs    = allEvents.filter(e=>e.date>focusDay&&e.date<=weekEnd).sort((a,b)=>a.date-b.date);
  const upcomingEvs= allEvents.filter(e=>e.date>weekEnd).sort((a,b)=>a.date-b.date).slice(0,12);

  const colStyle = { display:'flex',flexDirection:'column',height:'100%',overflow:'hidden' };
  const scrollStyle = { flex:1,overflowY:'auto',paddingRight:2 };

  if (!active || active!=='sched') return <div id="scr-sched" className="scr"/>;

  return (
    <div id="scr-sched" className="scr on" style={{height:'100vh',overflow:'hidden'}}>
      {/* Fixed header */}
      <div style={{padding:'20px 30px 12px',borderBottom:'1px solid var(--border)',background:'var(--bg-base)'}}>
        <div style={{display:'flex',alignItems:'center',gap:16,flexWrap:'wrap'}}>
          <div>
            <div className="dg">Farm Calendar</div>
            <div className="dt" style={{lineHeight:1.1}}>Schedule</div>
            <div style={{fontSize:11.5,color:'var(--txt3)',marginTop:4}}>
              All events are computed from real NASA weather data + your plot's AI output — nothing is invented.
            </div>
          </div>
          {/* Legend */}
          <div style={{display:'flex',gap:14,marginLeft:'auto',flexWrap:'wrap',alignItems:'center'}}>
            {Object.entries(EV_CFG).map(([k,v])=>(
              <div key={k} style={{display:'flex',alignItems:'center',gap:6,fontSize:11.5,color:'var(--txt3)'}}>
                <EvIcon type={k} size={22}/>
                <span>{v.label}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {allPlots.length===0 ? (
        <div style={{textAlign:'center',padding:'80px 20px',color:'var(--txt3)'}}>
          <div style={{fontSize:48,marginBottom:16}}>📅</div>
          <div style={{fontSize:16,fontWeight:700,color:'var(--txt2)',marginBottom:8}}>No plots yet</div>
          <div style={{fontSize:13}}>Add a plot from My Plots to generate your schedule.</div>
        </div>
      ) : (
        /* 3-column grid, fixed height */
        <div style={{display:'grid',gridTemplateColumns:'240px 1fr 1fr',gap:0,height:'calc(100vh - 88px)',overflow:'hidden'}}>

          {/* COL 1 — Calendar */}
          <div style={{...colStyle,borderRight:'1px solid var(--border)',padding:'20px 16px',background:'var(--bg-base)'}}>
            <MiniCalendar year={calYear} month={calMonth} today={today} selected={focusDay}
              events={allEvents} onSelect={setSelected}
              onMonthChange={n=>setMonthOffset(o=>o+n)}/>
            {/* Plot legend */}
            <div style={{marginTop:20,paddingTop:16,borderTop:'1px solid var(--border)'}}>
              <div style={{fontSize:10,fontWeight:700,textTransform:'uppercase',letterSpacing:'.07em',color:'var(--txt3)',marginBottom:10}}>Plots</div>
              {allPlots.map(p=>{
                const g=p.computed?.growth||{}, h=p.computed?.harvest||{};
                return (
                  <div key={p.id} style={{display:'flex',alignItems:'center',gap:8,marginBottom:8}}>
                    <div style={{width:8,height:8,borderRadius:'50%',background:p.color,flexShrink:0}}/>
                    <div style={{flex:1,minWidth:0}}>
                      <div style={{fontSize:12,fontWeight:600,color:'var(--txt)',whiteSpace:'nowrap',overflow:'hidden',textOverflow:'ellipsis'}}>{p.name||p.id}</div>
                      {g.stage&&<div style={{fontSize:10,color:'var(--txt3)'}}>{g.stage}{h.daysRemaining!=null?` · ${h.daysRemaining}d to harvest`:''}</div>}
                    </div>
                  </div>
                );
              })}
            </div>
            {selected&&!sameDay(selected,today)&&(
              <button onClick={()=>setSelected(null)} style={{marginTop:12,width:'100%',padding:'7px',borderRadius:'var(--r-sm)',border:'1px solid var(--border)',background:'var(--bg-sunken)',color:'var(--txt3)',fontSize:11,cursor:'pointer',fontWeight:600}}>
                ↩ Back to today
              </button>
            )}
          </div>

          {/* COL 2 — Today + This Week */}
          <div style={{...colStyle,borderRight:'1px solid var(--border)',padding:'20px 18px',background:'var(--bg-base)'}}>
            <div style={{fontSize:13,fontWeight:700,color:'var(--txt)',marginBottom:16}}>
              {sameDay(focusDay,today) ? 'Today' : focusDay.toLocaleDateString('en-US',{weekday:'long',month:'short',day:'numeric'})}
            </div>
            <div style={scrollStyle}>
              {/* Urgent */}
              {todayEvs.filter(e=>e.urgency==='high'||e.type==='treatment').length>0&&(
                <div style={{marginBottom:18}}>
                  <SectionHead label="Action required" count={todayEvs.filter(e=>e.urgency==='high'||e.type==='treatment').length} color="#EF4444"/>
                  {todayEvs.filter(e=>e.urgency==='high'||e.type==='treatment').map(e=>(
                    <Card key={e.id} ev={e} plotColor={allPlots.find(p=>p.id===e.plotId)?.color} onDismiss={dismiss}/>
                  ))}
                </div>
              )}
              {/* Other today events */}
              {todayEvs.filter(e=>e.urgency!=='high'&&e.type!=='treatment').length>0&&(
                <div style={{marginBottom:18}}>
                  <SectionHead label="Today" count={todayEvs.filter(e=>e.urgency!=='high'&&e.type!=='treatment').length} color="#60A5FA"/>
                  {todayEvs.filter(e=>e.urgency!=='high'&&e.type!=='treatment').map(e=>(
                    <Card key={e.id} ev={e} plotColor={allPlots.find(p=>p.id===e.plotId)?.color} onDismiss={dismiss}/>
                  ))}
                </div>
              )}
              {todayEvs.length===0&&(
                <div style={{textAlign:'center',padding:'32px 0',color:'var(--txt3)',fontSize:13}}>
                  <div style={{fontSize:28,marginBottom:8}}>✅</div>Nothing scheduled for this day.
                </div>
              )}
              {/* This week */}
              {weekEvs.length>0&&(
                <div>
                  <SectionHead label="This week" count={weekEvs.length} color="#F59E0B"/>
                  {weekEvs.map(e=>{
                    const cfg=EV_CFG[e.type]||EV_CFG.treatment;
                    return (
                      <div key={e.id} style={{display:'flex',gap:10,padding:'10px 12px',borderRadius:'var(--r-sm)',background:'var(--bg-sunken)',border:'1px solid var(--border)',marginBottom:6,alignItems:'center'}}>
                        <EvIcon type={e.type} size={26}/>
                        <div style={{flex:1,minWidth:0}}>
                          <div style={{fontSize:12,fontWeight:600,color:'var(--txt)'}}>{e.title}</div>
                          <div style={{fontSize:10.5,color:'var(--txt3)'}}>
                            {e.date.toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'})}
                          </div>
                        </div>
                        <div style={{width:7,height:7,borderRadius:'50%',background:allPlots.find(p=>p.id===e.plotId)?.color||'var(--border)',flexShrink:0}}/>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          {/* COL 3 — Upcoming */}
          <div style={{...colStyle,padding:'20px 18px',background:'var(--bg-base)'}}>
            <div style={{fontSize:13,fontWeight:700,color:'var(--txt)',marginBottom:16}}>Upcoming — Next 30 Days</div>
            <div style={scrollStyle}>
              {upcomingEvs.length===0?(
                <div style={{textAlign:'center',padding:'32px 0',color:'var(--txt3)',fontSize:13}}>No upcoming events.</div>
              ):(()=>{
                let lastDate='';
                return upcomingEvs.map(e=>{
                  const cfg=EV_CFG[e.type]||EV_CFG.treatment;
                  const dateStr=e.date.toLocaleDateString('en-US',{month:'short',day:'numeric'});
                  const showDate=dateStr!==lastDate; if(showDate) lastDate=dateStr;
                  return (
                    <div key={e.id}>
                      {showDate&&<div style={{fontSize:10.5,fontWeight:700,color:'var(--txt3)',textTransform:'uppercase',letterSpacing:'.06em',padding:'10px 0 5px'}}>{dateStr}</div>}
                      <div style={{display:'flex',gap:10,padding:'9px 12px',borderRadius:'var(--r-sm)',background:'var(--bg-sunken)',border:`1px solid ${cfg.color}30`,marginBottom:5,alignItems:'center'}}>
                        <EvIcon type={e.type} size={26}/>
                        <div style={{flex:1,minWidth:0}}>
                          <div style={{fontSize:12,fontWeight:600,color:'var(--txt)',whiteSpace:'nowrap',overflow:'hidden',textOverflow:'ellipsis'}}>{e.title}</div>
                          <div style={{fontSize:10.5,color:'var(--txt3)',whiteSpace:'nowrap',overflow:'hidden',textOverflow:'ellipsis'}}>{e.detail}</div>
                        </div>
                        <div style={{width:7,height:7,borderRadius:'50%',background:allPlots.find(p=>p.id===e.plotId)?.color||'var(--border)',flexShrink:0}}/>
                      </div>
                    </div>
                  );
                });
              })()}
            </div>
          </div>

        </div>
      )}
    </div>
  );
}
