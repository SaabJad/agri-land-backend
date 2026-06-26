import { useEffect, useState } from 'react';
import { Irrigation, Notifications } from '../../api/api.js';

const YIELD_BASELINE_BY_STAGE_T_HA = {
  GERMINATION: 0.5, EMERGENCE: 1.5, EARLY_VEGETATIVE: 3.0, LATE_VEGETATIVE: 5.0,
  TASSELING: 6.5, GRAIN_FILLING: 8.0, MATURITY: 9.5,
};

const STAGE_ORDER = ['GERMINATION', 'EMERGENCE', 'EARLY_VEGETATIVE', 'LATE_VEGETATIVE', 'TASSELING', 'GRAIN_FILLING', 'MATURITY'];
const STAGE_LABELS = { GERMINATION: 'Germination', EMERGENCE: 'Emergence', EARLY_VEGETATIVE: 'Early Veg.', LATE_VEGETATIVE: 'Late Veg.', TASSELING: 'Tasseling', GRAIN_FILLING: 'Grain Filling', MATURITY: 'Maturity' };

const URGENCY_BADGE = { high: 'bd', medium: 'bw', low: 'bg' };

function healthIndexFrom(agronomy) {
  if (!agronomy || agronomy.ndvi == null || agronomy.lai == null) return null;
  return Math.round(((agronomy.ndvi / 0.85) * 0.5 + (agronomy.lai / 4.5) * 0.5) * 100);
}

