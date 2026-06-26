import Logo from '../Logo.jsx';
import { useTheme } from '../../state/ThemeContext.jsx';

/* Sidebar nav — ported verbatim from index.html's #sidebar. `active` is the current screen id
   (e.g. 'dash'), `onNav` is called with the target id on click, mirroring nav(id). */
const NAV_ITEMS = [
  { id: 'dash', icon: 'i-home', label: 'Dashboard' },
  { id: 'plotsLive', icon: 'i-map', label: 'My Plots' },
  { id: 'chat', icon: 'i-chat', label: 'AI Assistant' },
  { id: 'analy', icon: 'i-chart', label: 'Analytics' },
  { id: 'sched', icon: 'i-calendar', label: 'Schedule' },
];

export default function Sidebar({ active, onNav, avatarInitials }) {
  const { theme, toggleTheme } = useTheme();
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
          className="nb"
          onClick={toggleTheme}
          aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
        >
          <svg className="ic"><use href={theme === 'dark' ? '#i-sun' : '#i-moon'} /></svg>
          <span className="tip">{theme === 'dark' ? 'Light mode' : 'Dark mode'}</span>
        </button>
        <button
          className={`nb${active === 'sett' ? ' on' : ''}`}
          id="nb-sett"
          onClick={() => onNav('sett')}
          aria-label="Settings"
        >
          <svg className="ic"><use href="#i-settings" /></svg>
          <span className="tip">Settings</span>
        </button>
        <div className="av" id="avInitials">{avatarInitials || 'AH'}</div>
      </div>
    </nav>
  );
}
