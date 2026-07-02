/* Step 6 (s6) — plot saved, add-another/generate-dashboard/skip buttons. Ported verbatim. */
export default function Review({ active, summary, plotsArr, onAddAnother, onLaunch, onSkip, isResuming, onDiscard }) {
  if (!active) return null;
  return (
    <div id="s6">
      <div style={{ width: 68, height: 68, borderRadius: 20, background: 'linear-gradient(145deg,var(--g-400),var(--g-700))', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 20px', color: '#fff', boxShadow: '0 8px 28px rgba(45,140,62,.35)' }}>
        <svg className="ic-2xl"><use href="#i-map" /></svg>
      </div>
      <h1 className="stitle" style={{ textAlign: 'center' }}>Plot saved!</h1>
      <p className="ssub" style={{ textAlign: 'center' }} id="plotSavedSummary">{summary}</p>
      <div id="plotsSoFar">
        {plotsArr.length > 0 && (
          <>
            <div style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '.06em', color: 'var(--txt3)', marginBottom: 8 }}>
              Plots configured ({plotsArr.length})
            </div>
            {plotsArr.map(p => (
              <div key={p.id} style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '12px 14px', background: 'var(--bg-sunken)', borderRadius: 'var(--r-md)', marginBottom: 8, border: '1px solid var(--border)' }}>
                <div style={{ width: 36, height: 36, borderRadius: 10, background: 'var(--g-100)', color: 'var(--g-700)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                  <svg className="ic ic-sm"><use href="#i-corn" /></svg>
                </div>
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--txt)' }}>{p.name}</div>
                  <div style={{ fontSize: 11.5, color: 'var(--txt3)' }}>
                    {p.crop} · {((p.widthM * p.heightM) / 10000).toFixed(1)} ha · {p.stage}
                    {p.dbPlotId ? <span style={{ color: 'var(--g-600)' }}> · ✓ Synced</span> : null}
                  </div>
                </div>
                <span className="tag">{p.healthIndex} health</span>
              </div>
            ))}
          </>
        )}
      </div>
      <div className="diag-card" style={{ textAlign: 'center' }}>
        <div className="diag-head-tit" style={{ marginBottom: 6 }}>Add another plot?</div>
        <div className="diag-head-sub" style={{ marginBottom: 18 }}>You can set up every field now, or come back from "My Plots" later.</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <button className="btnp" onClick={onAddAnother}><svg className="ic ic-sm"><use href="#i-plus" /></svg> Yes, add another plot</button>
          {isResuming ? (
            <button className="btns" style={{ justifyContent: 'center' }} onClick={onLaunch}><svg className="ic ic-sm"><use href="#i-check-circle" /></svg> Done — back to My Plots</button>
          ) : (
            <button className="btns" style={{ justifyContent: 'center' }} onClick={onLaunch}><svg className="ic ic-sm"><use href="#i-check-circle" /></svg> Skip — finish setup later</button>
          )}
          {onDiscard && (
            <button
              onClick={onDiscard}
              style={{
                background:'none', border:'none', color:'var(--red-400)', fontSize:12,
                cursor:'pointer', padding:'6px 0', textDecoration:'underline', textAlign:'center',
              }}>
              Discard this plot
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
