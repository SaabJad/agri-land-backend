import { useEffect, useState } from 'react';
import { Notifications } from '../api/api.js';

const TYPE_STYLE = {
  irrigation: { bg: 'var(--chip-gold-bg)', fg: 'var(--chip-gold-fg)', icon: 'i-alert' },
  weather: { bg: 'var(--chip-sky-bg)', fg: 'var(--chip-sky-fg)', icon: 'i-cloud-rain' },
  growth: { bg: 'var(--chip-g-bg)', fg: 'var(--chip-g-fg)', icon: 'i-leaf' },
  diagnosis: { bg: 'var(--chip-red-bg)', fg: 'var(--chip-red-fg)', icon: 'i-bug' },
};

function relativeTime(iso) {
  if (!iso) return '';
  const diffMs = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return 'Just now';
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} hour${hours > 1 ? 's' : ''} ago`;
  const days = Math.floor(hours / 24);
  if (days === 1) return 'Yesterday';
  return `${days} days ago`;
}

/* Notification panel (#np) — real notifications derived from actual plot conditions (low soil
   moisture, growth-stage transitions, recent diagnosis results, hot/dry weather) via
   GET /farms/{farmId}/notifications, instead of a fixed demo list. */
export default function NotificationPanel({ open, onClose, farmId }) {
  const [items, setItems] = useState([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    if (!open || !farmId) return;
    Notifications.list(farmId)
      .then(r => { setItems(r.notifications || []); setLoaded(true); })
      .catch(() => { setItems([]); setLoaded(true); });
  }, [open, farmId]);

  return (
    <div className={`np${open ? ' on' : ''}`} id="np">
      <div className="nph">
        <span className="npt">Alerts</span>
        <button className="ib" onClick={onClose} style={{ width: 30, height: 30 }} aria-label="Close">
          <svg className="ic ic-sm"><use href="#i-x" /></svg>
        </button>
      </div>
      <div className="nl">
        {loaded && items.length === 0 && (
          <div style={{ padding: 20, textAlign: 'center', color: 'var(--txt3)', fontSize: 13 }}>
            No alerts right now — everything looks normal.
          </div>
        )}
        {items.map(item => {
          const style = TYPE_STYLE[item.type] || TYPE_STYLE.growth;
          return (
            <div className="ni" key={item.id}>
              <div className="nii" style={{ background: style.bg, color: style.fg }}>
                <svg className="ic ic-sm"><use href={`#${style.icon}`} /></svg>
              </div>
              <div>
                <div className="nit">{item.title}</div>
                <div className="nid">{item.detail}</div>
                <div className="niti">{relativeTime(item.timestamp)}</div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
