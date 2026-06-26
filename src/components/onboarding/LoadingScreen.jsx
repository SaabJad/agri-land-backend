/* Loading screen (sld) — 5 animated load-steps and a progress bar. The visual pacing ticks
   forward on its own schedule purely for UX (mirrors onboarding.js's `advanceVisual` /
   `visualInterval`); the actual transition to the dashboard happens once the real backend
   computation is done (or times out), driven by the parent Onboarding orchestrator. */
export default function LoadingScreen({ active, step, title, subtitle, progressPct }) {
  if (!active) return null;

  const steps = [
    { icon: 'i-satellite', label: 'Fetching NASA climate data' },
    { icon: 'i-flask', label: 'Loading soil composition' },
    { icon: 'i-zap', label: 'Running growth-stage AI' },
    { icon: 'i-trending', label: 'Building yield forecast' },
    { icon: 'i-home', label: 'Preparing your dashboard' },
  ];

  return (
    <div id="sld">
      <div className="ld">
        <div className="orb">
          <svg viewBox="0 0 24 24" style={{ width: 36, height: 36, stroke: '#fff', strokeWidth: 2, fill: 'none', strokeLinecap: 'round', strokeLinejoin: 'round' }}>
            <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10z" />
            <path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12" />
          </svg>
        </div>
        <div style={{ position: 'relative', zIndex: 1, width: '100%' }}>
          <div className="ltit" id="lt">{title}</div>
          <div className="lsub" id="ls">{subtitle}</div>
        </div>
        <div className="lprogw" style={{ position: 'relative', zIndex: 1 }}>
          <div className="lprogf" id="lpf" style={{ width: `${progressPct}%` }}></div>
        </div>
        <div className="load-steps" id="loadSteps" style={{ position: 'relative', zIndex: 1 }}>
          {steps.map((s, i) => (
            <div key={i} className={`load-step${i < step ? ' done' : i === step ? ' active' : ''}`} id={`lst${i}`}>
              <svg className="load-step-icon ic" style={{ stroke: 'currentColor', fill: 'none', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round' }}><use href={`#${s.icon}`} /></svg>
              {s.label}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
