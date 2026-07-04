import { useEffect, useRef, useState } from 'react';
import Logo from '../Logo.jsx';

/* Embedded Unity WebGL build — sets the iframe src exactly once, carrying the logged-in farmer's
   userId/farmId so FarmAdvisorConfig.cs's WebGL branch loads the right farm.

   CRITICAL: this component is always mounted inside Shell (never conditionally rendered) so the
   <iframe> never unmounts when switching tabs — otherwise the ~140MB Unity build would reload
   from scratch every time. The `loadedRef` guard mirrors today's module-level `liveFarmViewLoaded`
   flag: once src is set, it is never changed again for the lifetime of the app, even if the user
   revisits this screen or userId/farmId values change later. Expand/collapse and the loading
   overlay only ever change CSS around this same iframe node — never remount it. */
export default function LiveFarmView({ active, userId, farmId, onNav, onExpandChange }) {
  const iframeRef = useRef(null);
  const loadedKeyRef = useRef(null);
  const [isExpanded, setIsExpanded] = useState(false);
  const [unityReady, setUnityReady] = useState(false);
  const [loadProgress, setLoadProgress] = useState(0);

  useEffect(() => {
    if (active !== 'live') return;
    const frame = iframeRef.current;
    if (!frame || !userId || !farmId) return;
    const key = `${userId}:${farmId}`;
    if (loadedKeyRef.current === key) return;
    setUnityReady(false);
    setLoadProgress(0);
    const unityBase = import.meta.env.VITE_UNITY_URL || 'unity-build/index.html';
    frame.src = `${unityBase}?userId=${userId}&farmId=${farmId}`;
    loadedKeyRef.current = key;
  }, [active, userId, farmId]);

  // The Unity WebGL template (Assets/WebGLTemplates/Responsive/index.html, same-origin since it's
  // served from this app's own public/unity-build/) posts real load progress + a "loaded" signal
  // back to us, so this overlay reflects actual state rather than a fake animation.
  useEffect(() => {
    function onMessage(e) {
      if (e.source !== iframeRef.current?.contentWindow) return;
      if (e.data?.type === 'unity-progress') setLoadProgress(Math.round((e.data.progress || 0) * 100));
      else if (e.data?.type === 'unity-loaded') setUnityReady(true);
    }
    window.addEventListener('message', onMessage);
    return () => window.removeEventListener('message', onMessage);
  }, []);

  // Esc collapses out of the expanded fullscreen view.
  // Notify parent when fullscreen state changes so it can hide the Plots/3D Preview tab bar
  useEffect(() => { onExpandChange?.(isExpanded); }, [isExpanded, onExpandChange]);

  useEffect(() => {
    if (!isExpanded) return;
    function onKeyDown(e) {
      if (e.key === 'Escape') setIsExpanded(false);
    }
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [isExpanded]);

  return (
    <div
      id="scr-live"
      className={`scr${active === 'live' ? ' on' : ''}`}
      style={{ display: active === 'live' ? 'flex' : 'none', flexDirection: 'column', height: '100vh' }}
    >
      <div className="pg" style={{ flex: 1, display: 'flex', flexDirection: 'column', minHeight: 0 }}>
        {!isExpanded && (
          <div style={{ marginBottom: 16 }}>
            <div className="dg">Live 3D View</div>
            <div className="dt">Your farm, rendered live from real data</div>
          </div>
        )}
        <div
          style={
            isExpanded
              ? { position: 'fixed', inset: 0, zIndex: 9999, borderRadius: 0, overflow: 'hidden', background: '#000' }
              : { flex: 1, borderRadius: 'var(--r-lg)', overflow: 'hidden', border: '1px solid var(--border)', background: '#000', minHeight: 0, position: 'relative' }
          }
        >
          <iframe ref={iframeRef} id="unityFrame" src="" style={{ width: '100%', height: '100%', border: 0 }} allow="autoplay" title="Live Farm View" />

          {/* Home button only shown in normal (non-fullscreen) mode — in fullscreen the
              farmer is in the 3D environment and Escape is the only exit, keeping it clean */}
          {!isExpanded && (
            <button
              className="ib"
              onClick={() => onNav?.('dash')}
              title="Back to dashboard"
              aria-label="Back to dashboard"
              style={{ position: 'absolute', top: 64, left: 14, zIndex: 2, background: 'rgba(20,24,20,.55)', color: '#fff', backdropFilter: 'blur(6px)' }}
            >
              <svg className="ic"><use href="#i-home" /></svg>
            </button>
          )}

          <button
            className="ib"
            onClick={() => setIsExpanded(v => !v)}
            title={isExpanded ? 'Collapse' : 'Expand to full screen'}
            aria-label={isExpanded ? 'Collapse' : 'Expand to full screen'}
            style={{ position: 'absolute', top: 14, right: 14, zIndex: 2, background: 'rgba(20,24,20,.55)', color: '#fff', backdropFilter: 'blur(6px)' }}
          >
            <svg className="ic"><use href={isExpanded ? '#i-minimize' : '#i-maximize'} /></svg>
          </button>

          {!unityReady && (
            <div style={{ position: 'absolute', inset: 0, zIndex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'rgba(8,12,9,.7)' }}>
              <div className="ld" style={{ maxWidth: 360 }}>
                <div className="orb orb-logo">
                  <Logo size="sm" />
                </div>
                <div style={{ position: 'relative', zIndex: 1, width: '100%' }}>
                  <div className="ltit">Loading your live farm…</div>
                  <div className="lsub">Starting the 3D engine — Unity's own startup screen may briefly appear too</div>
                </div>
                <div className="lprogw" style={{ position: 'relative', zIndex: 1 }}>
                  <div className="lprogf" style={{ width: `${loadProgress}%` }}></div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
