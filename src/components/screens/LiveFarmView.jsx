import { useEffect, useRef, useState } from 'react';

/* Embedded Unity WebGL build — sets the iframe src exactly once, carrying the logged-in farmer's
   userId/farmId so FarmAdvisorConfig.cs's WebGL branch loads the right farm.

   CRITICAL: this component is always mounted inside Shell (never conditionally rendered) so the
   <iframe> never unmounts when switching tabs — otherwise the ~140MB Unity build would reload
   from scratch every time. The `loadedRef` guard mirrors today's module-level `liveFarmViewLoaded`
   flag: once src is set, it is never changed again for the lifetime of the app, even if the user
   revisits this screen or userId/farmId values change later. Expand/collapse and the loading
   overlay only ever change CSS around this same iframe node — never remount it. */
export default function LiveFarmView({ active, userId, farmId, onNav }) {
  const iframeRef = useRef(null);
  // Tracks which farm is currently loaded into the iframe (not just whether *a* farm has ever
  // loaded) — re-signing up or switching accounts in the same tab gives a new userId/farmId, and
  // the iframe must reload to pick it up. Re-rendering this component on every tab switch must
  // NOT reload it though, so we only set src when the key actually changes.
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
    frame.src = `unity-build/index.html?userId=${userId}&farmId=${farmId}`;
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

          <button
            className="ib"
            onClick={() => onNav?.('dash')}
            title="Back to dashboard"
            aria-label="Back to dashboard"
            style={{ position: 'absolute', top: 64, left: 14, zIndex: 2, background: 'rgba(20,24,20,.55)', color: '#fff', backdropFilter: 'blur(6px)' }}
          >
            <svg className="ic"><use href="#i-home" /></svg>
          </button>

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
                <div className="orb">
                  <svg viewBox="0 0 24 24" style={{ width: 36, height: 36, stroke: '#fff', strokeWidth: 2, fill: 'none', strokeLinecap: 'round', strokeLinejoin: 'round' }}>
                    <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10z" />
                    <path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12" />
                  </svg>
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
