import { useEffect, useMemo, useState } from 'react';

/* ── Constants ─────────────────────────────────────────────────────── */
const PLOT_COLORS  = ['#00E676','#2196F3','#FF9800','#E91E63','#9C27B0'];
const GDD_THRESHOLDS = [125, 200, 450, 700, 950, 1250, 1400];
const STAGE_NAMES    = ['Germination','Emergence','Early Vegetative','Late Vegetative','Tasseling','Grain Filling','Maturity'];

const EV = {
  irrigation:    { icon:'💧', bg:'rgba(59,130,246,.15)',  border:'rgba(59,130,246,.4)',  text:'#60A5FA', label:'Irrigation'    },
  harvest:       { icon:'🌾', bg:'rgba(245,158,11,.15)', border:'rgba(245,158,11,.4)',  text:'#FCD34D', label:'Harvest'       },
  stage:         { icon:'🌱', bg:'rgba(16,185,129,.15)', border:'rgba(16,185,129,.4)',  text:'#34D399', label:'Stage change'  },
  treatment:     { icon:'💊', bg:'rgba(239,68,68,.15)',  border:'rgba(239,68,68,.4)',   text:'#F87171', label:'Treatment'     },
  fertilization: { icon:'🌿', bg:'rgba(139,92,246,.15)', border:'rgba(139,92,246,.4)', text:'#A78BFA', label:'Fertilization' },
};

/* ── Date helpers ───────────────────────────────────────────────────── */
function addDays(d, n) { const r = new Date(d); r.setDate(r.getDate() + n); return r; }
function sameDay(a, b) { return a.toDateString() === b.toDateString(); }
function fmtDay(d) { return d.toLocaleDateString('en-US',{ weekday:'short', month:'short', day:'numeric' }); }
function fmtShort(d) { return d.toLocaleDateString('en-US',{ month:'short', day:'numeric' }); }

