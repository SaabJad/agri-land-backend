import { useEffect, useState } from 'react';
import Sidebar from './Sidebar.jsx';
import NotificationPanel from '../NotificationPanel.jsx';
import Dashboard from '../screens/Dashboard.jsx';
import PlotsAndPreview from '../screens/PlotsAndPreview.jsx';
import Chat from '../screens/Chat.jsx';
import Analytics from '../screens/Analytics.jsx';
import Schedule from '../screens/Schedule.jsx';
import Settings from '../screens/Settings.jsx';
import { useSession } from '../../state/SessionContext.jsx';

/* App shell — sidebar + main, with ALL screens mounted simultaneously and visibility controlled
   by the `scr`/`scr on` className (mirroring today's CSS), never by conditional rendering. This
   is required so LiveFarmView's <iframe> never unmounts when switching tabs — otherwise the
   ~140MB Unity build would reload from scratch every time the user revisits that tab. */
export default function Shell({ fd, setupSkipped, onResumeSetup, onEditPlot, initialTab = 'dash', showApiStatus, onLogout }) {
  const Session = useSession();
  const [active, setActive] = useState(initialTab);
  const [notifOpen, setNotifOpen] = useState(false);
  const [plotsLiveInnerTab, setPlotsLiveInnerTab] = useState('plots');

  function nav(id) {
    if (id === 'toggleN') { setNotifOpen(o => !o); return; }
    setActive(id);
    const main = document.getElementById('main');
    if (main) main.scrollTop = 0;
  }

  // Close notif panel on outside click / Escape (mirrors app.js's document-level listeners)
  useEffect(() => {
    function onDocClick(e) {
      if (!notifOpen) return;
      const np = document.getElementById('np');
      if (np && !np.contains(e.target) && !e.target.closest('[aria-label="Alerts"]')) {
        setNotifOpen(false);
      }
    }
    function onKeyDown(e) {
      if (e.key === 'Escape') {
        setNotifOpen(false);
      }
    }
    document.addEventListener('click', onDocClick);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('click', onDocClick);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [notifOpen]);

  // Button ripple effect (mirrors app.js's .btnp ripple listener)
  useEffect(() => {
    function onClick(e) {
      const btn = e.target.closest('.btnp');
      if (!btn) return;
      const rect = btn.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      const ripple = document.createElement('span');
      ripple.className = 'ripple';
      ripple.style.left = x + 'px';
      ripple.style.top = y + 'px';
      btn.appendChild(ripple);
      setTimeout(() => ripple.remove(), 700);
    }
    document.addEventListener('click', onClick);
    return () => document.removeEventListener('click', onClick);
  }, []);

  const avatarInitials = (fd?.name || 'A').trim().slice(0, 2).toUpperCase();

  // Sidebar hides for an immersive fullscreen feel only when the merged Plots+Preview section is
  // active AND its inner tab is actually the 3D preview (not when it's showing plot cards).
  const hideSidebar = active === 'plotsLive' && plotsLiveInnerTab === 'preview';

  return (
    <div id="shell">
      {!hideSidebar && <Sidebar active={active} onNav={nav} avatarInitials={avatarInitials} onLogout={onLogout} />}
      <main id="main">
        <Dashboard
          active={active}
          fd={fd}
          name={fd?.name}
          farmName={fd?.farm}
          setupSkipped={setupSkipped}
          onResumeSetup={onResumeSetup}
          onNav={nav}
        />
        <PlotsAndPreview
          active={active}
          fd={fd}
          onOpenAddPlot={onResumeSetup}
          onEditPlot={onEditPlot}
          userId={Session.userId}
          farmId={Session.farmId}
          onNav={nav}
          onInnerTabChange={setPlotsLiveInnerTab}
        />
        <Chat active={active} name={fd?.name} plots={fd?.plots} />
        <Analytics active={active} fd={fd} farmId={Session.farmId} />
        <Schedule active={active} fd={fd} />
        <Settings active={active} fd={fd} showApiStatus={showApiStatus} />
      </main>
      <NotificationPanel open={notifOpen} onClose={() => setNotifOpen(false)} farmId={Session.farmId} />
    </div>
  );
}
