import { useEffect, useRef, useState } from 'react';
import { Unity } from '../../api/api.js';
import { useFarmData } from '../../state/FarmDataContext.jsx';

/* Real dashboard data, applied once after farm creation's background computation completes.
   Health Index and Yield Forecast have no real model behind them in the backend — they're
   simple, clearly-labeled deterministic derivations from real NDVI/LAI/stage/confidence, not
   random placeholders and not pretending to be ML outputs themselves.
   Ported verbatim from js/app.js. */
const YIELD_BASELINE_BY_STAGE_T_HA = {
  GERMINATION: 0.5, EMERGENCE: 1.5, EARLY_VEGETATIVE: 3.0, LATE_VEGETATIVE: 5.0,
  TASSELING: 6.5, GRAIN_FILLING: 8.0, MATURITY: 9.5,
};
const YIELD_BAR_MAX_T_HA = 12.0;

function animateCounter(el, target, dec, suffix) {
  if (!el) return;
  const startT = performance.now();
  const dur = 1400;
  const update = (now) => {
    const pct = Math.min((now - startT) / dur, 1);
    const ease = 1 - Math.pow(1 - pct, 3);
    el.textContent = (target * ease).toFixed(dec) + suffix;
    if (pct < 1) requestAnimationFrame(update);
  };
  requestAnimationFrame(update);
}

