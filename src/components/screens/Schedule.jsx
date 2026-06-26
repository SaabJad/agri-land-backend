/* Schedule screen — static demo content (weekly tasks + calendar), ported verbatim. */
export default function Schedule({ active }) {
  return (
    <div id="scr-sched" className={`scr${active === 'sched' ? ' on' : ''}`}>
      <div className="pg">
        <div className="dg">Farm Calendar</div>
        <div className="dt" style={{ marginBottom: 24 }}>Schedule</div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 300px', gap: 16 }}>
          <div className="cc">
            <div className="ct" style={{ marginBottom: 16 }}>This Week's Tasks</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start', padding: 14, background: 'var(--g-50)', borderRadius: 'var(--r-md)', border: '1px solid var(--g-200)' }}>
                <input type="checkbox" defaultChecked style={{ marginTop: 3, accentColor: 'var(--green)', width: 16, height: 16 }} />
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>Morning soil moisture check</div>
                  <div style={{ fontSize: 11.5, color: 'var(--txt3)' }}>Mon · All plots · 6:00 AM</div>
                </div>
                <span className="tag">Done</span>
              </div>
              <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start', padding: 14, background: 'var(--chip-gold-bg)', borderRadius: 'var(--r-md)', border: '1px solid #f0d87a' }}>
                <input type="checkbox" style={{ marginTop: 3, accentColor: 'var(--green)', width: 16, height: 16 }} />
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>Irrigate Plot A &amp; D</div>
                  <div style={{ fontSize: 11.5, color: 'var(--txt3)' }}>Tue · 7:00 AM · 25mm target</div>
                </div>
                <span style={{ fontSize: 10, color: 'var(--chip-gold-fg)', fontWeight: 700, padding: '4px 9px', borderRadius: 20, background: '#fff', whiteSpace: 'nowrap', border: '1px solid var(--gold-300)' }}>Urgent</span>
              </div>
              <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start', padding: 14, background: 'var(--bg-sunken)', borderRadius: 'var(--r-md)' }}>
                <input type="checkbox" style={{ marginTop: 3, accentColor: 'var(--green)', width: 16, height: 16 }} />
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>Scout for corn borer</div>
                  <div style={{ fontSize: 11.5, color: 'var(--txt3)' }}>Wed · Check 10 plants per row</div>
                </div>
                <span style={{ fontSize: 10, color: 'var(--chip-red-fg)', fontWeight: 700, padding: '4px 9px', borderRadius: 20, background: 'var(--chip-red-bg)', whiteSpace: 'nowrap' }}>Pest</span>
              </div>
              <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start', padding: 14, background: 'var(--bg-sunken)', borderRadius: 'var(--r-md)' }}>
                <input type="checkbox" style={{ marginTop: 3, accentColor: 'var(--green)', width: 16, height: 16 }} />
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>Apply urea fertilizer — Plot A</div>
                  <div style={{ fontSize: 11.5, color: 'var(--txt3)' }}>Thu · 120 kg/ha side-dress</div>
                </div>
                <span className="tag">Fertilize</span>
              </div>
              <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start', padding: 14, background: 'var(--bg-sunken)', borderRadius: 'var(--r-md)' }}>
                <input type="checkbox" style={{ marginTop: 3, accentColor: 'var(--green)', width: 16, height: 16 }} />
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>Harvest tomatoes — Plot C</div>
                  <div style={{ fontSize: 11.5, color: 'var(--txt3)' }}>Sat · Est. 800 kg ready</div>
                </div>
                <span style={{ fontSize: 10, color: 'var(--chip-g-fg)', fontWeight: 700, padding: '4px 9px', borderRadius: 20, background: 'var(--chip-g-bg)', whiteSpace: 'nowrap' }}>Harvest</span>
              </div>
            </div>
          </div>
          <div className="cc">
            <div className="ct" style={{ marginBottom: 14 }}>June 2025</div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7,1fr)', gap: 3, textAlign: 'center' }}>
              <div style={{ fontSize: 9.5, color: 'var(--txt3)', padding: 4, fontWeight: 600 }}>Su</div>
              <div style={{ fontSize: 9.5, color: 'var(--txt3)', padding: 4, fontWeight: 600 }}>Mo</div>
              <div style={{ fontSize: 9.5, color: 'var(--txt3)', padding: 4, fontWeight: 600 }}>Tu</div>
              <div style={{ fontSize: 9.5, color: 'var(--txt3)', padding: 4, fontWeight: 600 }}>We</div>
              <div style={{ fontSize: 9.5, color: 'var(--txt3)', padding: 4, fontWeight: 600 }}>Th</div>
              <div style={{ fontSize: 9.5, color: 'var(--txt3)', padding: 4, fontWeight: 600 }}>Fr</div>
              <div style={{ fontSize: 9.5, color: 'var(--txt3)', padding: 4, fontWeight: 600 }}>Sa</div>
              <div style={{ fontSize: 10, padding: 6 }}></div><div style={{ fontSize: 10, padding: 6 }}></div><div style={{ fontSize: 10, padding: 6 }}></div><div style={{ fontSize: 10, padding: 6 }}></div><div style={{ fontSize: 10, padding: 6 }}></div><div style={{ fontSize: 10, padding: 6 }}></div><div style={{ fontSize: 10, color: 'var(--txt2)', padding: 6 }}>1</div>
              <div style={{ fontSize: 10, color: 'var(--txt3)', padding: 6 }}>2</div><div style={{ fontSize: 10, color: 'var(--txt2)', padding: 6 }}>3</div><div style={{ fontSize: 10, padding: 6, background: 'var(--chip-gold-bg)', borderRadius: 6, color: 'var(--chip-gold-fg)', fontWeight: 600 }}>4</div><div style={{ fontSize: 10, color: 'var(--txt2)', padding: 6 }}>5</div><div style={{ fontSize: 10, color: 'var(--txt2)', padding: 6 }}>6</div><div style={{ fontSize: 10, padding: 6, background: 'linear-gradient(145deg,var(--g-500),var(--g-700))', borderRadius: 7, color: '#fff', fontWeight: 700, boxShadow: '0 2px 8px rgba(45,140,62,.3)' }}>7</div><div style={{ fontSize: 10, color: 'var(--txt2)', padding: 6 }}>8</div>
              <div style={{ fontSize: 10, color: 'var(--txt2)', padding: 6 }}>9</div><div style={{ fontSize: 10, padding: 6, background: 'var(--chip-sky-bg)', borderRadius: 6, color: 'var(--chip-sky-fg)', fontWeight: 600 }}>10</div><div style={{ fontSize: 10, color: 'var(--txt2)', padding: 6 }}>11</div><div style={{ fontSize: 10, color: 'var(--txt2)', padding: 6 }}>12</div><div style={{ fontSize: 10, color: 'var(--txt2)', padding: 6 }}>13</div><div style={{ fontSize: 10, padding: 6, background: 'var(--chip-g-bg)', borderRadius: 6, color: 'var(--chip-g-fg)', fontWeight: 600 }}>14</div><div style={{ fontSize: 10, color: 'var(--txt2)', padding: 6 }}>15</div>
            </div>
            <div style={{ marginTop: 14, fontSize: 11.5, display: 'flex', flexDirection: 'column', gap: 7 }}>
              <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}><div style={{ width: 10, height: 10, background: 'var(--chip-gold-bg)', borderRadius: 3, border: '1px solid var(--gold-300)' }}></div><span style={{ color: 'var(--txt3)' }}>Irrigation</span></div>
              <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}><div style={{ width: 10, height: 10, background: 'var(--chip-g-bg)', borderRadius: 3, border: '1px solid var(--g-300)' }}></div><span style={{ color: 'var(--txt3)' }}>Fertilize</span></div>
              <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}><div style={{ width: 10, height: 10, background: 'var(--chip-sky-bg)', borderRadius: 3, border: '1px solid var(--sky-400)' }}></div><span style={{ color: 'var(--txt3)' }}>Rain forecast</span></div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
