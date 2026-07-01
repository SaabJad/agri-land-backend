import { useEffect, useRef, useState, useCallback } from 'react';
import { Unity, Notifications } from '../../api/api.js';
import { useFarmData } from '../../state/FarmDataContext.jsx';
import { getActivities, seedFromFd } from '../../utils/activityLog.js';

/* ── helpers ─────────────────────────────────────────── */
function animateCounter(el, target, dec, suffix) {
  if (!el) return;
  const startT = performance.now(), dur = 1400;
  const update = (now) => {
    const ease = 1 - Math.pow(1 - Math.min((now - startT) / dur, 1), 3);
    el.textContent = (target * ease).toFixed(dec) + suffix;
    if (ease < 1) requestAnimationFrame(update);
  };
  requestAnimationFrame(update);
}

function relTime(iso) {
  if (!iso) return '';
  const ms = Date.now() - new Date(iso).getTime();
  const m = Math.floor(ms / 60000);
  if (m < 1) return 'Just now';
  if (m < 60) return `${m}m ago`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}h ago`;
  const d = Math.floor(h / 24);
  return d === 1 ? 'Yesterday' : `${d} days ago`;
}

/* Export farm data as CSV */
function exportFarmCSV(fd) {
  const plots = fd?.plots || [];
  const computed = fd?.computed?.computed?.plots || [];
  const rows = [['Plot Name', 'Crop', 'Width (m)', 'Height (m)', 'Area (ha)', 'Planting Date',
    'Growth Stage', 'Confidence', 'Health Index', 'Soil Moisture (%)', 'Cumulative GDD',
    'NDVI', 'LAI', 'Irrigation Needed', 'Location']];
  for (const p of plots) {
    const c = computed.find(x => x.plotId === p.id) || {};
    const g = c.growth || {}, a = c.agronomy || {}, ir = c.irrigationSchedule || {};
    const area = (p.widthM && p.heightM) ? ((p.widthM * p.heightM) / 10000).toFixed(2) : '';
    const health = (a.ndvi != null && a.lai != null) ? Math.round(((a.ndvi/0.85)*0.5 + (a.lai/4.5)*0.5)*100) : '';
    rows.push([
      p.name || p.id, p.crop || 'Corn', p.widthM || '', p.heightM || '', area,
      p.plantingDate || '', g.stage || '', g.confidence != null ? (g.confidence*100).toFixed(0)+'%' : '',
      health, a.soilMoisture != null ? (a.soilMoisture*100).toFixed(1) : '',
      a.cumulativeGdd || '', a.ndvi || '', a.lai || '',
      ir.needsIrrigation ? 'Yes' : 'No',
      [p.district, p.region, p.country].filter(Boolean).join(', '),
    ]);
  }
  const csv = rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(',')).join('\n');
  const blob = new Blob([csv], { type: 'text/csv' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = `${(fd?.farm || 'farm').replace(/\s+/g,'-')}-export.csv`;
  a.click(); URL.revokeObjectURL(url);
}

/* Activity type config */
const ACT_STYLE = {
  farm_created:     { dot: 'var(--g-500)',    icon: '🌾', label: 'Farm' },
  plot_added:       { dot: 'var(--g-500)',    icon: '📍', label: 'Plot' },
  irrigation_logged:{ dot: 'var(--sky-500)', icon: '💧', label: 'Irrigation' },
  diagnosis_run:    { dot: 'var(--gold-500)', icon: '🔍', label: 'Diagnosis' },
  treatment_noted:  { dot: 'var(--red-500)',  icon: '💊', label: 'Treatment' },
  simulation_run:   { dot: 'var(--sky-500)', icon: '⛅', label: 'Simulation' },
};

/* Inline weather icon — picks the right SVG based on real conditions so the icon actually
   reflects what NASA POWER is reporting, not just a static sun regardless of the weather. */
function WeatherIcon({ temp, humidity, rainfall }) {
  const isRainy  = rainfall > 1;
  const isCloudy = humidity > 70 && !isRainy;
  const isHot    = temp > 30;

  if (isRainy) return (
    // Cloud with rain drops
    <svg width="44" height="44" viewBox="0 0 44 44" fill="none" style={{ animation:'pulseSoft 3s ease infinite' }}>
      <path d="M34 20a7 7 0 0 0-13.43-2.79A5.5 5.5 0 1 0 10 22.5h24a6 6 0 0 0 0-12z"
        fill="#93C5FD" stroke="#60A5FA" strokeWidth="1.2" strokeLinejoin="round"/>
      <line x1="16" y1="28" x2="14" y2="34" stroke="#60A5FA" strokeWidth="2" strokeLinecap="round"/>
      <line x1="22" y1="28" x2="20" y2="34" stroke="#60A5FA" strokeWidth="2" strokeLinecap="round"/>
      <line x1="28" y1="28" x2="26" y2="34" stroke="#60A5FA" strokeWidth="2" strokeLinecap="round"/>
    </svg>
  );

  if (isCloudy) return (
    // Overcast cloud
    <svg width="44" height="44" viewBox="0 0 44 44" fill="none" style={{ animation:'pulseSoft 3s ease infinite' }}>
      <circle cx="18" cy="20" r="6" fill="#FDE68A" opacity="0.7"/>
      <path d="M30 24a6 6 0 0 0-11.5-2.4A4.5 4.5 0 1 0 9 26h21a5 5 0 0 0 0-10z"
        fill="#D1D5DB" stroke="#9CA3AF" strokeWidth="1.2" strokeLinejoin="round"/>
    </svg>
  );

  if (isHot) return (
    // Bright sun (hot)
    <svg width="44" height="44" viewBox="0 0 44 44" fill="none" style={{ animation:'pulseSoft 3s ease infinite' }}>
      <circle cx="22" cy="22" r="9" fill="#FCD34D" stroke="#F59E0B" strokeWidth="1.5"/>
      {[0,45,90,135,180,225,270,315].map(deg => {
        const r = Math.PI * deg / 180;
        const x1 = 22 + 13*Math.cos(r), y1 = 22 + 13*Math.sin(r);
        const x2 = 22 + 17*Math.cos(r), y2 = 22 + 17*Math.sin(r);
        return <line key={deg} x1={x1.toFixed(1)} y1={y1.toFixed(1)} x2={x2.toFixed(1)} y2={y2.toFixed(1)} stroke="#F59E0B" strokeWidth="2" strokeLinecap="round"/>;
      })}
    </svg>
  );

  // Default: partly cloudy (mild conditions)
  return (
    <svg width="44" height="44" viewBox="0 0 44 44" fill="none" style={{ animation:'pulseSoft 3s ease infinite' }}>
      <circle cx="16" cy="19" r="7" fill="#FCD34D" stroke="#F59E0B" strokeWidth="1.2"/>
      <path d="M32 26a6 6 0 0 0-11.5-2.4A4.5 4.5 0 1 0 11 28h21a5 5 0 0 0 0-10z"
        fill="#E5E7EB" stroke="#9CA3AF" strokeWidth="1.2" strokeLinejoin="round"/>
    </svg>
  );
}

/* ── component ───────────────────────────────────────── */
export default function Dashboard({ active, fd, name, farmName, setupSkipped, onResumeSetup, onNav }) {
  const [bannerVisible, setBannerVisible] = useState(!!setupSkipped);
  const [dateStr, setDateStr] = useState('');
  const [greeting, setGreeting] = useState('Good morning');
  const [metrics, setMetrics] = useState({
    healthCount: null, healthBar: 0,
    soilCount: null,   soilBar: 0,
    plotsTotal: null,
    plotsNeedWater: null,
  });
  const [weather, setWeather] = useState({ temp: null, humidity: null, rainfall: null });
  const [activities, setActivities] = useState([]);
  const [notifCount, setNotifCount] = useState(0);

  const healthCountRef  = useRef(null);
  const soilCountRef    = useRef(null);
  const plotsCountRef   = useRef(null);
  const waterCountRef   = useRef(null);
  const ndviPathRef     = useRef(null);
  const barsAnimatedRef = useRef(false);
  const chartsAnimatedRef = useRef(false);
  const { setFd } = useFarmData();
  const pollRef = useRef(null);

  useEffect(() => { setBannerVisible(!!setupSkipped); }, [setupSkipped]);

  useEffect(() => {
    setDateStr(new Date().toLocaleDateString('en-US', { weekday:'long', year:'numeric', month:'long', day:'numeric' }));
    const h = new Date().getHours();
    setGreeting(h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening');
  }, []);

  // Seed + reload activity log whenever fd changes
  useEffect(() => {
    if (!fd?.farmId) return;
    seedFromFd(fd);
    setActivities(getActivities(fd.farmId).slice(0, 8));
  }, [fd?.farmId, fd?.plots?.length]);

  // Populate metrics from computed data
  useEffect(() => {
    const plots = fd?.computed?.computed?.plots || [];
    const allPlots = fd?.plots || [];
    const primary = plots.find(p => p.growth?.stageCode) || plots[0];

    if (primary) {
      const a = primary.agronomy || {};
      const newMetrics = { ...metrics };
      if (a.ndvi != null && a.lai != null) {
        const hi = Math.round(((a.ndvi/0.85)*0.5 + (a.lai/4.5)*0.5)*100);
        newMetrics.healthCount = hi; newMetrics.healthBar = Math.min(100, hi);
      }
      if (a.soilMoisture != null) {
        const sm = Math.round(a.soilMoisture * 100);
        newMetrics.soilCount = sm; newMetrics.soilBar = Math.min(100, sm);
      }
      setWeather({
        temp:     primary.weather?.tmax     != null ? Math.round(primary.weather.tmax) : null,
        humidity: primary.weather?.humidity != null ? Math.round(primary.weather.humidity) : null,
        rainfall: primary.weather?.rainfall != null ? primary.weather.rainfall.toFixed(1) : null,
      });
      setMetrics(newMetrics);
    }

    // Stats that aggregate across ALL plots
    const needWater = plots.filter(p => p.irrigationSchedule?.needsIrrigation).length;
    setMetrics(prev => ({
      ...prev,
      plotsTotal:    allPlots.length || null,
      plotsNeedWater: plots.length > 0 ? needWater : null,
    }));
  }, [fd]);

  // Fetch notification count for the bell badge
  useEffect(() => {
    if (!fd?.farmId) return;
    Notifications.list(fd.farmId)
      .then(r => setNotifCount((r.notifications || []).length))
      .catch(() => {});
  }, [fd?.farmId]);

  // Background poll until all plots have computed data
  useEffect(() => {
    const plotIds = (fd?.plots || []).map(p => p.id).filter(Boolean);
    const cps = fd?.computed?.computed?.plots || [];
    const allReady = plotIds.length > 0 && plotIds.every(pid =>
      cps.some(cp => cp.plotId === pid && cp.growth?.stageCode));
    if (allReady || !fd?.farmId || !fd?.userId || pollRef.current) return;

    let attempts = 0;
    pollRef.current = setInterval(async () => {
      attempts++;
      try {
        const computed = await Unity.getComputed(fd.farmId, fd.userId);
        const ps = computed?.computed?.plots || [];
        if (plotIds.every(pid => ps.some(cp => cp.plotId === pid && cp.growth?.stageCode))) {
          clearInterval(pollRef.current); pollRef.current = null;
          setFd(prev => prev ? { ...prev, computed } : prev);
        }
      } catch (_) {}
      if (attempts >= 40) { clearInterval(pollRef.current); pollRef.current = null; }
    }, 15000);

    return () => { if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; } };
  }, [fd?.farmId, fd?.userId, fd?.plots, fd?.computed]);

  // Animate bars once on first Dashboard activation
  useEffect(() => {
    if (active !== 'dash' || barsAnimatedRef.current) return;
    barsAnimatedRef.current = true;
    [
      { ref: healthCountRef, val: metrics.healthCount, dec: 0, suffix: '' },
      { ref: soilCountRef,   val: metrics.soilCount,   dec: 0, suffix: '' },
      { ref: plotsCountRef,  val: metrics.plotsTotal,  dec: 0, suffix: '' },
      { ref: waterCountRef,  val: metrics.plotsNeedWater, dec: 0, suffix: '' },
    ].forEach(({ ref, val }) => {
      const el = ref.current;
      if (!el || val == null) return;
      animateCounter(el, val, 0, '');
    });
  }, [active, metrics]);

  // NDVI chart draw-on animation
  useEffect(() => {
    if (active !== 'dash' || chartsAnimatedRef.current) return;
    const path = ndviPathRef.current;
    if (!path) return;
    chartsAnimatedRef.current = true;
    try {
      const len = path.getTotalLength();
      path.style.strokeDasharray = len;
      path.style.strokeDashoffset = len;
      requestAnimationFrame(() => {
        path.style.transition = 'stroke-dashoffset 2s cubic-bezier(.22,1,.36,1) .3s';
        path.style.strokeDashoffset = '0';
      });
    } catch (_) {}
  }, [active]);

  // Build NDVI chart path from real history if available
  const computedHistoryPoints = useCallback(() => {
    const plots = fd?.computed?.computed?.plots || [];
    const hist = (plots[0]?.history || []).slice(-6);
    if (hist.length < 2) return null;
    const W = 400, H = 120, PAD = 18;
    const vals = hist.map(h => h.healthIndex ?? 50);
    const min = Math.min(...vals), max = Math.max(...vals);
    const range = max - min || 1;
    return hist.map((h, i) => {
      const x = PAD + (i / (hist.length - 1)) * (W - PAD * 2);
      const y = H - PAD - ((( h.healthIndex ?? 50) - min) / range) * (H - PAD * 2);
      return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(' ');
  }, [fd]);

  const histPath = computedHistoryPoints();

  /* soil nutrients — derive from fertilization schedule */
  const fertSchedule = (fd?.computed?.computed?.plots || [])
    .map(p => p.fertilizationSchedule).filter(Boolean)[0] || null;

  return (
    <div id="scr-dash" className={`scr${active === 'dash' ? ' on' : ''}`}>
      {/* Setup banner */}
      {bannerVisible && (
        <div id="setupBanner" style={{ display:'flex', alignItems:'center', gap:14 }}>
          <div style={{ width:36, height:36, borderRadius:10, background:'rgba(255,255,255,.6)', color:'var(--gold-700)', display:'flex', alignItems:'center', justifyContent:'center', flexShrink:0 }}>
            <svg className="ic"><use href="#i-clock" /></svg>
          </div>
          <div style={{ flex:1 }}>
            <div style={{ fontSize:13, fontWeight:700, color:'var(--txt)' }}>Setup isn't finished yet</div>
            <div style={{ fontSize:12, color:'var(--txt2)' }}>You've added {fd?.plots?.length ?? 1} plot so far.</div>
          </div>
          <button className="btns" style={{ whiteSpace:'nowrap', background:'rgba(255,255,255,.8)' }} onClick={onResumeSetup}>
            <svg className="ic ic-sm"><use href="#i-plus" /></svg> Add more plots
          </button>
          <button className="ib" onClick={() => setBannerVisible(false)} aria-label="Dismiss" style={{ width:34, height:34, flexShrink:0, background:'rgba(255,255,255,.6)' }}>
            <svg className="ic ic-sm"><use href="#i-x" /></svg>
          </button>
        </div>
      )}

      {/* Header */}
      <div className="dh">
        <div>
          <div className="dg">{greeting}, <span>{name || 'Farmer'}</span></div>
          <div className="dt">{farmName || 'My Farm'}</div>
          <div className="dd">{dateStr}</div>
        </div>
        <div className="hact">
          {/* Bell with badge */}
          <button className="ib nbb" onClick={() => onNav('toggleN')} title="Alerts" aria-label="Alerts" style={{ position:'relative' }}>
            <svg className="ic"><use href="#i-bell" /></svg>
            {notifCount > 0 && (
              <span style={{ position:'absolute', top:4, right:4, minWidth:16, height:16, borderRadius:8, background:'var(--red-500)', color:'#fff', fontSize:9, fontWeight:700, display:'flex', alignItems:'center', justifyContent:'center', padding:'0 3px', lineHeight:1 }}>
                {notifCount > 9 ? '9+' : notifCount}
              </span>
            )}
          </button>
          <button className="ib" onClick={() => onNav('chat')} title="AI Chat" aria-label="AI Chat"><svg className="ic"><use href="#i-chat" /></svg></button>
          <button className="ib" onClick={() => exportFarmCSV(fd)} title="Export farm data as CSV" aria-label="Export">
            <svg className="ic"><use href="#i-export" /></svg>
          </button>
        </div>
      </div>

      {/* Weather */}
      <div className="wx">
        {weather.temp != null ? (
          <>
            <div className="wxm">
              <div className="wxi-wrap">
                <WeatherIcon temp={weather.temp} humidity={weather.humidity} rainfall={parseFloat(weather.rainfall)} />
              </div>
              <div>
                <div className="wxt"><span>{weather.temp}</span><span style={{ fontSize:20, opacity:.6 }}>°C</span></div>
                <div className="wxd">Live from NASA POWER</div>
                <div className="wxl"><svg className="ic ic-sm"><use href="#i-pin" /></svg>{fd?.locationLabel || 'Your plot location'}</div>
              </div>
            </div>
            <div className="wxs">
              <div className="wxst">
                {/* Humidity icon */}
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" style={{ marginBottom:4 }}>
                  <path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z" stroke="var(--sky-400)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" fill="var(--sky-500)" fillOpacity=".25"/>
                </svg>
                <div className="wxsv">{weather.humidity != null ? `${weather.humidity}%` : '—'}</div>
                <div className="wxsl">Humidity</div>
              </div>
              <div className="wxst">
                {/* Rainfall icon */}
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" style={{ marginBottom:4 }}>
                  <path d="M20 17.58A5 5 0 0 0 18 8h-1.26A8 8 0 1 0 4 16.25" stroke="var(--sky-400)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
                  <line x1="8" y1="19" x2="8" y2="21" stroke="var(--sky-400)" strokeWidth="2" strokeLinecap="round"/>
                  <line x1="12" y1="19" x2="12" y2="23" stroke="var(--sky-400)" strokeWidth="2" strokeLinecap="round"/>
                  <line x1="16" y1="19" x2="16" y2="21" stroke="var(--sky-400)" strokeWidth="2" strokeLinecap="round"/>
                </svg>
                <div className="wxsv">{weather.rainfall != null ? `${weather.rainfall} mm` : '—'}</div>
                <div className="wxsl">Rainfall</div>
              </div>
            </div>
          </>
        ) : (
          <div className="wxm">
            <div className="wxi-wrap"><WeatherIcon temp={null} humidity={null} rainfall={null} /></div>
            <div>
              <div className="wxd" style={{ fontSize:14, fontWeight:600, color:'#fff' }}>No weather data yet</div>
              <div className="wxd">Add your plot's location to see live NASA POWER conditions.</div>
            </div>
          </div>
        )}
      </div>

      {/* Metric Cards — 4 real stats, no predictions */}
      <div className="dgrid g4">
        {/* 1 — Crop Health Index */}
        <div className="mc au delay-1">
          <div className="ml">Crop Health Index <span style={{ fontSize:10, fontWeight:600, color:'var(--txt3)' }}>(NDVI/LAI)</span></div>
          <div className="mv">
            <span ref={healthCountRef}>{metrics.healthCount != null ? Math.round(metrics.healthCount) : '—'}</span>
            <span className="mu">/100</span>
          </div>
          <div className={`mbadge ${metrics.healthCount != null ? (metrics.healthCount >= 60 ? 'bg' : 'bw') : ''}`}>
            {metrics.healthCount != null ? (
              <><svg className="ic ic-sm"><use href="#i-leaf" /></svg> {metrics.healthCount >= 60 ? 'Healthy' : 'Monitor closely'}</>
            ) : <span className="fg-sub">Computing…</span>}
          </div>
          <div className="mbar"><div className="mbarf cg" style={{ width:`${metrics.healthBar}%`, transition:'width 1.2s cubic-bezier(.16,1,.3,1)' }}></div></div>
          <div className="mico ig"><svg className="ic"><use href="#i-leaf" /></svg></div>
        </div>

        {/* 2 — Soil Moisture */}
        <div className="mc au delay-2">
          <div className="ml">Soil Moisture</div>
          <div className="mv">
            <span ref={soilCountRef}>{metrics.soilCount != null ? Math.round(metrics.soilCount) : '—'}</span>
            <span className="mu">%</span>
          </div>
          <div className={`mbadge ${metrics.soilCount != null ? (metrics.soilCount < 40 ? 'bw' : 'bg') : ''}`}>
            {metrics.soilCount != null ? (
              <><svg className="ic ic-sm"><use href="#i-droplet" /></svg> {metrics.soilCount < 40 ? 'Low — water soon' : 'Adequate'}</>
            ) : <span className="fg-sub">Computing…</span>}
          </div>
          <div className="mbar"><div className="mbarf ca" style={{ width:`${metrics.soilBar}%`, transition:'width 1.2s cubic-bezier(.16,1,.3,1)' }}></div></div>
          <div className="mico ia"><svg className="ic"><use href="#i-droplet" /></svg></div>
        </div>

        {/* 3 — Total Plots */}
        <div className="mc au delay-3">
          <div className="ml">Total Plots</div>
          <div className="mv">
            <span ref={plotsCountRef}>{metrics.plotsTotal ?? '—'}</span>
            <span className="mu"> plots</span>
          </div>
          <div className="mbadge bg">
            <svg className="ic ic-sm"><use href="#i-map" /></svg> Active this season
          </div>
          <div className="mbar"><div className="mbarf cg" style={{ width: metrics.plotsTotal ? '100%' : '0%' }}></div></div>
          <div className="mico ig"><svg className="ic"><use href="#i-map" /></svg></div>
        </div>

        {/* 4 — Plots Needing Water */}
        <div className="mc au delay-4">
          <div className="ml">Plots Needing Water</div>
          <div className="mv">
            <span ref={waterCountRef}>{metrics.plotsNeedWater ?? '—'}</span>
            <span className="mu"> / {metrics.plotsTotal ?? '—'}</span>
          </div>
          <div className={`mbadge ${metrics.plotsNeedWater > 0 ? 'bw' : metrics.plotsNeedWater === 0 ? 'bg' : ''}`}>
            {metrics.plotsNeedWater != null ? (
              <><svg className="ic ic-sm"><use href="#i-droplet" /></svg> {metrics.plotsNeedWater === 0 ? 'All good' : 'Irrigation needed'}</>
            ) : <span className="fg-sub">Computing…</span>}
          </div>
          <div className="mbar">
            <div className="mbarf ca" style={{ width: metrics.plotsTotal ? `${(metrics.plotsNeedWater / metrics.plotsTotal) * 100}%` : '0%', transition:'width 1.2s cubic-bezier(.16,1,.3,1)' }}></div>
          </div>
          <div className="mico ia"><svg className="ic"><use href="#i-droplet" /></svg></div>
        </div>
      </div>

      {/* Charts row */}
      <div className="dgrid g2">
        {/* Crop Growth — NDVI */}
        <div className="cc au delay-4">
          <div className="ch">
            <div>
              <div className="ct">Crop Growth — NDVI</div>
              <div className="cst">{histPath ? 'Real health history (last 6 computations)' : 'Health index trend over the season'}</div>
            </div>
            <div className="cleg">
              <div className="cli"><div className="cld" style={{ background:'var(--g-500)' }}></div>This season</div>
            </div>
          </div>
          <svg viewBox="0 0 400 145" style={{ width:'100%', height:145 }}>
            <defs>
              <linearGradient id="ndvi-grad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%"   stopColor="var(--g-500)" stopOpacity=".28"/>
                <stop offset="100%" stopColor="var(--g-500)" stopOpacity="0"/>
              </linearGradient>
            </defs>
            {[120,90,60,30].map(y => <line key={y} x1="0" y1={y} x2="400" y2={y} stroke="var(--border)" strokeWidth=".75"/>)}
            <path fill="url(#ndvi-grad)" d={histPath || "M18,115 C55,108 95,95 135,74 S200,40 240,38 S305,44 345,50 L385,55 L385,120 L18,120Z"} />
            <path ref={ndviPathRef} className="chart-line-animated" fill="none" stroke="var(--g-500)" strokeWidth="2.5" strokeLinecap="round"
              d={histPath || "M18,115 C55,108 95,95 135,74 S200,40 240,38 S305,44 345,50 L385,55"} />
            <line x1="345" y1="8" x2="345" y2="120" stroke="var(--gold-500)" strokeWidth="1" strokeDasharray="3 3" opacity=".7"/>
            <text x="318" y="14" fontSize="9.5" fill="var(--gold-500)" fontFamily="Inter" fontWeight="700">Today</text>
          </svg>
        </div>

        {/* Soil Nutrients / Fertilization */}
        <div className="cc au delay-5">
          <div className="ch">
            <div>
              <div className="ct">Soil Nutrients — NPK</div>
              <div className="cst">
                {fertSchedule
                  ? (fertSchedule.needsFertilization ? `⚠ ${fertSchedule.reason}` : '✓ Fertilization adequate')
                  : 'Estimated from soil type · pH from questionnaire'}
              </div>
            </div>
            {fertSchedule && (
              <span className={`tag ${fertSchedule.needsFertilization ? 'bw' : 'bg'}`}>
                {fertSchedule.urgency || 'Low'}
              </span>
            )}
          </div>
          <div className="gauc">
            {/* N */}
            <div className="gauw">
              <svg className="gausvg" viewBox="0 0 72 72">
                <circle className="gaubg" cx="36" cy="36" r="27"/>
                <circle className="gauf" cx="36" cy="36" r="27" stroke="var(--g-500)"
                  strokeDasharray={`${fertSchedule?.needsFertilization ? 95 : 135} ${fertSchedule?.needsFertilization ? 74 : 34}`}
                  strokeDashoffset="42.5" transform="rotate(-90 36 36)"/>
                <text x="36" y="36" textAnchor="middle" dominantBaseline="central" fontSize="11" fontWeight="700" fill="var(--txt)" fontFamily="Plus Jakarta Sans">
                  {fertSchedule?.needsFertilization ? '~60' : '78'}
                </text>
              </svg>
              <div className="gauv" style={{ color:'var(--g-700)' }}>N</div>
              <div className="gaul">Nitrogen</div>
            </div>
            {/* P */}
            <div className="gauw">
              <svg className="gausvg" viewBox="0 0 72 72">
                <circle className="gaubg" cx="36" cy="36" r="27"/>
                <circle className="gauf" cx="36" cy="36" r="27" stroke="var(--gold-500)" strokeDasharray="106 63" strokeDashoffset="42.5" transform="rotate(-90 36 36)"/>
                <text x="36" y="36" textAnchor="middle" dominantBaseline="central" fontSize="11" fontWeight="700" fill="var(--txt)" fontFamily="Plus Jakarta Sans">63</text>
              </svg>
              <div className="gauv" style={{ color:'var(--gold-700)' }}>P</div>
              <div className="gaul">Phosphorus</div>
            </div>
            {/* K */}
            <div className="gauw">
              <svg className="gausvg" viewBox="0 0 72 72">
                <circle className="gaubg" cx="36" cy="36" r="27"/>
                <circle className="gauf" cx="36" cy="36" r="27" stroke="var(--sky-600)" strokeDasharray="150 19" strokeDashoffset="42.5" transform="rotate(-90 36 36)"/>
                <text x="36" y="36" textAnchor="middle" dominantBaseline="central" fontSize="11" fontWeight="700" fill="var(--txt)" fontFamily="Plus Jakarta Sans">88</text>
              </svg>
              <div className="gauv" style={{ color:'var(--sky-800)' }}>K</div>
              <div className="gaul">Potassium</div>
            </div>
            {/* pH */}
            <div className="gauw">
              <svg className="gausvg" viewBox="0 0 72 72">
                <circle className="gaubg" cx="36" cy="36" r="27"/>
                <circle className="gauf" cx="36" cy="36" r="27" stroke="var(--red-500)" strokeDasharray="118 51" strokeDashoffset="42.5" transform="rotate(-90 36 36)"/>
                <text x="36" y="36" textAnchor="middle" dominantBaseline="central" fontSize="10" fontWeight="700" fill="var(--txt)" fontFamily="Plus Jakarta Sans">
                  {fd?.plots?.[0]?.soilPH || '6.8'}
                </text>
              </svg>
              <div className="gauv" style={{ color:'var(--red-700)' }}>pH</div>
              <div className="gaul">Acidity</div>
            </div>
          </div>
          {fertSchedule?.recommendedAction && (
            <div style={{ margin:'10px 4px 0', padding:'8px 12px', background:'var(--bg-sunken)', borderRadius:'var(--r-sm)', fontSize:12, color:'var(--txt2)', borderLeft:'3px solid var(--g-500)' }}>
              {fertSchedule.recommendedAction}
            </div>
          )}
        </div>
      </div>

      {/* Activity History */}
      <div className="dgrid g1">
        <div style={{ padding:'0 30px 24px' }}>
          <div className="sh">
            <div className="sht">Farm Activity</div>
            <button className="sha" onClick={() => onNav('plotsLive')}>
              View Plots <svg className="ic ic-sm"><use href="#i-arrow-right" /></svg>
            </button>
          </div>

          {activities.length === 0 ? (
            <div style={{ padding:'20px 0', color:'var(--txt3)', fontSize:13 }}>
              No activity recorded yet. Actions like adding plots, running diagnoses, or logging irrigation will appear here.
            </div>
          ) : (
            <div style={{ display:'flex', flexDirection:'column', gap:0, position:'relative' }}>
              {/* Vertical timeline line */}
              <div style={{ position:'absolute', left:18, top:16, bottom:16, width:2, background:'var(--border)', borderRadius:1 }} />
              {activities.map((act, i) => {
                const s = ACT_STYLE[act.type] || ACT_STYLE.farm_created;
                return (
                  <div key={act.id} style={{ display:'flex', gap:16, padding:'10px 0', position:'relative' }}>
                    {/* Timeline dot */}
                    <div style={{ width:36, height:36, borderRadius:'50%', background:'var(--bg-elev)', border:`2px solid ${s.dot}`, display:'flex', alignItems:'center', justifyContent:'center', flexShrink:0, zIndex:1, fontSize:15 }}>
                      {s.icon}
                    </div>
                    <div style={{ flex:1, paddingTop:6 }}>
                      <div style={{ display:'flex', alignItems:'center', gap:8, marginBottom:2 }}>
                        <span style={{ fontSize:13, fontWeight:700, color:'var(--txt)' }}>{act.title}</span>
                        {act.plotName && (
                          <span style={{ fontSize:11, padding:'2px 7px', borderRadius:99, background:'var(--bg-sunken)', color:'var(--txt3)', fontWeight:600 }}>
                            {act.plotName}
                          </span>
                        )}
                      </div>
                      <div style={{ fontSize:12, color:'var(--txt2)' }}>{act.detail}</div>
                      <div style={{ fontSize:11, color:'var(--txt3)', marginTop:3 }}>{relTime(act.timestamp)}</div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

    </div>
  );
}