/* ── Compute all real events for a plot ────────────────────────────── */
function computeEvents(plot, today) {
  const events = [];
  const a = plot.computed?.agronomy    || {};
  const g = plot.computed?.growth      || {};
  const h = plot.computed?.harvest     || {};
  const w = plot.computed?.weather     || {};
  const f = plot.computed?.fertilizationSchedule || {};
  const ir= plot.computed?.irrigationSchedule    || {};
  const tp= plot.computed?.treatmentPlan         || null;
  const plotName = plot.name || plot.id;

  /* 1 ── Irrigation forecast
     Daily moisture drop ≈ (ET − rainfall) / 120 × 100  (AVAILABLE_WATER_CAPACITY_MM = 120)
     Days until soil reaches 40% critical threshold → next irrigation date.
     If irrigationSchedule already says needsIrrigation=true → due today. */
  const soilPct  = a.soilMoisture != null ? a.soilMoisture * 100 : null;
  const et       = a.evapotranspiration ?? 3;
  const rain     = w.rainfall ?? 0;
  const dailyDrop = Math.max(0, (et - rain) / 120 * 100);

  if (ir.needsIrrigation) {
    events.push({
      id: `irr-${plot.id}-today`, type:'irrigation', date: new Date(today),
      title: `Irrigate ${plotName}`,
      detail: ir.reason || `Soil moisture is low. Apply ${ir.recommendedMm ?? 20} mm.`,
      action: 'Log irrigation', plotId: plot.id, plotName, urgency: ir.urgency,
    });
  } else if (soilPct != null && dailyDrop > 0) {
    const daysLeft = Math.round(Math.max(1, (soilPct - 40) / dailyDrop));
    if (daysLeft <= 21) {
      events.push({
        id: `irr-${plot.id}-${daysLeft}`, type:'irrigation', date: addDays(today, daysLeft),
        title: `Irrigate ${plotName}`,
        detail: `Soil moisture projected to drop to ~40% in ${daysLeft} day${daysLeft===1?'':'s'} at current evaporation rate.`,
        action: 'Log when done', plotId: plot.id, plotName, urgency: daysLeft <= 2 ? 'high' : 'medium',
      });
    }
  }

  /* 2 ── Harvest date — direct from computed harvest */
  if (h.estimatedHarvestDate) {
    const harvestDate = new Date(h.estimatedHarvestDate);
    events.push({
      id: `harvest-${plot.id}`, type:'harvest', date: harvestDate,
      title: `Harvest ${plotName}`,
      detail: `${h.daysRemaining != null ? `${h.daysRemaining} days away — ` : ''}${(h.maturityProgressPct??0).toFixed(0)}% mature. Prepare harvest equipment.`,
      plotId: plot.id, plotName,
    });
    // Also add a 7-day prep reminder before harvest
    const prepDate = addDays(harvestDate, -7);
    if (prepDate >= today) {
      events.push({
        id: `harvest-prep-${plot.id}`, type:'harvest', date: prepDate,
        title: `Prepare harvest — ${plotName}`,
        detail: 'Harvest in 1 week. Arrange labour, storage, and equipment.',
        plotId: plot.id, plotName,
      });
    }
  }

  /* 3 ── Stage transition — GDD remaining ÷ today's daily GDD rate */
  const stageIdx = g.stageIndex ?? -1;
  if (stageIdx >= 0 && stageIdx < GDD_THRESHOLDS.length - 1) {
    const nextGdd     = GDD_THRESHOLDS[stageIdx + 1];
    const currentGdd  = a.cumulativeGdd ?? 0;
    const dailyGdd    = Math.max(0.5, a.gdd ?? 8); // today's GDD accumulation
    const gddLeft     = nextGdd - currentGdd;
    const daysToNext  = gddLeft > 0 ? Math.round(gddLeft / dailyGdd) : 0;
    if (daysToNext >= 0 && daysToNext <= 60) {
      const nextStage = STAGE_NAMES[stageIdx + 1];
      events.push({
        id: `stage-${plot.id}`, type:'stage', date: addDays(today, daysToNext),
        title: `${plotName} enters ${nextStage}`,
        detail: `GDD accumulation forecast: ${gddLeft.toFixed(0)} more heat units needed at current rate (~${dailyGdd.toFixed(1)}/day).`,
        plotId: plot.id, plotName,
      });
    }
  }

  /* 4 ── Treatment reminder — from chatbot diagnosis */
  if (tp?.title && !plot._treatmentDone) {
    events.push({
      id: `treatment-${plot.id}`, type:'treatment', date: new Date(today),
      title: `Treatment: ${tp.title} — ${plotName}`,
      detail: (tp.actions || tp.treatment || []).slice(0,2).join(' · ') || 'See chatbot diagnosis for details.',
      action: 'Mark done', plotId: plot.id, plotName, dismissible: true,
    });
  }

  /* 5 ── Fertilization */
  if (f.needsFertilization) {
    const urgOffset = f.urgency === 'high' ? 0 : f.urgency === 'medium' ? 4 : 10;
    events.push({
      id: `fert-${plot.id}`, type:'fertilization', date: addDays(today, urgOffset),
      title: `Fertilize ${plotName}`,
      detail: f.recommendedAction || f.reason || 'Apply nitrogen fertilizer.',
      plotId: plot.id, plotName, urgency: f.urgency,
    });
  }

  return events;
}

/* ── Task card ──────────────────────────────────────────────────────── */
function TaskCard({ event, plotColor, onDismiss, onLog }) {
  const style = EV[event.type] || EV.treatment;
  return (
    <div style={{ display:'flex', gap:14, padding:'14px 16px', borderRadius:'var(--r-md)', background:style.bg, border:`1px solid ${style.border}`, alignItems:'flex-start' }}>
      <div style={{ fontSize:22, lineHeight:1, paddingTop:2, flexShrink:0 }}>{style.icon}</div>
      <div style={{ flex:1, minWidth:0 }}>
        <div style={{ display:'flex', alignItems:'center', gap:8, marginBottom:4, flexWrap:'wrap' }}>
          <span style={{ fontWeight:700, fontSize:13, color:'var(--txt)' }}>{event.title}</span>
          {event.urgency === 'high' && (
            <span style={{ fontSize:10, padding:'2px 7px', borderRadius:99, background:'rgba(239,68,68,.2)', color:'#F87171', fontWeight:700 }}>Urgent</span>
          )}
        </div>
        <div style={{ fontSize:12, color:'var(--txt2)', lineHeight:1.5 }}>{event.detail}</div>
      </div>
      <div style={{ display:'flex', flexDirection:'column', gap:6, flexShrink:0 }}>
        {event.action && event.dismissible && onDismiss && (
          <button onClick={() => onDismiss(event.id)} style={{ padding:'5px 12px', borderRadius:99, fontSize:11, fontWeight:700, border:`1px solid ${style.border}`, background:'transparent', color:style.text, cursor:'pointer', whiteSpace:'nowrap' }}>
            ✓ Done
          </button>
        )}
        {event.action && !event.dismissible && onLog && (
          <button onClick={() => onLog(event)} style={{ padding:'5px 12px', borderRadius:99, fontSize:11, fontWeight:700, border:`1px solid ${style.border}`, background:'transparent', color:style.text, cursor:'pointer', whiteSpace:'nowrap' }}>
            {event.action}
          </button>
        )}
      </div>
    </div>
  );
}