function relativeTime(iso) {
  if (!iso) return '';
  const mins = Math.floor((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 1) return 'Just now';
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

export default function Analytics({ active, fd, farmId }) {
  const [logging, setLogging] = useState(null); // plot id currently being logged
  const [notifItems, setNotifItems] = useState([]);

  useEffect(() => {
    if (active !== 'analy' || !farmId) return;
    Notifications.list(farmId).then(r => setNotifItems(r.notifications || [])).catch(() => setNotifItems([]));
  }, [active, farmId]);

  const computedPlots = fd?.computed?.computed?.plots || [];
  const plots = (fd?.plots || []).map(p => ({
    ...p,
    computed: computedPlots.find(c => c.plotId === p.id) || null,
  }));

  const totalAreaHa = plots.reduce((sum, p) => sum + ((p.widthM && p.heightM) ? (p.widthM * p.heightM) / 10000 : 0), 0);
  const healthValues = plots.map(p => healthIndexFrom(p.computed?.agronomy)).filter(v => v != null);
  const avgHealth = healthValues.length ? Math.round(healthValues.reduce((a, b) => a + b, 0) / healthValues.length) : null;
  const moistureValues = plots.map(p => p.computed?.agronomy?.soilMoisture).filter(v => v != null);
  const avgMoisture = moistureValues.length ? Math.round((moistureValues.reduce((a, b) => a + b, 0) / moistureValues.length) * 100) : null;

  // Growth-stage distribution — real aggregate across plots, computed client-side from data
  // Analytics already has via fd.computed.computed.plots.
  const stageCounts = {};
  plots.forEach(p => {
    const code = p.computed?.growth?.stageCode;
    if (code) stageCounts[code] = (stageCounts[code] || 0) + 1;
  });
  const maxStageCount = Math.max(1, ...Object.values(stageCounts));

  // One representative plot's real history trend (first plot with at least 2 snapshots) —
  // avoids cross-plot date-alignment complexity while still being entirely real data.
  const trendPlot = plots.find(p => (p.computed?.history || []).length >= 2);
  const trendHistory = trendPlot?.computed?.history || [];

  async function handleLogIrrigation(plotDbId) {
    if (!plotDbId) return;
    setLogging(plotDbId);
    try {
      await Irrigation.log(plotDbId, 20);
    } catch (_) { /* best-effort */ } finally {
      setLogging(null);
    }
  }

  return (
    <div id="scr-analy" className={`scr${active === 'analy' ? ' on' : ''}`}>
      <div className="pg">
        <div className="dg">Farm Intelligence</div>
        <div className="dt" style={{ marginBottom: 24 }}>Analytics</div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(200px,1fr))', gap: 14, marginBottom: 22 }}>
          <div className="mc au delay-1"><div className="ml">Total Farm Area</div><div className="mv">{totalAreaHa.toFixed(1)}<span className="mu"> ha</span></div><div className="mbadge bi">{plots.length} plot{plots.length === 1 ? '' : 's'}</div></div>
          <div className="mc au delay-2"><div className="ml">Avg Crop Health</div><div className="mv">{avgHealth ?? '—'}<span className="mu">/100</span></div><div className="mbadge bg">Real-time (NDVI/LAI)</div></div>
          <div className="mc au delay-3"><div className="ml">Avg Soil Moisture</div><div className="mv">{avgMoisture ?? '—'}<span className="mu">%</span></div><div className="mbadge bi">Live from NASA POWER</div></div>
          <div className="mc au delay-4"><div className="ml">Plots Monitored</div><div className="mv">{healthValues.length}<span className="mu"> / {plots.length}</span></div><div className="mbadge bw">Have real data</div></div>
        </div>

        {/* Real health/moisture trend for one representative plot */}
        <div className="cc" style={{ marginBottom: 16 }}>
          <div className="ch"><div><div className="ct">Health &amp; Moisture Trend{trendPlot ? ` — ${trendPlot.name}` : ''}</div><div className="cst">Real snapshots from each computation run</div></div></div>
          {trendHistory.length >= 2 ? (
            <svg viewBox="0 0 580 130" style={{ width: '100%', height: 130 }}>
              {(() => {
                const n = trendHistory.length;
                const stepX = 540 / Math.max(1, n - 1);
                const toY = (v) => 105 - ((v || 0) / 100) * 90;
                const healthPts = trendHistory.map((h, i) => `${30 + i * stepX},${toY(h.healthIndex)}`).join(' ');
                const moisturePts = trendHistory.map((h, i) => `${30 + i * stepX},${toY((h.soilMoisture || 0) * 100)}`).join(' ');
                return (
                  <>
                    <line x1="30" y1="105" x2="570" y2="105" stroke="var(--border)" strokeWidth=".75" />
                    <polyline points={healthPts} fill="none" stroke="var(--g-500)" strokeWidth="2.5" strokeLinecap="round" />
                    <polyline points={moisturePts} fill="none" stroke="var(--sky-600)" strokeWidth="2.5" strokeLinecap="round" strokeDasharray="4 3" />
                  </>
                );
              })()}
              <rect x="420" y="8" width="9" height="9" fill="var(--g-500)" rx="2" /><text x="433" y="16" fontSize="9.5" fill="var(--txt3)" fontFamily="Inter">Health</text>
              <rect x="490" y="8" width="9" height="9" fill="var(--sky-600)" rx="2" /><text x="503" y="16" fontSize="9.5" fill="var(--txt3)" fontFamily="Inter">Moisture</text>
            </svg>
          ) : (
            <div style={{ padding: '20px 0', textAlign: 'center', color: 'var(--txt3)', fontSize: 13 }}>Not enough history yet — check back after a few more computation cycles.</div>
          )}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 16 }}>
          {/* Growth-stage distribution */}
          <div className="cc">
            <div className="ct" style={{ marginBottom: 16 }}>Growth-Stage Distribution</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {STAGE_ORDER.filter(s => stageCounts[s]).map(stage => (
                <div key={stage}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12.5, marginBottom: 4 }}>
                    <span style={{ color: 'var(--txt2)' }}>{STAGE_LABELS[stage]}</span>
                    <span style={{ color: 'var(--txt)', fontWeight: 700 }}>{stageCounts[stage]}</span>
                  </div>
                  <div className="mbar" style={{ height: 7 }}><div className="mbarf cg" style={{ width: `${(stageCounts[stage] / maxStageCount) * 100}%`, height: 7 }}></div></div>
                </div>
              ))}
              {Object.keys(stageCounts).length === 0 && <div style={{ color: 'var(--txt3)', fontSize: 13 }}>No growth data yet.</div>}
            </div>
          </div>

          {/* Yield by plot — same real baseline*confidence formula as the dashboard */}
          <div className="cc">
            <div className="ct" style={{ marginBottom: 16 }}>Est. Yield by Plot</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              {plots.filter(p => p.computed?.growth?.stageCode).map(p => {
                const stageCode = p.computed.growth.stageCode;
                const confidence = p.computed.growth.confidence ?? 0.7;
                const yieldEst = (YIELD_BASELINE_BY_STAGE_T_HA[stageCode] ?? 0) * confidence;
                return (
                  <div key={p.id}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, marginBottom: 6 }}>
                      <span style={{ color: 'var(--txt2)' }}>{p.name}</span>
                      <span style={{ color: 'var(--txt)', fontWeight: 700 }}>{yieldEst.toFixed(1)} t/ha (est.)</span>
                    </div>
                    <div className="mbar" style={{ height: 8 }}><div className="mbarf cg" style={{ width: `${Math.min(100, (yieldEst / 12) * 100)}%`, height: 8 }}></div></div>
                  </div>
                );
              })}
              {plots.filter(p => p.computed?.growth?.stageCode).length === 0 && <div style={{ color: 'var(--txt3)', fontSize: 13 }}>No yield data yet.</div>}
            </div>
          </div>
        </div>

        {/* Irrigation schedule */}
        <div className="cc" style={{ marginBottom: 16 }}>
          <div className="ct" style={{ marginBottom: 16 }}>Irrigation Schedule</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {plots.map(p => {
              const schedule = p.computed?.irrigationSchedule;
              if (!schedule) return (
                <div key={p.id} className="rc"><div className="rci s"><svg className="ic"><use href="#i-droplet" /></svg></div><div><div className="rct">{p.name}</div><div className="rcd">No irrigation data yet.</div></div></div>
              );
              return (
                <div key={p.id} className="rc">
                  <div className={`rci ${schedule.urgency === 'high' ? 'd' : schedule.urgency === 'medium' ? 'a' : 'g'}`}><svg className="ic"><use href="#i-droplet" /></svg></div>
                  <div>
                    <div className="rct">{p.name}{schedule.needsIrrigation ? ` — irrigate ~${schedule.recommendedMm}mm` : ' — no action needed'}</div>
                    <div className="rcd">{schedule.reason}</div>
                  </div>
                  <div className="rcp" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span className={`mbadge ${URGENCY_BADGE[schedule.urgency] || 'bg'}`}>{schedule.urgency}</span>
                    <button className="btns" style={{ padding: '6px 12px', fontSize: 12 }} onClick={() => handleLogIrrigation(p.dbPlotId)} disabled={logging === p.dbPlotId}>
                      {logging === p.dbPlotId ? 'Logging…' : 'Log irrigation'}
                    </button>
                  </div>
                </div>
              );
            })}
            {plots.length === 0 && <div style={{ color: 'var(--txt3)', fontSize: 13 }}>Add a plot to see its irrigation schedule.</div>}
          </div>
        </div>

        {/* Notifications & reminders */}
        <div className="cc">
          <div className="ct" style={{ marginBottom: 16 }}>Notifications &amp; Reminders</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            {notifItems.slice(0, 6).map(item => (
              <div className="ni" key={item.id} style={{ cursor: 'default' }}>
                <div className="nii" style={{ background: 'var(--chip-gold-bg)', color: 'var(--chip-gold-fg)' }}><svg className="ic ic-sm"><use href="#i-bell" /></svg></div>
                <div><div className="nit">{item.title}</div><div className="nid">{item.detail}</div><div className="niti">{relativeTime(item.timestamp)}</div></div>
              </div>
            ))}
            {notifItems.length === 0 && <div style={{ color: 'var(--txt3)', fontSize: 13 }}>No alerts right now — everything looks normal.</div>}
          </div>
        </div>
      </div>
    </div>
  );
}
