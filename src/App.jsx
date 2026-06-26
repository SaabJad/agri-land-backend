import { useRef, useState } from 'react';
import IconSprite from './components/IconSprite.jsx';
import Onboarding from './components/onboarding/Onboarding.jsx';
import Shell from './components/layout/Shell.jsx';
import ApiStatusToast from './components/ApiStatusToast.jsx';
import { SessionProvider } from './state/SessionContext.jsx';
import { FarmDataProvider, useFarmData } from './state/FarmDataContext.jsx';
import { ThemeProvider } from './state/ThemeContext.jsx';

/* Floating leaf particles (#leaves) — 9 decorative leaves, ported verbatim from index.html. */
function Leaves() {
  const leafPath = 'M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10z';
  const stemPath = 'M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12';
  const withStem = [true, false, true, false, true, false, true, false, true];
  return (
    <div id="leaves" aria-hidden="true">
      {withStem.map((hasStem, i) => (
        <div className={`leaf l${i + 1}`} key={i}>
          <svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
            <path d={leafPath} />
            {hasStem && <path d={stemPath} />}
          </svg>
        </div>
      ))}
    </div>
  );
}

function AppInner() {
  const { fd, setFd } = useFarmData();
  const [setupSkipped, setSetupSkipped] = useState(false);
  const [resumeData, setResumeData] = useState(null);
  const [apiStatus, setApiStatus] = useState(null);
  const toastTimerRef = useRef(null);

  function showApiStatus(msg, type) {
    setApiStatus({ msg, type });
    clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => setApiStatus(null), 3500);
  }

  function handleLaunch(builtFd, skipped) {
    setSetupSkipped(!!skipped);
    setResumeData(null);
    setFd(builtFd);
  }

  function handleResumeSetup() {
    // Re-enter the onboarding flow to add more plots (mirrors resumeSetup() in onboarding.js,
    // which re-shows #ob-wrap and jumps straight into addAnotherPlot() without losing the
    // farmer's name/farm/plots collected so far).
    setResumeData(fd);
    setSetupSkipped(false);
    setFd(null);
  }

  return (
    <>
      <Leaves />
      <IconSprite />
      {fd ? (
        <Shell fd={fd} setupSkipped={setupSkipped} onResumeSetup={handleResumeSetup} showApiStatus={showApiStatus} />
      ) : (
        <Onboarding
          onLaunch={handleLaunch}
          showApiStatus={showApiStatus}
          resumeData={resumeData}
        />
      )}
      <ApiStatusToast status={apiStatus} />
    </>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <SessionProvider>
        <FarmDataProvider>
          <AppInner />
        </FarmDataProvider>
      </SessionProvider>
    </ThemeProvider>
  );
}