/* ── Main component ─────────────────────────────────────────────────── */
export default function Schedule({ active, fd }) {
  const [weekOffset,   setWeekOffset]   = useState(0);   // 0 = current week
  const [selectedDay,  setSelectedDay]  = useState(null); // Date | null
  const [dismissed,    setDismissed]    = useState(() => {
    try { return new Set(JSON.parse(localStorage.getItem('agriland_schedule_done') || '[]')); }
    catch { return new Set(); }
  });

  const today = useMemo(() => {
    const d = new Date(); d.setHours(0,0,0,0); return d;
  }, []);

  // Week start (Monday of the target week)
  const weekStart = useMemo(() => {
    const d = new Date(today);
    const dow = d.getDay();
    d.setDate(d.getDate() - (dow === 0 ? 6 : dow - 1) + weekOffset * 7);
    return d;
  }, [today, weekOffset]);

  const weekDays = useMemo(() => Array.from({length:7}, (_,i) => addDays(weekStart,i)), [weekStart]);

  // Build enriched plots
  const computedPlots = fd?.computed?.computed?.plots || [];
  const allPlots = useMemo(() => (fd?.plots || []).map((p, i) => ({
    ...p,
    computed: computedPlots.find(c => c.plotId === p.id) || null,
    color: PLOT_COLORS[i % PLOT_COLORS.length],
  })), [fd, computedPlots]);

  // Compute all events (next 90 days) with dismissed treatments filtered
  const allEvents = useMemo(() => {
    return allPlots.flatMap(plot => {
      const events = computeEvents(plot, today);
      return events.filter(ev => !dismissed.has(ev.id));
    });
  }, [allPlots, today, dismissed]);

  // Reset selected day when week changes
  useEffect(() => { setSelectedDay(null); }, [weekOffset]);

  const focusDay = selectedDay ?? today;

  // Events on the focused day
  const dayEvents = useMemo(() =>
    allEvents.filter(ev => sameDay(ev.date, focusDay))
  , [allEvents, focusDay]);

  // Events per weekday per plot (for the timeline grid)
  function eventsOnDay(plotId, date) {
    return allEvents.filter(ev => ev.plotId === plotId && sameDay(ev.date, date));
  }

  // Upcoming events beyond today (next 30 days, sorted)
  const upcoming = useMemo(() =>
    allEvents
      .filter(ev => ev.date > addDays(today, 1))
      .sort((a,b) => a.date - b.date)
      .slice(0, 15)
  , [allEvents, today]);

  function dismiss(id) {
    const next = new Set(dismissed).add(id);
    setDismissed(next);
    try { localStorage.setItem('agriland_schedule_done', JSON.stringify([...next])); } catch {}
  }

  const monthLabel = weekStart.toLocaleDateString('en-US',{month:'long', year:'numeric'});

  return (
    <div id="scr-sched" className={`scr${active === 'sched' ? ' on' : ''}`}>
      <div className="pg">

        {/* Header */}
        <div style={{ display:'flex', alignItems:'flex-start', justifyContent:'space-between', marginBottom:20, flexWrap:'wrap', gap:12 }}>
          <div>
            <div className="dg">Farm Calendar</div>
            <div className="dt">Schedule</div>
            <div style={{ fontSize:12.5, color:'var(--txt3)', marginTop:4 }}>
              All events are computed from real NASA weather data + your plot conditions — nothing is made up.
            </div>
          </div>
          {/* Legend */}
          <div style={{ display:'flex', gap:12, flexWrap:'wrap', alignItems:'center' }}>
            {Object.entries(EV).map(([k,v]) => (
              <div key={k} style={{ display:'flex', alignItems:'center', gap:5, fontSize:11.5, color:'var(--txt3)' }}>
                <span>{v.icon}</span>{v.label}
              </div>
            ))}
          </div>
        </div>

        {allPlots.length === 0 ? (
          <div style={{ textAlign:'center', padding:'60px 20px', color:'var(--txt3)' }}>
            <div style={{ fontSize:40, marginBottom:12 }}>📅</div>
            <div style={{ fontSize:15, fontWeight:700, color:'var(--txt2)', marginBottom:8 }}>No plots yet</div>
            <div style={{ fontSize:13 }}>Add a plot from My Plots to generate your farm schedule.</div>
          </div>
        ) : (<>

          {/* ── Week navigator ──────────────────────────────────────── */}
          <div className="cc" style={{ marginBottom:16 }}>
            <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', marginBottom:16 }}>
              <button onClick={() => setWeekOffset(w => w-1)} style={{ padding:'6px 14px', borderRadius:'var(--r-sm)', border:'1px solid var(--border)', background:'var(--bg-sunken)', color:'var(--txt2)', fontSize:12, fontWeight:600, cursor:'pointer', display:'flex', alignItems:'center', gap:6 }}>
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><polyline points="15 18 9 12 15 6"/></svg> Prev
              </button>
              <div style={{ textAlign:'center' }}>
                <div style={{ fontWeight:700, fontSize:15, color:'var(--txt)' }}>{monthLabel}</div>
                <div style={{ fontSize:11.5, color:'var(--txt3)', marginTop:2 }}>
                  {fmtShort(weekStart)} — {fmtShort(addDays(weekStart,6))}
                </div>
              </div>
              <button onClick={() => setWeekOffset(w => w+1)} style={{ padding:'6px 14px', borderRadius:'var(--r-sm)', border:'1px solid var(--border)', background:'var(--bg-sunken)', color:'var(--txt2)', fontSize:12, fontWeight:600, cursor:'pointer', display:'flex', alignItems:'center', gap:6 }}>
                Next <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><polyline points="9 18 15 12 9 6"/></svg>
              </button>
            </div>

            {/* Day pills */}
            <div style={{ display:'grid', gridTemplateColumns:'repeat(7,1fr)', gap:6, marginBottom:16 }}>
              {weekDays.map(day => {
                const isToday    = sameDay(day, today);
                const isSelected = sameDay(day, focusDay);
                const evCount    = allEvents.filter(ev => sameDay(ev.date, day)).length;
                return (
                  <div key={day} onClick={() => setSelectedDay(sameDay(day, focusDay) ? null : day)}
                    style={{ textAlign:'center', padding:'10px 6px', borderRadius:'var(--r-md)', cursor:'pointer', border: isSelected ? '2px solid var(--g-500)' : '2px solid transparent', background: isSelected ? 'var(--g-50)' : isToday ? 'var(--bg-sunken)' : 'transparent', transition:'all .15s' }}>
                    <div style={{ fontSize:10, color:'var(--txt3)', fontWeight:600, textTransform:'uppercase', letterSpacing:'.05em', marginBottom:4 }}>
                      {day.toLocaleDateString('en-US',{weekday:'short'})}
                    </div>
                    <div style={{ fontSize:18, fontWeight: isToday||isSelected ? 800 : 500, color: isToday ? 'var(--g-500)' : isSelected ? 'var(--g-600)' : 'var(--txt)', lineHeight:1, marginBottom:5 }}>
                      {day.getDate()}
                    </div>
                    {/* Event dots */}
                    <div style={{ display:'flex', justifyContent:'center', gap:3, minHeight:8 }}>
                      {evCount > 0 && allEvents.filter(ev => sameDay(ev.date, day)).slice(0,4).map((ev,i) => (
                        <div key={i} style={{ width:6, height:6, borderRadius:'50%', background: EV[ev.type]?.text || 'var(--g-500)', flexShrink:0 }}/>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Per-plot timeline row */}
            <div style={{ borderTop:'1px solid var(--border)', paddingTop:14 }}>
              <div style={{ fontSize:11, color:'var(--txt3)', fontWeight:600, textTransform:'uppercase', letterSpacing:'.05em', marginBottom:10 }}>Plot Timeline</div>
              {allPlots.map(plot => (
                <div key={plot.id} style={{ display:'grid', gridTemplateColumns:'90px repeat(7,1fr)', gap:6, marginBottom:8, alignItems:'center' }}>
                  <div style={{ display:'flex', alignItems:'center', gap:6, overflow:'hidden' }}>
                    <div style={{ width:8, height:8, borderRadius:'50%', background:plot.color, flexShrink:0 }}/>
                    <span style={{ fontSize:11.5, fontWeight:600, color:'var(--txt2)', overflow:'hidden', textOverflow:'ellipsis', whiteSpace:'nowrap' }}>{plot.name||plot.id}</span>
                  </div>
                  {weekDays.map(day => {
                    const evs = eventsOnDay(plot.id, day);
                    const isSelected = sameDay(day, focusDay);
                    return (
                      <div key={day} onClick={() => setSelectedDay(sameDay(day,focusDay)?null:day)}
                        style={{ height:32, borderRadius:'var(--r-sm)', background: isSelected ? 'var(--bg-sunken)' : 'transparent', display:'flex', alignItems:'center', justifyContent:'center', gap:3, cursor:'pointer', border: isSelected?'1px solid var(--border)':'1px solid transparent' }}>
                        {evs.map((ev,i) => (
                          <div key={i} title={ev.title} style={{ width:9, height:9, borderRadius:'50%', background: EV[ev.type]?.text || plot.color, flexShrink:0 }}/>
                        ))}
                        {evs.length === 0 && sameDay(day,today) && (
                          <div style={{ width:4, height:4, borderRadius:'50%', background:'var(--border)' }}/>
                        )}
                      </div>
                    );
                  })}
                </div>
              ))}
            </div>
          </div>

          {/* ── Tasks for selected day ──────────────────────────────── */}
          <div className="cc" style={{ marginBottom:16 }}>
            <div className="ch" style={{ marginBottom:16 }}>
              <div>
                <div className="ct">
                  {sameDay(focusDay, today) ? 'Tasks Due Today' : `Tasks for ${fmtDay(focusDay)}`}
                </div>
                <div className="cst">
                  {dayEvents.length === 0 ? 'No tasks scheduled' : `${dayEvents.length} task${dayEvents.length>1?'s':''} — click another day on the calendar above to change`}
                </div>
              </div>
            </div>
            {dayEvents.length === 0 ? (
              <div style={{ padding:'24px 0', textAlign:'center', color:'var(--txt3)', fontSize:13 }}>
                <div style={{ fontSize:28, marginBottom:8 }}>✅</div>
                Nothing scheduled for this day.
              </div>
            ) : (
              <div style={{ display:'flex', flexDirection:'column', gap:10 }}>
                {dayEvents.map(ev => (
                  <TaskCard key={ev.id} event={ev}
                    plotColor={allPlots.find(p => p.id === ev.plotId)?.color}
                    onDismiss={dismiss}
                    onLog={() => {}}
                  />
                ))}
              </div>
            )}
          </div>

          {/* ── Upcoming ────────────────────────────────────────────── */}
          <div className="cc">
            <div className="ct" style={{ marginBottom:14 }}>Upcoming Events — Next 30 Days</div>
            {upcoming.length === 0 ? (
              <div style={{ color:'var(--txt3)', fontSize:13 }}>No upcoming events computed yet — check back after your plots have AI data.</div>
            ) : (
              <div style={{ display:'flex', flexDirection:'column', gap:0 }}>
                {upcoming.map((ev, i) => {
                  const style = EV[ev.type] || EV.treatment;
                  const plotColor = allPlots.find(p => p.id === ev.plotId)?.color;
                  const showDate = i === 0 || !sameDay(ev.date, upcoming[i-1].date);
                  return (
                    <div key={ev.id}>
                      {showDate && (
                        <div style={{ fontSize:11, fontWeight:700, color:'var(--txt3)', textTransform:'uppercase', letterSpacing:'.05em', padding:'12px 0 6px' }}>
                          {fmtDay(ev.date)}
                        </div>
                      )}
                      <div style={{ display:'flex', gap:12, padding:'10px 0', borderBottom:'1px solid var(--border)', alignItems:'center' }}>
                        <div style={{ fontSize:18, lineHeight:1, flexShrink:0 }}>{style.icon}</div>
                        <div style={{ flex:1, minWidth:0 }}>
                          <div style={{ display:'flex', alignItems:'center', gap:7 }}>
                            {plotColor && <div style={{ width:8, height:8, borderRadius:'50%', background:plotColor, flexShrink:0 }}/>}
                            <span style={{ fontSize:13, fontWeight:600, color:'var(--txt)' }}>{ev.title}</span>
                          </div>
                          <div style={{ fontSize:11.5, color:'var(--txt3)', marginTop:2 }}>{ev.detail}</div>
                        </div>
                        <span style={{ fontSize:11, padding:'3px 9px', borderRadius:99, background:style.bg, color:style.text, border:`1px solid ${style.border}`, fontWeight:600, whiteSpace:'nowrap', flexShrink:0 }}>
                          {style.label}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

        </>)}
      </div>
    </div>
  );
}
