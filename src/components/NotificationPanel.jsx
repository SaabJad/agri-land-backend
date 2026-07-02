import { useEffect, useState } from 'react';
import { Notifications } from '../api/api.js';

const TYPE_STYLE = {
  irrigation: { bg: 'var(--chip-gold-bg)', fg: 'var(--chip-gold-fg)', icon: 'i-droplet' },
  weather:    { bg: 'var(--chip-sky-bg)',  fg: 'var(--chip-sky-fg)',  icon: 'i-cloud-rain' },
  growth:     { bg: 'var(--chip-g-bg)',    fg: 'var(--chip-g-fg)',    icon: 'i-leaf' },
  diagnosis:  { bg: 'var(--chip-red-bg)', fg: 'var(--chip-red-fg)', icon: 'i-bug' },
};

function relativeTime(iso) {
  if (!iso) return '';
  const m = Math.floor((Date.now() - new Date(iso)) / 60000);
  if (m < 1) return 'Just now';
  if (m < 60) return `${m} min ago`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h} hour${h > 1 ? 's' : ''} ago`;
  const d = Math.floor(h / 24);
  return d === 1 ? 'Yesterday' : `${d} days ago`;
}

const DISMISSED_KEY = farmId => `agriland_dismissed_${farmId}`;

function loadDismissed(farmId) {
  try { return new Set(JSON.parse(localStorage.getItem(DISMISSED_KEY(farmId)) || '[]')); }
  catch (_) { return new Set(); }
}

function saveDismissed(farmId, set) {
  try { localStorage.setItem(DISMISSED_KEY(farmId), JSON.stringify([...set])); } catch (_) {}
}

export default function NotificationPanel({ open, onClose, farmId }) {
  const [items, setItems]       = useState([]);
  const [loaded, setLoaded]     = useState(false);
  const [dismissed, setDismissed] = useState(() => loadDismissed(farmId));
  const [showDone, setShowDone]   = useState(false);

  useEffect(() => {
    if (!open || !farmId) return;
    Notifications.list(farmId)
      .then(r => { setItems(r.notifications || []); setLoaded(true); })
      .catch(() => { setItems([]); setLoaded(true); });
    // Reload dismissed set each time the panel opens (in case farmId changed)
    setDismissed(loadDismissed(farmId));
  }, [open, farmId]);

  function markDone(id) {
    const next = new Set(dismissed).add(id);
    setDismissed(next);
    saveDismissed(farmId, next);
  }

  function undoDone(id) {
    const next = new Set(dismissed);
    next.delete(id);
    setDismissed(next);
    saveDismissed(farmId, next);
  }

  const active = items.filter(n => !dismissed.has(n.id));
  const done   = items.filter(n =>  dismissed.has(n.id));
  const visible = showDone ? done : active;

  return (
    <div className={`np${open ? ' on' : ''}`} id="np">
      <div className="nph">
        <span className="npt">
          Alerts {active.length > 0 && <span style={{ marginLeft:6, padding:'1px 7px', borderRadius:99, background:'var(--red-500)', color:'#fff', fontSize:10, fontWeight:700 }}>{active.length}</span>}
        </span>
        <div style={{ display:'flex', gap:6, alignItems:'center' }}>
          {done.length > 0 && (
            <button
              onClick={() => setShowDone(s => !s)}
              style={{ fontSize:11, color:'var(--txt3)', background:'none', border:'none', cursor:'pointer', padding:'2px 6px', borderRadius:4, background: showDone ? 'var(--bg-sunken)' : 'none' }}>
              {showDone ? 'Active' : `Done (${done.length})`}
            </button>
          )}
          <button className="ib" onClick={onClose} style={{ width:30, height:30 }} aria-label="Close">
            <svg className="ic ic-sm"><use href="#i-x" /></svg>
          </button>
        </div>
      </div>

      <div className="nl">
        {loaded && visible.length === 0 && !showDone && (
          <div style={{ padding:20, textAlign:'center', color:'var(--txt3)', fontSize:13 }}>
            {active.length === 0 && done.length === 0
              ? 'No alerts right now — everything looks normal.'
              : 'All caught up — nothing left to action.'}
          </div>
        )}
        {loaded && visible.length === 0 && showDone && (
          <div style={{ padding:20, textAlign:'center', color:'var(--txt3)', fontSize:13 }}>No completed items yet.</div>
        )}

        {visible.map(item => {
          const style = TYPE_STYLE[item.type] || TYPE_STYLE.growth;
          const isDone = dismissed.has(item.id);
          return (
            <div className="ni" key={item.id} style={{ opacity: isDone ? 0.55 : 1 }}>
              <div className="nii" style={{ background: style.bg, color: style.fg }}>
                <svg className="ic ic-sm"><use href={`#${style.icon}`} /></svg>
              </div>
              <div style={{ flex:1, minWidth:0 }}>
                <div className="nit" style={{ textDecoration: isDone ? 'line-through' : 'none' }}>{item.title}</div>
                <div className="nid">{item.detail}</div>
                <div className="niti">{relativeTime(item.timestamp)}</div>
              </div>
              <button
                onClick={(e) => { e.stopPropagation(); isDone ? undoDone(item.id) : markDone(item.id); }}
                title={isDone ? 'Mark as active again' : 'Mark as done'}
                style={{
                  flexShrink: 0, padding:'4px 10px', borderRadius:99, fontSize:11, fontWeight:600,
                  border: `1px solid ${isDone ? 'var(--border)' : 'var(--g-500)'}`,
                  background: isDone ? 'transparent' : 'rgba(34,197,94,.12)',
                  color: isDone ? 'var(--txt3)' : 'var(--g-500)',
                  cursor:'pointer', whiteSpace:'nowrap',
                }}>
                {isDone ? '↩ Undo' : '✓ Done'}
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
