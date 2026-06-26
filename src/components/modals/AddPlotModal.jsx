import { useState } from 'react';
import { Unity } from '../../api/api.js';
import { useSession } from '../../state/SessionContext.jsx';
import { useFarmData } from '../../state/FarmDataContext.jsx';

/* Add Plot modal (#apm) — was previously a purely visual modal: its fields were never wired to
   any state, and the submit button just closed the dialog without saving anything anywhere, in
   both the original vanilla version and this React port. That's why plots added after initial
   signup never actually persisted. Now wired end-to-end: real state -> Unity.addPlot() ->
   appended into fd.plots so My Plots / Analytics see it immediately. */
export default function AddPlotModal({ open, onClose }) {
  const Session = useSession();
  const { fd, setFd } = useFarmData();

  const [name, setName] = useState('');
  const [width, setWidth] = useState('');
  const [height, setHeight] = useState('');
  const [lat, setLat] = useState('');
  const [lon, setLon] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  function reset() {
    setName(''); setWidth(''); setHeight(''); setLat(''); setLon(''); setErr('');
  }

  async function handleSubmit() {
    setErr('');
    const w = parseFloat(width);
    const h = parseFloat(height);
    if (!w || !h) { setErr('Width and height are required.'); return; }
    if (!Session.farmId) { setErr('No farm found yet — finish setup first.'); return; }

    const plotId = 'P-' + Date.now();
    // Only "maize" actually renders in Unity today (same project-wide limitation Onboarding.jsx
    // enforces) — defaulting to corn/maize here too instead of offering crops that would silently
    // create an invisible plot.
    const payload = {
      plotId,
      position: { x: (fd?.plots?.length || 0), y: 0, z: 0 },
      dimensions: { width: w, length: h, unit: 'm' },
      soil: { useDefault: true },
      status: 'active',
      crop: {
        type: 'maize',
        variety: 'Corn',
        plantingDate: new Date().toISOString().split('T')[0],
        spacing: { rowSpacingCm: 75, plantSpacingCm: 20 },
      },
    };

    setBusy(true);
    try {
      const res = await Unity.addPlot(Session.farmId, payload);
      const newPlot = {
        id: plotId,
        dbPlotId: res.plot?.id ?? null,
        name: name.trim() || `Plot ${(fd?.plots?.length || 0) + 1}`,
        crop: 'Corn',
        widthM: w,
        heightM: h,
        lat: lat !== '' ? parseFloat(lat) : (fd?.plots?.[0]?.lat ?? null),
        lon: lon !== '' ? parseFloat(lon) : (fd?.plots?.[0]?.lon ?? null),
        country: fd?.plots?.[0]?.country || '',
        region: fd?.plots?.[0]?.region || '',
        district: fd?.plots?.[0]?.district || '',
        plantingDate: payload.crop.plantingDate,
        soilType: '',
      };
      setFd(prev => prev ? { ...prev, plots: [...(prev.plots || []), newPlot] } : prev);
      reset();
      onClose();
    } catch (e) {
      setErr(e.message || 'Could not add plot — please try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className={`mover${open ? ' on' : ''}`}
      id="apm"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div className="mbox" role="dialog" aria-labelledby="apmTitle">
        <button className="mclose" onClick={onClose} aria-label="Close">
          <svg className="ic ic-sm"><use href="#i-x" /></svg>
        </button>
        <div className="mt2" id="apmTitle">Add New Plot</div>
        <div className="ms">Configure your new farm plot</div>
        <div className="fg">
          <label className="flbl">Plot Name</label>
          <input className="fin" type="text" placeholder="e.g., South Field B" value={name} onChange={e => setName(e.target.value)} />
        </div>
        <div className="fr">
          <div className="fg">
            <label className="flbl">Width (m)</label>
            <input className="fin" type="number" placeholder="200" value={width} onChange={e => setWidth(e.target.value)} />
          </div>
          <div className="fg">
            <label className="flbl">Height (m)</label>
            <input className="fin" type="number" placeholder="150" value={height} onChange={e => setHeight(e.target.value)} />
          </div>
        </div>
        <div className="fg">
          <label className="flbl">Primary Crop</label>
          <select className="fin" value="Corn" disabled>
            <option>Corn</option>
          </select>
          <div className="fg-sub" style={{ marginTop: 4 }}>Only maize/corn renders in the 3D preview today — other crops coming soon.</div>
        </div>
        <div className="fr">
          <div className="fg">
            <label className="flbl">Latitude (optional)</label>
            <input className="fin" type="number" placeholder="33.888" value={lat} onChange={e => setLat(e.target.value)} />
          </div>
          <div className="fg">
            <label className="flbl">Longitude (optional)</label>
            <input className="fin" type="number" placeholder="35.495" value={lon} onChange={e => setLon(e.target.value)} />
          </div>
        </div>
        {err && <div className="auth-err">{err}</div>}
        <button className="btnp" onClick={handleSubmit} disabled={busy}>
          {busy ? 'Adding…' : 'Add Plot'}
        </button>
      </div>
    </div>
  );
}
