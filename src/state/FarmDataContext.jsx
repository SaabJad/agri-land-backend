import { createContext, useContext, useRef, useState, useCallback } from 'react';

/* Equivalent of today's global `window.fd` (name, farm, userId, farmId, plots, crop, stage,
   computed) plus the loose globals `window.diagnosedStage`, `window._lastPreview`,
   `window._previewBaseline` that onboarding.js / diagnostic.js read and write across steps.

   These were plain mutable globals in the vanilla app because the onboarding wizard's steps
   are really one long, stateful procedure (collect plot -> run diagnostic -> submit -> poll)
   rather than independently-rendered views. To keep the port faithful without forcing every
   step into controlled-React-state for every field (which the task says NOT to redesign), this
   context exposes the same "mutable bag + force-update" shape via refs, alongside a couple of
   real useState slots for things that actually need to trigger a re-render (e.g. `fd` once the
   dashboard needs to read it). */
const FarmDataContext = createContext(null);

export function FarmDataProvider({ children }) {
  // fd: set once at launch() time (mirrors window.fd assignment) — dashboard/chat/etc. read it.
  const [fd, setFd] = useState(null);

  // diagnosedStage / lastPreview / previewBaseline: written during the diagnostic step (s4),
  // read again when collecting the plot and when re-running the diagnostic. Refs because they
  // are write-then-read-later values within the same wizard flow, not render-driving state.
  const diagnosedStageRef = useRef(null);
  const lastPreviewRef = useRef(null);
  const previewBaselineRef = useRef(null);

  const setDiagnosedStage = useCallback((v) => { diagnosedStageRef.current = v; }, []);
  const setLastPreview = useCallback((v) => { lastPreviewRef.current = v; }, []);
  const setPreviewBaseline = useCallback((v) => { previewBaselineRef.current = v; }, []);

  const value = {
    fd,
    setFd,
    diagnosedStageRef,
    lastPreviewRef,
    previewBaselineRef,
    setDiagnosedStage,
    setLastPreview,
    setPreviewBaseline,
  };

  return (
    <FarmDataContext.Provider value={value}>
      {children}
    </FarmDataContext.Provider>
  );
}

export function useFarmData() {
  const ctx = useContext(FarmDataContext);
  if (!ctx) throw new Error('useFarmData must be used within a FarmDataProvider');
  return ctx;
}
