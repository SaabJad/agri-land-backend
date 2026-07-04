import { useEffect, useRef, useState } from 'react';
import { Users, HEALTH_BASE } from '../../api/api.js';
import { useSession } from '../../state/SessionContext.jsx';
import Logo from '../Logo.jsx';
import { COUNTRY_CODES, DEFAULT_COUNTRY_CODE } from '../../utils/countryCodes.js';
import { useGoogleLogin } from '@react-oauth/google';

const PWD_RULES = [
  { id: 'len',     label: 'At least 8 characters',          test: p => p.length >= 8 },
  { id: 'upper',   label: 'At least 1 uppercase letter',    test: p => /[A-Z]/.test(p) },
  { id: 'lower',   label: 'At least 1 lowercase letter',    test: p => /[a-z]/.test(p) },
  { id: 'number',  label: 'At least 1 number',              test: p => /[0-9]/.test(p) },
  { id: 'special', label: 'At least 1 special character',   test: p => /[^A-Za-z0-9]/.test(p) },
];

function passwordValid(p) { return PWD_RULES.every(r => r.test(p)); }

function PasswordChecklist({ password }) {
  if (!password) return null;
  return (
    <ul style={{ listStyle: 'none', margin: '6px 0 10px', padding: 0, display: 'flex', flexDirection: 'column', gap: 4 }}>
      {PWD_RULES.map(r => {
        const ok = r.test(password);
        return (
          <li key={r.id} style={{ display: 'flex', alignItems: 'center', gap: 7, fontSize: 12, color: ok ? 'var(--green)' : 'var(--txt3)' }}>
            <span style={{ fontSize: 14, lineHeight: 1 }}>{ok ? '✓' : '○'}</span>
            {r.label}
          </li>
        );
      })}
    </ul>
  );
}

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

  // Pending state: set after Google check confirms this is a NEW user.
  // Holds { token, name, email } — NO account exists in DB yet.
  const [googlePending, setGooglePending] = useState(null);
  const [googlePass, setGooglePass] = useState('');
  const [googlePass2, setGooglePass2] = useState('');
  const [googlePassErr, setGooglePassErr] = useState('');
  const [googlePassBusy, setGooglePassBusy] = useState(false);

  // Verification screen state — shown after any signup (Google or regular)
  // pendingVerification = { user, registeredName } — account exists, waiting for OTP
  const [pendingVerification, setPendingVerification] = useState(null);
  const [otpDigits, setOtpDigits] = useState(['', '', '', '', '', '']);
  const [otpErr, setOtpErr] = useState('');
  const [otpBusy, setOtpBusy] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);
  const otpRefs = useRef([]);

  function handleOtpInput(index, value) {
    const digit = value.replace(/\D/g, '').slice(-1);
    const next = [...otpDigits];
    next[index] = digit;
    setOtpDigits(next);
    setOtpErr('');
    if (digit && index < 5) otpRefs.current[index + 1]?.focus();
  }

  function handleOtpKeyDown(index, e) {
    if (e.key === 'Backspace' && !otpDigits[index] && index > 0) {
      otpRefs.current[index - 1]?.focus();
    }
  }

  function handleOtpPaste(e) {
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6);
    if (!pasted) return;
    e.preventDefault();
    const next = [...otpDigits];
    for (let i = 0; i < 6; i++) next[i] = pasted[i] || '';
    setOtpDigits(next);
    otpRefs.current[Math.min(pasted.length, 5)]?.focus();
  }

  async function submitOtp() {
    const code = otpDigits.join('');
    if (code.length < 6) { setOtpErr('Enter the full 6-digit code.'); return; }
    setOtpBusy(true);
    setOtpErr('');
    try {
      await Users.verifyEmail(pendingVerification.user.email, code);
      const { user, registeredName } = pendingVerification;
      setPendingVerification(null);
      onAuthed(user, registeredName);
    } catch (err) {
      setOtpErr(err.message || 'Incorrect code — please try again.');
    } finally {
      setOtpBusy(false);
    }
  }

  async function resendOtp() {
    if (resendCooldown > 0) return;
    try {
      await Users.resendVerification(pendingVerification.user.email);
      setOtpErr('');
      setResendCooldown(60);
      const t = setInterval(() => setResendCooldown(c => { if (c <= 1) { clearInterval(t); return 0; } return c - 1; }), 1000);
    } catch (_) {}
  }

  async function completeGoogleSignup() {
    setGooglePassErr('');
    if (!passwordValid(googlePass)) { setGooglePassErr('Password does not meet all requirements below.'); return; }
    if (googlePass !== googlePass2) { setGooglePassErr('Passwords do not match.'); return; }
    setGooglePassBusy(true);
    try {
      const user = await Users.googleComplete(googlePending.token, googlePass);
      Session.clear();
      Session.userId = user.id;
      Session.save();
      setGooglePending(null);
      setPendingVerification({ user: { ...user, full_name: googlePending.name }, registeredName: googlePending.name, otpDebug: user.otp_debug || null });
    } catch (err) {
      setGooglePassErr(err.message || 'Failed to create account — please try again.');
    } finally {
      setGooglePassBusy(false);
    }
  }

  const handleGoogleLogin = useGoogleLogin({
    onSuccess: async (tokenResponse) => {
      setGoogleBusy(true);
      setGoogleErr('');
      try {
        const token = tokenResponse.access_token;

        // Step 1: check only — no DB write
        const check = await Users.googleCheck(token);

        if (check.is_new) {
          // New user — store token and show password form.
          // Account will only be created once they submit a password.
          setGooglePending({ token, name: check.full_name, email: check.email });
        } else {
          // Returning user — complete sign-in directly (no password needed)
          const user = await Users.googleComplete(token);
          Session.clear();
          Session.userId = user.id;
          Session.save();
          const hasFarms = user.has_farms === true;
          if (hasFarms) {
            onAuthed(user);                          // existing farm → dashboard
          } else {
            onAuthed(user, user.full_name);          // no farm yet → wizard
          }
        }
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
      Session.clear();
      Session.userId = user.id;
      Session.save();
      onAuthed(user);
    } catch (err) {
      if (err.message === 'EMAIL_NOT_VERIFIED') {
        // Backend re-sent the OTP — show the verification screen
        const tempUser = { id: null, email, full_name: '' };
        Session.clear();
        setPendingVerification({ user: tempUser, registeredName: null });
      } else if (isNetworkError(err)) {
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
    if (!passwordValid(pass)) { setRegErr('Password does not meet all requirements.'); return; }
    if (pass !== pass2) { setRegErr('Passwords do not match.'); return; }

    setRegBusy(true);
    try {
      const user = await Users.create({ email, password: pass, full_name: name, phone_number: phone });
      Session.userId = user.id;
      Session.save();
      setPendingVerification({ user, registeredName: name, otpDebug: user.otp_debug || null });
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

  // ── Email verification (OTP) screen ──────────────────────────────────────
  if (pendingVerification) {
    const email = pendingVerification.user.email;
    const masked = email ? email.replace(/(.{2})(.*)(@.*)/, (_, a, b, c) => a + '*'.repeat(Math.max(2, b.length)) + c) : '';
    return (
      <div id="s0" className="au">
        <div style={{ display: 'flex', justifyContent: 'center', margin: '0 auto 20px' }}>
          <Logo size="lg" />
        </div>
        <h1 className="stitle" style={{ textAlign: 'center' }}>Check your email</h1>
        <p className="ssub" style={{ textAlign: 'center' }}>
          We sent a 6-digit verification code to <strong style={{ color: 'var(--txt)' }}>{masked}</strong>. Enter it below to confirm your account.
        </p>

        {/* 6-box OTP input */}
        <div style={{ display: 'flex', gap: 10, justifyContent: 'center', margin: '28px 0 8px' }} onPaste={handleOtpPaste}>
          {otpDigits.map((d, i) => (
            <input
              key={i}
              ref={el => otpRefs.current[i] = el}
              type="text"
              inputMode="numeric"
              maxLength={1}
              value={d}
              onChange={e => handleOtpInput(i, e.target.value)}
              onKeyDown={e => handleOtpKeyDown(i, e)}
              style={{
                width: 48, height: 58, textAlign: 'center', fontSize: 26, fontWeight: 700,
                fontFamily: 'monospace', borderRadius: 'var(--r-md)',
                border: `2px solid ${d ? 'var(--green)' : 'var(--border)'}`,
                background: 'var(--bg-elev)', color: 'var(--txt)',
                outline: 'none', transition: 'border-color .15s',
              }}
              autoFocus={i === 0}
            />
          ))}
        </div>

        {otpErr && <div className="auth-err" style={{ marginBottom: 8, textAlign: 'center' }}>{otpErr}</div>}

        <button className="btnp" onClick={submitOtp} disabled={otpBusy} style={{ marginTop: 28 }}>
          {otpBusy ? <span style={{ opacity: .6 }}>Verifying…</span> : <><svg className="ic ic-sm"><use href="#i-arrow-right" /></svg> Verify &amp; Continue</>}
        </button>

        <div style={{ textAlign: 'center', marginTop: 16 }}>
          <button
            onClick={resendOtp}
            disabled={resendCooldown > 0}
            style={{ background: 'none', border: 'none', color: resendCooldown > 0 ? 'var(--txt3)' : 'var(--green)', fontSize: 13, cursor: resendCooldown > 0 ? 'default' : 'pointer' }}
          >
            {resendCooldown > 0 ? `Resend code in ${resendCooldown}s` : "Didn't receive it? Resend code"}
          </button>
        </div>

        <button
          onClick={() => setPendingVerification(null)}
          style={{ width: '100%', marginTop: 8, background: 'none', border: 'none', color: 'var(--txt3)', fontSize: 13, cursor: 'pointer' }}
        >
          ← Back to sign in
        </button>
      </div>
    );
  }

  // ── Google new-user password step ─────────────────────────────────────────
  if (googlePending) {
    return (
      <div id="s0" className="au">
        <div style={{ display: 'flex', justifyContent: 'center', margin: '0 auto 20px' }}>
          <Logo size="lg" />
        </div>
        <h1 className="stitle" style={{ textAlign: 'center' }}>One last step</h1>
        <p className="ssub" style={{ textAlign: 'center' }}>
          Welcome, <strong>{googlePending.name}</strong>! Set a password for your AgriLand account so you can also sign in with email.
        </p>

        <div className="fg" style={{ marginTop: 24 }}>
          <label className="flbl">Password</label>
          <input
            className="fin" type="password"
            value={googlePass}
            onChange={e => setGooglePass(e.target.value)}
            placeholder="Create a strong password"
            autoComplete="new-password"
            autoFocus
          />
          <PasswordChecklist password={googlePass} />
        </div>
        <div className="fg">
          <label className="flbl">Confirm Password</label>
          <input
            className="fin" type="password"
            value={googlePass2}
            onChange={e => setGooglePass2(e.target.value)}
            placeholder="••••••••"
            autoComplete="new-password"
            onKeyDown={e => e.key === 'Enter' && completeGoogleSignup()}
          />
        </div>

        {googlePassErr && <div className="auth-err" style={{ marginBottom: 8 }}>{googlePassErr}</div>}

        <button className="btnp" onClick={completeGoogleSignup} disabled={googlePassBusy}>
          {googlePassBusy
            ? <span style={{ opacity: .6 }}>Saving…</span>
            : <><svg className="ic ic-sm"><use href="#i-leaf" /></svg> Set Password &amp; Continue</>
          }
        </button>

        <button
          onClick={() => { setGooglePending(null); setGooglePass(''); setGooglePass2(''); setGooglePassErr(''); }}
          style={{ width: '100%', marginTop: 10, background: 'none', border: 'none', color: 'var(--txt3)', fontSize: 13, cursor: 'pointer' }}
        >
          ← Back to sign in
        </button>
      </div>
    );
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
          <div className="fg">
            <label className="flbl">Password</label>
            <input className="fin" type="password" value={regPass} onChange={e => setRegPass(e.target.value)} placeholder="Create a strong password" autoComplete="new-password" />
            <PasswordChecklist password={regPass} />
          </div>
          <div className="fg">
            <label className="flbl">Confirm Password</label>
            <input className="fin" type="password" value={regPass2} onChange={e => setRegPass2(e.target.value)} placeholder="••••••••" autoComplete="new-password" />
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
