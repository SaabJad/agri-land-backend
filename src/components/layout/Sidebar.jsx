import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import Logo from '../Logo.jsx';

/* Sidebar nav — ported verbatim from index.html's #sidebar. `active` is the current screen id
   (e.g. 'dash'), `onNav` is called with the target id on click, mirroring nav(id). */
const NAV_ITEMS = [
  { id: 'dash', icon: 'i-home', label: 'Dashboard' },
  { id: 'plotsLive', icon: 'i-map', label: 'My Plots' },
  { id: 'chat', icon: 'i-chat', label: 'AI Assistant' },
  { id: 'analy', icon: 'i-chart', label: 'Analytics' },
  { id: 'sched', icon: 'i-calendar', label: 'Schedule' },
];

// One row in the account popover — small plain icon + label, themed hover state.
function MenuItem({ icon, label, onClick, danger }) {
  const [hover, setHover] = useState(false);
  return (
    <button
      type="button"
      onClick={onClick}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => setHover(false)}
      style={{
        display: 'flex', alignItems: 'center', gap: 10, width: '100%',
        padding: '10px 14px', background: hover ? (danger ? 'var(--red-100)' : 'var(--bg-sunken)') : 'none',
        border: 'none', cursor: 'pointer', fontSize: 13.5, fontWeight: 600,
        color: danger ? 'var(--red-500)' : 'var(--txt)', textAlign: 'left',
        transition: 'background .12s',
      }}
    >
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ flexShrink: 0 }}>
        <use href={`#${icon}`} />
      </svg>
      {label}
    </button>
  );
}

// Rendered via portal straight into <body> — #sidebar has backdrop-filter, which (per spec)
// makes it a containing block for its descendants, so a plain position:absolute/fixed popover
// nested inside it can end up trapped below other layers no matter how high its own z-index is.
// A portal sidesteps that whole class of stacking bug by escaping the sidebar's DOM subtree
// entirely; position is computed from the trigger button's real screen coordinates instead.
function AccountMenu({ anchorRect, onNav, onLogout, onClose }) {
  if (!anchorRect) return null;
  return createPortal(
    <div
      data-account-menu
      style={{
        position: 'fixed',
        left: anchorRect.right + 12,
        bottom: window.innerHeight - anchorRect.bottom,
        background: 'var(--bg-elev)',
        border: '1px solid var(--border)',
        borderRadius: 'var(--r-md)',
        boxShadow: 'var(--sh-3), 0 0 0 1px rgba(0,0,0,.02)',
        minWidth: 200,
        overflow: 'hidden',
        zIndex: 9999,
        padding: '6px',
      }}
      role="menu"
    >
      <MenuItem icon="i-settings" label="View Profile Settings" onClick={() => { onClose(); onNav('sett'); }} />
      <MenuItem icon="i-log-out" label="Log Out" danger onClick={() => { onClose(); onLogout?.(); }} />
    </div>,
    document.body
  );
}

export default function Sidebar({ active, onNav, avatarInitials, onLogout }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [anchorRect, setAnchorRect] = useState(null);
  const avatarBtnRef = useRef(null);

  function toggleMenu() {
    if (!menuOpen) setAnchorRect(avatarBtnRef.current?.getBoundingClientRect() ?? null);
    setMenuOpen(o => !o);
  }

  // Close on outside click / Escape — same pattern Shell.jsx uses for the notification panel.
  // The portal'd menu lives outside avatarBtnRef, so it's excluded via the [data-account-menu]
  // check rather than a containing-ref check.
  useEffect(() => {
    if (!menuOpen) return;
    function onDocClick(e) {
      if (avatarBtnRef.current?.contains(e.target)) return;
      if (e.target.closest('[data-account-menu]')) return;
      setMenuOpen(false);
    }
    function onKeyDown(e) { if (e.key === 'Escape') setMenuOpen(false); }
    document.addEventListener('click', onDocClick);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('click', onDocClick);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [menuOpen]);

  return (
    <nav id="sidebar" aria-label="Main navigation">
      <div className="logo"><Logo size="sm" /></div>
      {NAV_ITEMS.map(item => (
        <button
          key={item.id}
          className={`nb${active === item.id ? ' on' : ''}`}
          id={`nb-${item.id}`}
          onClick={() => onNav(item.id)}
          aria-label={item.label}
        >
          <svg className="ic"><use href={`#${item.icon}`} /></svg>
          <span className="tip">{item.label}</span>
        </button>
      ))}
      <div className="sbot">
        <button
          ref={avatarBtnRef}
          type="button"
          className="av"
          id="avInitials"
          onClick={toggleMenu}
          style={{ border: 'none', cursor: 'pointer', padding: 0, opacity: menuOpen ? 0.85 : 1, transition: 'opacity .12s' }}
          aria-label="Account menu"
          aria-haspopup="true"
          aria-expanded={menuOpen}
        >
          {avatarInitials || 'AH'}
        </button>
      </div>

      {menuOpen && (
        <AccountMenu anchorRect={anchorRect} onNav={onNav} onLogout={onLogout} onClose={() => setMenuOpen(false)} />
      )}
    </nav>
  );
}
