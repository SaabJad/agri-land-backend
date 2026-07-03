import { useEffect, useState } from 'react';
import Plots from './Plots.jsx';
import LiveFarmView from './LiveFarmView.jsx';

/* Merges the old separate "My Plots" and "Live Farm View" nav items into one section with two
   tabs. Both child screens stay always-mounted (same scr/scr-on visibility pattern Shell.jsx uses
   at the top level) so LiveFarmView's Unity <iframe> never remounts when switching tabs — its own
   loadedRef guard only cares whether its `active` prop equals 'live' at least once, not about what
   the rest of the app calls this section. */
export default function PlotsAndPreview({ active, fd, onOpenAddPlot, onEditPlot, userId, farmId, onNav, onInnerTabChange }) {
  const [innerTab, setInnerTab] = useState('plots');
  const [unityFullscreen, setUnityFullscreen] = useState(false);
  const isActive = active === 'plotsLive';

  useEffect(() => {
    if (isActive) onInnerTabChange?.(innerTab);
  }, [isActive, innerTab, onInnerTabChange]);

  return (
    <div
      id="scr-plots-live"
      className={`scr${isActive ? ' on' : ''}`}
      style={{ display: isActive ? 'flex' : 'none', flexDirection: 'column', height: '100vh', position: 'relative' }}
    >
      {/* Tab bar hidden when Unity is in fullscreen — game mode should be immersive */}
      {!unityFullscreen && (
        <div className="tab-switcher">
          <button className={`tab-pill${innerTab === 'plots' ? ' on' : ''}`} onClick={() => setInnerTab('plots')}>
            <svg className="ic ic-sm"><use href="#i-map" /></svg> Plots
          </button>
          <button className={`tab-pill${innerTab === 'preview' ? ' on' : ''}`} onClick={() => setInnerTab('preview')}>
            <svg className="ic ic-sm"><use href="#i-satellite" /></svg> 3D Preview
          </button>
        </div>
      )}

      <Plots active={isActive && innerTab === 'plots' ? 'plots' : 'inactive'} fd={fd} onOpenAddPlot={onOpenAddPlot} onEditPlot={onEditPlot} />
      <LiveFarmView
        active={isActive && innerTab === 'preview' ? 'live' : 'inactive'}
        userId={userId} farmId={farmId} onNav={onNav}
        onExpandChange={setUnityFullscreen}
      />
    </div>
  );
}
