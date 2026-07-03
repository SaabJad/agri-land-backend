import { useRef, useState } from 'react';
import IconSprite from './components/IconSprite.jsx';
import Onboarding from './components/onboarding/Onboarding.jsx';
import Shell from './components/layout/Shell.jsx';
import ApiStatusToast from './components/ApiStatusToast.jsx';
import DesignSystemPreview from './components/screens/DesignSystemPreview.jsx';
import Landing from './components/landing/Landing.jsx';
import { SessionProvider, useSession } from './state/SessionContext.jsx';
import { FarmDataProvider, useFarmData } from './state/FarmDataContext.jsx';
import { ThemeProvider } from './state/ThemeContext.jsx';
import { GoogleOAuthProvider } from '@react-oauth/google';

// Temporary, isolated entry point for reviewing the new design system before it touches any
// real page — completely bypasses onboarding/session/farm state. Remove once the redesign is
// approved and rollout begins (or leave it; it's inert otherwise).
const isDesignSystemPreview = new URLSearchParams(window.location.search).get('preview') === 'design-system';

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
  const Session = useSession();
  const { fd, setFd } = useFarmData();
  const [setupSkipped, setSetupSkipped] = useState(false);
  const [resumeData, setResumeData] = useState(null);
  const [returnTab, setReturnTab] = useState('dash'); // which tab to show after wizard completes
  const [apiStatus, setApiStatus] = useState(null);
  const toastTimerRef = useRef(null);
  // One-way flip — once a visitor clicks through the landing hero, it never reappears for the
  // rest of this session (including if they later resume setup, which sets fd back to null).
  const [showLanding, setShowLanding] = useState(true);

  function showApiStatus(msg, type) {
    setApiStatus({ msg, type });
    clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => setApiStatus(null), 3500);
  }

  function handleLaunch(builtFd, skipped) {
    // IMPORTANT: post farmContext to the Vite middleware BEFORE setting fd.
    // Setting fd causes a React re-render → LiveFarmView gets a new farmId → Unity iframe
    // starts loading → immediately requests /unity-build/StreamingAssets/farm_structure.json.
    // If farmContext isn't set yet, the middleware falls back to the static demo file which
    // has demo plots — that's why Unity was showing 3 plots when the user only added 1.
    const doLaunch = () => {
      setSetupSkipped(!!skipped);
      setResumeData(null);
      setFd(builtFd);
    };

    if (builtFd?.farmId && builtFd?.userId) {
      fetch('/dev/farm-context', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ farmId: builtFd.farmId, userId: builtFd.userId }),
      })
        .then(doLaunch)
        .catch(doLaunch); // always launch even if the dev endpoint doesn't exist (production)
    } else {
      doLaunch();
    }
  }

  function handleResumeSetup() {
    setReturnTab('plotsLive'); // after Add Plot, return to My Plots
    setResumeData(fd);
    setSetupSkipped(false);
    setFd(null);
  }

  function handleLogout() {
    Session.clear();
    setResumeData(null);
    setSetupSkipped(false);
    setFd(null);
  }

  // Edit an existing plot: pre-fill the wizard with this plot's data.
  // Keep the ORIGINAL fd (with the plot still in it) so that cancelling the edit
  // restores the plot correctly. The wizard filters it out of plotsArr internally.
  function handleEditPlot(plot) {
    setReturnTab('plotsLive');
    setResumeData({ ...fd, editingPlot: plot });
    setSetupSkipped(false);
    setFd(null);
  }

  // Cancel wizard and return to My Plots — routes through handleLaunch so the
  // /dev/farm-context POST fires before Shell renders (same path as normal launch).
  function handleCancelWizard() {
    if (!resumeData) return;
    const { editingPlot: _removed, ...cleanFd } = resumeData;
    setResumeData(null);
    handleLaunch(cleanFd, false);
  }

  return (
    <>
      <Leaves />
      <IconSprite />
      {fd ? (
        <Shell fd={fd} setupSkipped={setupSkipped} onResumeSetup={handleResumeSetup} onEditPlot={handleEditPlot} initialTab={returnTab} showApiStatus={showApiStatus} onLogout={handleLogout} />
      ) : showLanding ? (
        <Landing onEnter={() => setShowLanding(false)} />
      ) : (
        <Onboarding
          onLaunch={handleLaunch}
          onCancel={resumeData ? handleCancelWizard : null}
          showApiStatus={showApiStatus}
          resumeData={resumeData}
        />
      )}
      <ApiStatusToast status={apiStatus} />
    </>
  );
}

export default function App() {
  if (isDesignSystemPreview) {
    return (
      <ThemeProvider>
        <DesignSystemPreview />
      </ThemeProvider>
    );
  }

  return (
    <GoogleOAuthProvider clientId="814942142858-2q49acdrq66cv5h8spj93likgikuuluu.apps.googleusercontent.com">
      <ThemeProvider>
        <SessionProvider>
          <FarmDataProvider>
            <AppInner />
          </FarmDataProvider>
        </SessionProvider>
      </ThemeProvider>
    </GoogleOAuthProvider>
  );
}
