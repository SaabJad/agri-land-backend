import { useEffect, useRef, useState } from 'react';
import Plots from './Plots.jsx';
import LiveFarmView from './LiveFarmView.jsx';

// Unity WebGL requires a desktop-class device: significant GPU, memory, and bandwidth.
// On mobile (≤1024px wide OR PWA standalone mode OR touch-primary device), the 3D tab
// and LiveFarmView iframe are omitted entirely so the ~130MB Unity build is never requested.
function useIsDesktop() {
  const mq = useRef(typeof window !== 'undefined' ? window.matchMedia('(min-width: 1025px)') : null);
  const [isDesktop, setIsDesktop] = useState(() => mq.current ? mq.current.matches : true);
  useEffect(() => {
    const m = mq.current;
    if (!m) return;
    const handler = (e) => setIsDesktop(e.matches);
    m.addEventListener('change', handler);
    return () => m.removeEventListener('change', handler);
  }, []);
  // PWA installed as standalone on any device → treat as mobile
  const isStandalone = typeof window !== 'undefined' &&
    (window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true);
  return isDesktop && !isStandalone;
}

/* Merges the old separate "My Plots" and "Live Farm View" nav items into one section with two
   tabs. Both child screens stay always-mounted (same scr/scr-on visibility pattern Shell.jsx uses
   at the top level) so LiveFarmView's Unity <iframe> never remounts when switching tabs — its own
   loadedRef guard only cares whether its `active` prop equals 'live' at least once, not about what
   the rest of the app calls this section. On mobile, only the Plots tab is shown. */
export default function PlotsAndPreview({ active, fd, onOpenAddPlot, onEditPlot, userId, farmId, onNav, onInnerTabChange }) {
  const [innerTab, setInnerTab] = useState('plots');
  const [unityFullscreen, setUnityFullscreen] = useState(false);
  const isActive = active === 'plotsLive';
  const showUnity = useIsDesktop();

  useEffect(() => {
    // If Unity is not available (mobile), clamp innerTab to 'plots'
    if (!showUnity && innerTab !== 'plots') setInnerTab('plots');
  }, [showUnity, innerTab]);

  useEffect(() => {
    if (isActive) onInnerTabChange?.(innerTab);
  }, [isActive, innerTab, onInnerTabChange]);

  return (
    <div
      id="scr-plots-live"
      className={`scr${isActive ? ' on' : ''}`}
      style={{ display: isActive ? 'flex' : 'none', flexDirection: 'column', height: '100vh', position: 'relative' }}
    >
      {/* Tab bar: 3D Preview tab only shown on desktop where Unity can run */}
      {!unityFullscreen && (
        <div className="tab-switcher">
          <button className={`tab-pill${innerTab === 'plots' ? ' on' : ''}`} onClick={() => setInnerTab('plots')}>
            <svg className="ic ic-sm"><use href="#i-map" /></svg> Plots
          </button>
          {showUnity && (
            <button className={`tab-pill${innerTab === 'preview' ? ' on' : ''}`} onClick={() => setInnerTab('preview')}>
              <svg className="ic ic-sm"><use href="#i-satellite" /></svg> 3D Preview
            </button>
          )}
        </div>
      )}

      <Plots active={isActive && innerTab === 'plots' ? 'plots' : 'inactive'} fd={fd} onOpenAddPlot={onOpenAddPlot} onEditPlot={onEditPlot} />
      {showUnity && (
        <LiveFarmView
          active={isActive && innerTab === 'preview' ? 'live' : 'inactive'}
          userId={userId} farmId={farmId} onNav={onNav}
          onExpandChange={setUnityFullscreen}
        />
      )}
    </div>
  );
}