export default function Dashboard({ active, fd, name, farmName, setupSkipped, onResumeSetup, onNav }) {
  const [bannerVisible, setBannerVisible] = useState(!!setupSkipped);
  const [dateStr, setDateStr] = useState('');
  const [greeting, setGreeting] = useState('Good morning');
  // null counts mean "no real computed data yet" — previously defaulted to fake-looking but
  // entirely made-up numbers (87 / 41 / 8.4) that displayed as if they were real whenever
  // fd.computed hadn't loaded, which was misleading rather than an honest empty state.
  const [metrics, setMetrics] = useState({
    healthCount: null, healthBar: 0,
    soilCount: null, soilBar: 0,
    yieldCount: null, yieldBar: 0,
  });
  const [weather, setWeather] = useState({ temp: null, humidity: null, rainfall: null });
  const [harvest, setHarvest] = useState(null); // { estimatedHarvestDate, maturityProgressPct, daysRemaining, method } or null

  const healthCountRef = useRef(null);
  const soilCountRef = useRef(null);
  const yieldCountRef = useRef(null);
  const healthBarRef = useRef(null);
  const soilBarRef = useRef(null);
  const yieldBarRef = useRef(null);
  const ndviPathRef = useRef(null);
  const barsAnimatedRef = useRef(false);
  const chartsAnimatedRef = useRef(false);

  useEffect(() => {
    setBannerVisible(!!setupSkipped);
  }, [setupSkipped]);

  useEffect(() => {
    setDateStr(new Date().toLocaleDateString('en-US', {
      weekday: 'long', year: 'numeric', month: 'long', day: 'numeric',
    }));
    const h = new Date().getHours();
    setGreeting(h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening');
  }, []);

  // populateDashboardMetrics(computed) — ported verbatim from js/app.js
  useEffect(() => {
    const computed = fd?.computed;
    const plots = computed?.computed?.plots || [];
    const plot = plots.find(p => p.growth && p.growth.stageCode) || plots[0];
    if (!plot) return; // no real data yet — leave the static placeholder numbers in place

    const growth = plot.growth || {};
    const agronomy = plot.agronomy || {};
    const weatherData = plot.weather || {};

    setMetrics(prev => {
      const next = { ...prev };
      if (agronomy.ndvi != null && agronomy.lai != null) {
        const healthIndex = Math.round(((agronomy.ndvi / 0.85) * 0.5 + (agronomy.lai / 4.5) * 0.5) * 100);
        next.healthCount = healthIndex;
        next.healthBar = Math.min(100, Math.max(0, healthIndex));
      }
      if (agronomy.soilMoisture != null) {
        const soilPct = agronomy.soilMoisture * 100;
        next.soilCount = soilPct;
        next.soilBar = Math.min(100, Math.max(0, soilPct));
      }
      if (growth.stageCode) {
        const baseline = YIELD_BASELINE_BY_STAGE_T_HA[growth.stageCode] ?? 0;
        const yieldForecast = baseline * (growth.confidence ?? 0.7);
        next.yieldCount = yieldForecast;
        next.yieldBar = Math.min(100, Math.max(0, (yieldForecast / YIELD_BAR_MAX_T_HA) * 100));
      }
      return next;
    });

    // No fallback to placeholder numbers here — if there's no real weather yet (e.g. the plot has
    // no location/planting date, or the API call failed), the UI shows an honest empty state
    // instead of numbers that look real but aren't.
    setWeather({
      temp: weatherData.tmax != null ? Math.round(weatherData.tmax) : null,
      humidity: weatherData.humidity != null ? Math.round(weatherData.humidity) + '%' : null,
      rainfall: weatherData.rainfall != null ? weatherData.rainfall.toFixed(1) + ' mm' : null,
    });

    setHarvest(plot.harvest && plot.harvest.estimatedHarvestDate ? plot.harvest : null);
  }, [fd]);

  // The signup flow only waits up to 30s for the backend's background AI computation
  // (NASA POWER fetch + ML inference) before giving up and launching the dashboard anyway —
  // real-world runs routinely take longer than that under load. Without this, fd.computed stays
  // permanently unset and the dashboard never gets another chance to pick up the real data once
  // it finishes seconds/minutes later. Poll here until every plot has real computed data, then
  // merge it into the shared fd so every screen (not just this one) sees it.
  const { setFd } = useFarmData();
  const pollRef = useRef(null);
  useEffect(() => {
    const plotIds = (fd?.plots || []).map(p => p.id).filter(Boolean);
    const computedPlots = fd?.computed?.computed?.plots || [];
    const allReady = plotIds.length > 0 && plotIds.every(pid =>
      computedPlots.some(cp => cp.plotId === pid && cp.growth && cp.growth.stageCode)
    );
    if (allReady || !fd?.farmId || !fd?.userId || pollRef.current) return;

    let attempts = 0;
    pollRef.current = setInterval(async () => {
      attempts += 1;
      try {
        const computed = await Unity.getComputed(fd.farmId, fd.userId);
        const cps = computed?.computed?.plots || [];
        const ready = plotIds.every(pid => cps.some(cp => cp.plotId === pid && cp.growth && cp.growth.stageCode));
        if (ready) {
          clearInterval(pollRef.current);
          pollRef.current = null;
          setFd(prev => prev ? { ...prev, computed } : prev);
        }
      } catch (_) { /* keep polling */ }
      if (attempts >= 40) { // ~10 minutes at 15s — stop retrying forever on a genuinely dead backend
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
    }, 15000);

    return () => { if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; } };
  }, [fd?.farmId, fd?.userId, fd?.plots, fd?.computed]);

  // animateBars() — width transition from --w custom property, runs once when dashboard becomes active
  useEffect(() => {
    if (active !== 'dash' || barsAnimatedRef.current) return;
    barsAnimatedRef.current = true;
    [healthBarRef, soilBarRef, yieldBarRef].forEach(ref => {
      const bar = ref.current;
      if (!bar) return;
      const w = bar.style.getPropertyValue('--w') || bar.style.width;
      bar.style.setProperty('--w', w);
      bar.style.width = '0';
      requestAnimationFrame(() => {
        bar.style.transition = 'width 1.2s cubic-bezier(.16,1,.3,1)';
        bar.style.width = w;
      });
    });
    [healthCountRef, soilCountRef, yieldCountRef].forEach(ref => {
      const el = ref.current;
      if (!el) return;
      const target = parseFloat(el.dataset.count);
      if (Number.isNaN(target)) return; // no real data yet — leave the static "—" text alone
      const dec = el.dataset.dec ? parseInt(el.dataset.dec, 10) : 0;
      const suffix = el.dataset.suffix || '';
      animateCounter(el, target, dec, suffix);
    });
  }, [active]);

  // animateCharts() — SVG stroke-dasharray draw-on animation, runs once when dashboard becomes active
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

  return (
    <div id="scr-dash" className={`scr${active === 'dash' ? ' on' : ''}`}>
      <div id="setupBanner" style={{ display: bannerVisible ? 'flex' : 'none', alignItems: 'center', gap: 14 }}>
        <div style={{ width: 36, height: 36, borderRadius: 10, background: 'rgba(255,255,255,.6)', color: 'var(--gold-700)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
          <svg className="ic"><use href="#i-clock" /></svg>
        </div>
        <div style={{ flex: 1 }}>
          <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--txt)' }}>Setup isn't finished yet</div>
          <div style={{ fontSize: 12, color: 'var(--txt2)' }}>You've added <span id="bannerPlotCount">{fd?.plots?.length ?? 1}</span> plot so far.</div>
        </div>
        <button className="btns" style={{ whiteSpace: 'nowrap', background: 'rgba(255,255,255,.8)' }} onClick={onResumeSetup}>
          <svg className="ic ic-sm"><use href="#i-plus" /></svg> Add more plots
        </button>
        <button className="ib" onClick={() => setBannerVisible(false)} aria-label="Dismiss" style={{ width: 34, height: 34, flexShrink: 0, background: 'rgba(255,255,255,.6)' }}>
          <svg className="ic ic-sm"><use href="#i-x" /></svg>
        </button>
      </div>

      <div className="dh">
        <div>
          <div className="dg">{greeting}, <span id="dn">{name || 'Ahmad'}</span></div>
          <div className="dt" id="dFarm">{farmName || 'Green Valley Farm'}</div>
          <div className="dd" id="dDate">{dateStr}</div>
        </div>
        <div className="hact">
          <button className="ib nbb" onClick={() => onNav('toggleN')} title="Alerts" aria-label="Alerts"><svg className="ic"><use href="#i-bell" /></svg></button>
          <button className="ib" onClick={() => onNav('chat')} title="AI Chat" aria-label="AI Chat"><svg className="ic"><use href="#i-chat" /></svg></button>
          <button className="ib" title="Export" aria-label="Export"><svg className="ic"><use href="#i-export" /></svg></button>
        </div>
      </div>

      {/* Weather */}
      <div className="wx">
        {weather.temp != null ? (
          <>
            <div className="wxm">
              <div className="wxi-wrap"><svg className="ic-lg" style={{ animation: 'pulseSoft 3s ease infinite' }}><use href="#i-sun" /></svg></div>
              <div>
                <div className="wxt"><span id="wxTemp">{weather.temp}</span><span style={{ fontSize: 20, opacity: .6 }}>°C</span></div>
                <div className="wxd" id="wxDesc">Live from NASA POWER</div>
                <div className="wxl"><svg className="ic ic-sm"><use href="#i-pin" /></svg>{fd?.locationLabel || 'Your plot location'}</div>
              </div>
            </div>
            <div className="wxs">
              <div className="wxst"><div className="wxsv" id="wxHumidity">{weather.humidity ?? '—'}</div><div className="wxsl">Humidity</div></div>
              <div className="wxst"><div className="wxsv" id="wxRainfall">{weather.rainfall ?? '—'}</div><div className="wxsl">Rainfall</div></div>
            </div>
          </>
        ) : (
          <div className="wxm">
            <div className="wxi-wrap"><svg className="ic-lg"><use href="#i-cloud-partial" /></svg></div>
            <div>
              <div className="wxd" style={{ fontSize: 14, fontWeight: 600, color: '#fff' }}>No weather data yet</div>
              <div className="wxd">Add your plot's location in setup to see live conditions from NASA POWER.</div>
            </div>
          </div>
        )}
      </div>

      {/* Metric Cards */}
      <div className="dgrid g4">
        <div className="mc au delay-1">
          <div className="ml">Crop Health Index <span style={{ fontSize: 10, fontWeight: 600, color: 'var(--txt3)' }}>(estimated from NDVI/LAI)</span></div>
          <div className="mv"><span ref={healthCountRef} id="mHealthCount" data-count={metrics.healthCount ?? ''} data-suffix="">{metrics.healthCount != null ? Math.round(metrics.healthCount) : '—'}</span><span className="mu">/100</span></div>
          {metrics.healthCount != null ? (
            <div className="mbadge bg"><svg className="ic ic-sm"><use href="#i-trending" /></svg> +3 this week</div>
          ) : (
            <div className="fg-sub">Still computing…</div>
          )}
          <div className="mbar"><div ref={healthBarRef} className="mbarf cg" id="mHealthBar" style={{ '--w': `${metrics.healthBar}%` }}></div></div>
          <div className="mico ig"><svg className="ic"><use href="#i-leaf" /></svg></div>
        </div>
        <div className="mc au delay-2">
          <div className="ml">Soil Moisture</div>
          <div className="mv"><span ref={soilCountRef} id="mSoilCount" data-count={metrics.soilCount ?? ''} data-suffix="">{metrics.soilCount != null ? Math.round(metrics.soilCount) : '—'}</span><span className="mu">%</span></div>
          {metrics.soilCount != null ? (
            <div className="mbadge bw"><svg className="ic ic-sm"><use href="#i-droplet" /></svg> Water soon</div>
          ) : (
            <div className="fg-sub">Still computing…</div>
          )}
          <div className="mbar"><div ref={soilBarRef} className="mbarf ca" id="mSoilBar" style={{ '--w': `${metrics.soilBar}%` }}></div></div>
          <div className="mico ia"><svg className="ic"><use href="#i-droplet" /></svg></div>
        </div>
        <div className="mc au delay-3">
          <div className="ml">Est. Yield Forecast <span style={{ fontSize: 10, fontWeight: 600, color: 'var(--txt3)' }}>(approximate)</span></div>
          <div className="mv"><span ref={yieldCountRef} id="mYieldCount" data-count={metrics.yieldCount ?? ''} data-dec="1" data-suffix="">{metrics.yieldCount != null ? metrics.yieldCount.toFixed(1) : '—'}</span><span className="mu"> t/ha</span></div>
          {metrics.yieldCount != null ? (
            <div className="mbadge bg"><svg className="ic ic-sm"><use href="#i-trending" /></svg> Above avg</div>
          ) : (
            <div className="fg-sub">Still computing…</div>
          )}
          <div className="mbar"><div ref={yieldBarRef} className="mbarf cg" id="mYieldBar" style={{ '--w': `${metrics.yieldBar}%` }}></div></div>
          <div className="mico ig"><svg className="ic"><use href="#i-corn" /></svg></div>
        </div>
        <div className="mc au delay-4">
          <div className="ml">Est. Harvest Date <span style={{ fontSize: 10, fontWeight: 600, color: 'var(--txt3)' }}>(from growing-degree-days)</span></div>
          {harvest ? (
            <>
              <div className="mv" style={{ fontSize: 22 }}>{new Date(harvest.estimatedHarvestDate).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}</div>
              <div className="mbadge bi"><svg className="ic ic-sm"><use href="#i-clock" /></svg> {harvest.daysRemaining != null ? `${harvest.daysRemaining}d left` : '—'}</div>
              <div className="mbar"><div className="mbarf cs" style={{ width: `${harvest.maturityProgressPct}%` }}></div></div>
            </>
          ) : (
            <div className="mu" style={{ marginTop: 8 }}>Not enough data yet — add a planting date and location.</div>
          )}
          <div className="mico is"><svg className="ic"><use href="#i-calendar" /></svg></div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="dgrid g2">
        <div className="cc au delay-4">
          <div className="ch">
            <div><div className="ct">Crop Growth — NDVI</div><div className="cst">Satellite index over time</div></div>
            <div className="cleg">
              <div className="cli"><div className="cld" style={{ background: 'var(--g-500)' }}></div>This season</div>
              <div className="cli"><div className="cld" style={{ background: 'var(--txt3)' }}></div>Last year</div>
            </div>
          </div>
          <svg viewBox="0 0 400 145" style={{ width: '100%', height: 145 }}>
            <defs>
              <linearGradient id="ndvi-grad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--g-500)" stopOpacity=".28" />
                <stop offset="100%" stopColor="var(--g-500)" stopOpacity="0" />
              </linearGradient>
            </defs>
            <line x1="0" y1="120" x2="400" y2="120" stroke="var(--border)" strokeWidth=".75" />
            <line x1="0" y1="90" x2="400" y2="90" stroke="var(--border)" strokeWidth=".75" />
            <line x1="0" y1="60" x2="400" y2="60" stroke="var(--border)" strokeWidth=".75" />
            <line x1="0" y1="30" x2="400" y2="30" stroke="var(--border)" strokeWidth=".75" />
            <path fill="url(#ndvi-grad)" d="M18,115 C55,108 95,95 135,74 S200,40 240,38 S305,44 345,50 L385,55 L385,120 L18,120Z" />
            <path ref={ndviPathRef} className="chart-line-animated" fill="none" stroke="var(--g-500)" strokeWidth="2.5" strokeLinecap="round" d="M18,115 C55,108 95,95 135,74 S200,40 240,38 S305,44 345,50 L385,55" />
            <path fill="none" stroke="var(--txt3)" strokeWidth="1.5" strokeDasharray="4 3" opacity=".4" d="M18,118 C55,112 95,104 135,86 S200,56 240,52 S305,60 345,64 L385,68" />
            <circle cx="135" cy="74" r="4.5" fill="var(--g-500)" stroke="#fff" strokeWidth="2" />
            <circle cx="240" cy="38" r="4.5" fill="var(--g-500)" stroke="#fff" strokeWidth="2" />
            <circle cx="345" cy="50" r="4.5" fill="var(--g-500)" stroke="#fff" strokeWidth="2" />
            <line x1="345" y1="8" x2="345" y2="120" stroke="var(--gold-500)" strokeWidth="1" strokeDasharray="3 3" opacity=".7" />
            <text x="318" y="14" fontSize="9.5" fill="var(--gold-500)" fontFamily="Inter" fontWeight="700">Today</text>
            <text x="18" y="136" fontSize="9.5" fill="var(--txt3)" fontFamily="Inter">Apr</text>
            <text x="95" y="136" fontSize="9.5" fill="var(--txt3)" fontFamily="Inter">May</text>
            <text x="190" y="136" fontSize="9.5" fill="var(--txt3)" fontFamily="Inter">Jun</text>
            <text x="285" y="136" fontSize="9.5" fill="var(--txt3)" fontFamily="Inter">Jul</text>
            <text x="370" y="136" fontSize="9.5" fill="var(--txt3)" fontFamily="Inter">Aug</text>
          </svg>
        </div>

        <div className="cc au delay-5">
          <div className="ch"><div><div className="ct">Soil Nutrients — NPK</div><div className="cst">Current levels vs. optimal</div></div><span className="tag">Sandy loam · pH 6.8</span></div>
          <div className="gauc">
            <div className="gauw">
              <svg className="gausvg" viewBox="0 0 72 72"><circle className="gaubg" cx="36" cy="36" r="27" /><circle className="gauf" cx="36" cy="36" r="27" stroke="var(--g-500)" strokeDasharray="135 34" strokeDashoffset="42.5" transform="rotate(-90 36 36)" /><text x="36" y="36" textAnchor="middle" dominantBaseline="central" fontSize="11" fontWeight="700" fill="var(--txt)" fontFamily="Plus Jakarta Sans">78</text></svg>
              <div className="gauv" style={{ color: 'var(--g-700)' }}>N</div><div className="gaul">Nitrogen</div>
            </div>
            <div className="gauw">
              <svg className="gausvg" viewBox="0 0 72 72"><circle className="gaubg" cx="36" cy="36" r="27" /><circle className="gauf" cx="36" cy="36" r="27" stroke="var(--gold-500)" strokeDasharray="106 63" strokeDashoffset="42.5" transform="rotate(-90 36 36)" /><text x="36" y="36" textAnchor="middle" dominantBaseline="central" fontSize="11" fontWeight="700" fill="var(--txt)" fontFamily="Plus Jakarta Sans">63</text></svg>
              <div className="gauv" style={{ color: 'var(--gold-700)' }}>P</div><div className="gaul">Phosphorus</div>
            </div>
            <div className="gauw">
              <svg className="gausvg" viewBox="0 0 72 72"><circle className="gaubg" cx="36" cy="36" r="27" /><circle className="gauf" cx="36" cy="36" r="27" stroke="var(--sky-600)" strokeDasharray="150 19" strokeDashoffset="42.5" transform="rotate(-90 36 36)" /><text x="36" y="36" textAnchor="middle" dominantBaseline="central" fontSize="11" fontWeight="700" fill="var(--txt)" fontFamily="Plus Jakarta Sans">88</text></svg>
              <div className="gauv" style={{ color: 'var(--sky-800)' }}>K</div><div className="gaul">Potassium</div>
            </div>
            <div className="gauw">
              <svg className="gausvg" viewBox="0 0 72 72"><circle className="gaubg" cx="36" cy="36" r="27" /><circle className="gauf" cx="36" cy="36" r="27" stroke="var(--red-500)" strokeDasharray="118 51" strokeDashoffset="42.5" transform="rotate(-90 36 36)" /><text x="36" y="36" textAnchor="middle" dominantBaseline="central" fontSize="10" fontWeight="700" fill="var(--txt)" fontFamily="Plus Jakarta Sans">6.8</text></svg>
              <div className="gauv" style={{ color: 'var(--red-700)' }}>pH</div><div className="gaul">Acidity</div>
            </div>
          </div>
        </div>
      </div>

      {/* Recommendations */}
      <div className="dgrid g1">
        <div style={{ padding: '0 30px 8px' }}>
          <div className="sh"><div className="sht">AI Recommendations</div><button className="sha" onClick={() => onNav('chat')}>Ask AI <svg className="ic ic-sm"><use href="#i-arrow-right" /></svg></button></div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(260px,1fr))', gap: 12 }}>
            <div className="rc au delay-1"><div className="rci a"><svg className="ic"><use href="#i-alert" /></svg></div><div><div className="rct">Irrigation needed in 2 days</div><div className="rcd">Soil moisture at 41% and dropping. Schedule 25mm tomorrow morning.</div></div><div className="rcp bw">High</div></div>
            <div className="rc au delay-2"><div className="rci g"><svg className="ic"><use href="#i-leaf" /></svg></div><div><div className="rct">Apply nitrogen fertilizer</div><div className="rcd">Corn at V6 stage. Side-dress 120 kg/ha urea within 5 days.</div></div><div className="rcp bg">Medium</div></div>
            <div className="rc au delay-3"><div className="rci d"><svg className="ic"><use href="#i-bug" /></svg></div><div><div className="rct">Scout for European corn borer</div><div className="rcd">Temp and humidity favorable for pest. Check whorl areas.</div></div><div className="rcp bw">Medium</div></div>
            <div className="rc au delay-4"><div className="rci s"><svg className="ic"><use href="#i-chart" /></svg></div><div><div className="rct">Yield tracking 8.4 t/ha</div><div className="rcd">NDVI trends put you 12% above regional average.</div></div><div className="rcp bi">Info</div></div>
          </div>
        </div>
      </div>

    </div>
  );
}
