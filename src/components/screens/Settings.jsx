import { useState } from 'react';
import { Unity, Session } from '../../api/api.js';
import { useTheme } from '../../state/ThemeContext.jsx';

/* Settings screen — ported verbatim from index.html, including exportPlotsJSON() from js/app.js. */
export default function Settings({ active, fd, showApiStatus }) {
  const [exporting, setExporting] = useState(false);
  const { theme, toggleTheme } = useTheme();

  async function exportPlotsJSON() {
    setExporting(true);
    try {
      let payload;

      if (Session.farmId && Session.userId) {
        payload = await Unity.getFull(Session.farmId, Session.userId);
        console.log('[Unity Export] Got payload from /unity/farms/' + Session.farmId + '/full');
      } else {
        payload = {
          farm: fd?.farm || 'AgriLand Farm',
          farmer: fd?.name || 'Farmer',
          exportedAt: new Date().toISOString(),
          plots: (fd?.plots || []).map(p => ({
            id: p.dbPlotId || p.id,
            name: p.name,
            crop: p.crop,
            stage: p.stage,
            position: { x: 0, y: 0, z: 0 },
            dimensions: { width: p.widthM, length: p.heightM, unit: 'm' },
            sensors: p.sensors,
            healthIndex: p.healthIndex,
          })),
        };
      }

      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = 'agriland_unity_export.json';
      document.body.appendChild(a); a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);

      showApiStatus?.('Unity JSON exported — send to Farah ✓', 'ok');
    } catch (e) {
      console.error('[Unity Export]', e);
      showApiStatus?.('Export failed: ' + e.message, 'err');
    } finally {
      setExporting(false);
    }
  }

  return (
    <div id="scr-sett" className={`scr${active === 'sett' ? ' on' : ''}`}>
      <div className="pg" style={{ maxWidth: 600 }}>
        <div className="dg">Account</div>
        <div className="dt" style={{ marginBottom: 24 }}>Settings</div>
        <div className="cc" style={{ marginBottom: 16 }}>
          <div className="ct" style={{ marginBottom: 16 }}>Farm Profile</div>
          <div className="fg"><label className="flbl">Name</label><input className="fin" type="text" defaultValue="Ahmad Hassan" /></div>
          <div className="fg"><label className="flbl">Farm Name</label><input className="fin" type="text" defaultValue="Green Valley Farm" /></div>
          <div className="fg"><label className="flbl">Location</label><input className="fin" type="text" defaultValue="Bekaa Valley, Lebanon" /></div>
          <button className="btnp">Save Changes</button>
        </div>
        <div className="cc" style={{ marginBottom: 16 }}>
          <div className="ct" style={{ marginBottom: 14 }}>Appearance</div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <div><div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>Dark theme</div><div style={{ fontSize: 11.5, color: 'var(--txt3)' }}>Switch the whole app to a dark color scheme</div></div>
            <label className="toggle"><input type="checkbox" checked={theme === 'dark'} onChange={toggleTheme} /><span className="toggle-slider"></span></label>
          </div>
        </div>
        <div className="cc" style={{ marginBottom: 16 }}>
          <div className="ct" style={{ marginBottom: 14 }}>Notifications</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div><div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>Irrigation alerts</div><div style={{ fontSize: 11.5, color: 'var(--txt3)' }}>When soil moisture drops below threshold</div></div>
              <label className="toggle"><input type="checkbox" defaultChecked /><span className="toggle-slider"></span></label>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div><div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>Pest risk warnings</div><div style={{ fontSize: 11.5, color: 'var(--txt3)' }}>Early warning conditions</div></div>
              <label className="toggle"><input type="checkbox" defaultChecked /><span className="toggle-slider"></span></label>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div><div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>Weather updates</div><div style={{ fontSize: 11.5, color: 'var(--txt3)' }}>Daily morning briefing</div></div>
              <label className="toggle"><input type="checkbox" defaultChecked /><span className="toggle-slider"></span></label>
            </div>
          </div>
        </div>
        <div className="cc" style={{ marginBottom: 16 }}>
          <div className="ct" style={{ marginBottom: 14 }}>API Connections</div>
          <div className="api-row">
            <svg className="ic" style={{ color: 'var(--sky-600)' }}><use href="#i-satellite" /></svg>
            <div style={{ flex: 1 }}><div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>NASA POWER API</div><div className="api-connected">● Connected</div></div>
          </div>
          <div className="api-row">
            <svg className="ic" style={{ color: 'var(--sky-600)' }}><use href="#i-cloud-sun" /></svg>
            <div style={{ flex: 1 }}><div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>OpenWeatherMap</div><div className="api-connected">● Connected</div></div>
          </div>
          <div className="api-row">
            <svg className="ic" style={{ color: 'var(--gold-500)' }}><use href="#i-flask" /></svg>
            <div style={{ flex: 1 }}><div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>SoilGrids (ISRIC)</div><div className="api-disconnected">○ Not connected</div></div>
            <button style={{ fontSize: 11.5, padding: '5px 12px', borderRadius: 7, border: '1px solid var(--border-strong)', background: 'var(--g-50)', color: 'var(--g-700)', cursor: 'pointer', fontWeight: 600 }}>Connect</button>
          </div>
        </div>
        <div className="cc">
          <div className="ct" style={{ marginBottom: 6 }}>3D Field Visualization (Unity)</div>
          <div style={{ fontSize: 13, color: 'var(--txt3)', marginBottom: 14, lineHeight: 1.6 }}>Export every plot's location, size, crop, growth stage, and sensor readings as JSON for Unity 3D digital twin rendering.</div>
          <button className="btnp" style={{ width: 'auto', padding: '11px 18px' }} onClick={exportPlotsJSON} disabled={exporting}>
            <svg className="ic ic-sm"><use href="#i-export" /></svg> {exporting ? 'Fetching from server…' : 'Export Plots JSON'}
          </button>
        </div>
      </div>
    </div>
  );
}
