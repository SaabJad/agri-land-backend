import { useEffect, useRef, useState } from 'react';
import { Users, HEALTH_BASE } from '../../api/api.js';
import { useSession } from '../../state/SessionContext.jsx';
import Logo from '../Logo.jsx';
import { COUNTRY_CODES, DEFAULT_COUNTRY_CODE } from '../../utils/countryCodes.js';
import { useGoogleLogin } from '@react-oauth/google';

/* Auth screen (s0) — login/register tabs, server-status indicator, demo-mode button.
   Ported from onboarding.js's authTab/doLogin/doRegister/enterDemoMode/isBackendUp logic. */

function isNetworkError(e) {
  const msg = (e.message || '').toLowerCase();
  return msg.includes('failed to fetch') ||
    msg.includes('load failed') ||
    msg.includes('network') ||
    msg.includes('networkerror') ||
    msg.includes('err_connection_refused');
}

export default function Auth({ onAuthed, showApiStatus }) {
  const Session = useSession();
  const [googleBusy, setGoogleBusy] = useState(false);
  const [googleErr, setGoogleErr] = useState('');

  const handleGoogleLogin = useGoogleLogin({
    onSuccess: async (tokenResponse) => {
      setGoogleBusy(true);
      setGoogleErr('');
      try {
        // Exchange the access token for an ID token via Google userinfo
        const infoRes = await fetch('https://www.googleapis.com/oauth2/v3/userinfo', {
          headers: { Authorization: `Bearer ${tokenResponse.access_token}` },
        });
        const info = await infoRes.json();
        const user = await Users.googleAuth(tokenResponse.access_token);
        const resolvedName = info.name || user.full_name || 'Farmer';
        Session.clear();
        Session.userId = user.id;
        Session.save();
        // Pass the name — loadExistingFarm will decide: existing farm → dashboard,
        // no farm yet → wizard (same path as normal registration, no password needed)
        onAuthed({ ...user, full_name: resolvedName });
      } catch (err) {
        setGoogleErr('Google sign-in failed — please try again.');
      } finally {
        setGoogleBusy(false);
      }
    },
    onError: () => setGoogleErr('Google sign-in was cancelled or failed.'),
  });
  const [tab, setTab] = useState('login');
  const [serverStatus, setServerStatus] = useState('pending'); // 'ok' | 'err' | 'pending'

  const [loginEmail, setLoginEmail] = useState('');
  const [loginPass, setLoginPass] = useState('');
  const [loginErr, setLoginErr] = useState('');
  const [loginBusy, setLoginBusy] = useState(false);

  const [regName, setRegName] = useState('');
  const [regEmail, setRegEmail] = useState('');
  const [regCountryCode, setRegCountryCode] = useState(DEFAULT_COUNTRY_CODE);
  const [regPhone, setRegPhone] = useState('');
  const [regPass, setRegPass] = useState('');
  const [regPass2, setRegPass2] = useState('');
  const [regErr, setRegErr] = useState('');
  const [regBusy, setRegBusy] = useState(false);

  const checkedRef = useRef(false);
  useEffect(() => {
    if (checkedRef.current) return;
    checkedRef.current = true;
    (async () => {
      try {
        const r = await fetch(HEALTH_BASE + '/health', { signal: AbortSignal.timeout(3000) });
        setServerStatus(r.ok ? 'ok' : 'err');
      } catch (_) {
        setServerStatus('err');
      }
    })();
  }, []);

  async function doLogin(e) {
    e.preventDefault();
    setLoginErr('');
    const email = loginEmail.trim();
    const pass = loginPass;
    if (!email || !pass) { setLoginErr('Please enter your email and password.'); return; }

    setLoginBusy(true);
    try {
      const user = await Users.login(email, pass);
      // Clear any stale farmId/plotIds from a previous session before setting the new userId —
      // an old cached farmId (e.g. from before a DB wipe) would make Unity request a
      // non-existent farm and show a blank 3D view.
      Session.clear();
      Session.userId = user.id;
      Session.save();
      onAuthed(user);
    } catch (err) {
      if (isNetworkError(err)) {
        setLoginErr('⚠️ Cannot reach the server. The backend may be temporarily down — try again shortly, or use Demo Mode below.');
      } else {
        setLoginErr(err.message || 'Login failed — check your credentials.');
      }
    } finally {
      setLoginBusy(false);
    }
  }

  async function doRegister(e) {
    e.preventDefault();
    setRegErr('');
    const name = regName.trim();
    const email = regEmail.trim();
    const phone = regPhone.trim() ? `${regCountryCode} ${regPhone.trim()}` : '';
    const pass = regPass;
    const pass2 = regPass2;
    if (!name || !email || !pass) { setRegErr('Name, email and password are required.'); return; }
    if (pass !== pass2) { setRegErr('Passwords do not match.'); return; }
    if (pass.length < 8) { setRegErr('Password must be at least 8 characters.'); return; }

    setRegBusy(true);
    try {
      const user = await Users.create({ email, password: pass, full_name: name, phone_number: phone });
      Session.userId = user.id;
      Session.save();
      onAuthed(user, name);
    } catch (err) {
      if (isNetworkError(err)) {
        setRegErr('⚠️ Cannot reach the server. The backend may be temporarily down — try again shortly, or use Demo Mode below.');
      } else {
        setRegErr(err.message || 'Registration failed — email may already be in use.');
      }
    } finally {
      setRegBusy(false);
    }
  }

  function enterDemoMode() {
    Session.userId = null;
    Session.farmId = null;
    Session.plotIds = [];
    const name = regName.trim() || 'Ahmad';
    onAuthed({ id: null, full_name: name }, name);
    showApiStatus?.('Demo mode — backend offline', 'pending');
  }

  return (
    <div id="s0" className="au">
      <div style={{ display: 'flex', justifyContent: 'center', margin: '0 auto 20px' }}>
        <Logo size="lg" />
      </div>
      <h1 className="stitle" style={{ textAlign: 'center' }}>AgriLand</h1>
      <p className="ssub" style={{ textAlign: 'center' }}>AI-powered smart farming intelligence. Sign in or create your account to get started.</p>


      {/* Google Sign-In */}
      <button
        onClick={() => handleGoogleLogin()}
        disabled={googleBusy}
        style={{
          width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center',
          gap: 12, padding: '12px 20px', borderRadius: 'var(--r-lg)',
          border: '1.5px solid var(--border)', background: 'var(--bg-elev)',
          color: 'var(--txt)', fontSize: 14, fontWeight: 600, cursor: 'pointer',
          marginBottom: 16, transition: 'border-color .15s',
        }}
      >
        {/* Google G icon */}
        <svg width="18" height="18" viewBox="0 0 48 48">
          <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>
          <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/>
          <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/>
          <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/>
        </svg>
        {googleBusy ? 'Connecting…' : 'Continue with Google'}
      </button>
      {googleErr && <div className="auth-err" style={{ marginBottom: 8 }}>{googleErr}</div>}

      {/* Divider */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
        <div style={{ flex: 1, height: 1, background: 'var(--border)' }}/>
        <span style={{ fontSize: 11.5, color: 'var(--txt3)', fontWeight: 600 }}>or</span>
        <div style={{ flex: 1, height: 1, background: 'var(--border)' }}/>
      </div>

      <div style={{ display: 'flex', background: 'var(--bg-sunken)', borderRadius: 'var(--r-md)', padding: 4, marginBottom: 24, gap: 4 }}>
        <button id="tabLogin" className={`auth-tab${tab === 'login' ? ' on' : ''}`} onClick={() => setTab('login')}>Sign In</button>
        <button id="tabRegister" className={`auth-tab${tab === 'register' ? ' on' : ''}`} onClick={() => setTab('register')}>Create Account</button>
      </div>

      {tab === 'login' && (
        <div id="authLogin">
          <div className="fg"><label className="flbl">Email</label><input className="fin" type="email" value={loginEmail} onChange={e => setLoginEmail(e.target.value)} placeholder="farmer@example.com" autoComplete="email" /></div>
          <div className="fg"><label className="flbl">Password</label><input className="fin" type="password" value={loginPass} onChange={e => setLoginPass(e.target.value)} placeholder="••••••••" autoComplete="current-password" /></div>
          {loginErr && <div id="authErr" className="auth-err">{loginErr}</div>}
          <button className="btnp" onClick={doLogin} disabled={loginBusy}>
            {loginBusy ? <span style={{ opacity: .6 }}>Signing in…</span> : (<><svg className="ic ic-sm"><use href="#i-arrow-right" /></svg> Sign In</>)}
          </button>
        </div>
      )}

      {tab === 'register' && (
        <div id="authRegister">
          <div className="fg"><label className="flbl">Full Name</label><input className="fin" type="text" value={regName} onChange={e => setRegName(e.target.value)} placeholder="Ahmad Hassan" /></div>
          <div className="fg"><label className="flbl">Email</label><input className="fin" type="email" value={regEmail} onChange={e => setRegEmail(e.target.value)} placeholder="farmer@example.com" autoComplete="email" /></div>
          <div className="fg">
            <label className="flbl">Phone (optional)</label>
            <div style={{ display: 'flex', gap: 8 }}>
              <select
                className="fin"
                value={regCountryCode}
                onChange={e => setRegCountryCode(e.target.value)}
                style={{ flex: '0 0 110px', paddingLeft: 10, paddingRight: 28 }}
                aria-label="Country code"
              >
                {COUNTRY_CODES.map(c => (
                  <option key={c.iso} value={c.code}>{c.code} {c.iso}</option>
                ))}
              </select>
              <input className="fin" type="tel" value={regPhone} onChange={e => setRegPhone(e.target.value)} placeholder="70 123 456" style={{ flex: 1 }} />
            </div>
          </div>
          <div className="fr">
            <div className="fg"><label className="flbl">Password</label><input className="fin" type="password" value={regPass} onChange={e => setRegPass(e.target.value)} placeholder="••••••••" autoComplete="new-password" /></div>
            <div className="fg"><label className="flbl">Confirm</label><input className="fin" type="password" value={regPass2} onChange={e => setRegPass2(e.target.value)} placeholder="••••••••" autoComplete="new-password" /></div>
          </div>
          {regErr && <div id="authErr2" className="auth-err">{regErr}</div>}
          <button className="btnp" onClick={doRegister} disabled={regBusy}>
            {regBusy ? <span style={{ opacity: .6 }}>Creating account…</span> : (<><svg className="ic ic-sm"><use href="#i-leaf" /></svg> Create Account &amp; Start</>)}
          </button>
        </div>
      )}

    </div>
  );
}
