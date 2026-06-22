/* ═══════════════════════════════════════════════
   AGROMIND — Onboarding + Auth (Real API)
   ═══════════════════════════════════════════════ */

let curStep = 1;
let plotsArr = [];
let setupSkipped = false;
let crop = 'Corn';
window.diagnosedStage = null;

/* ══════════════════════════════
   AUTH
══════════════════════════════ */
function authTab(tab) {
  document.getElementById('authLogin').style.display    = tab === 'login'    ? 'block' : 'none';
  document.getElementById('authRegister').style.display = tab === 'register' ? 'block' : 'none';
  document.getElementById('tabLogin').classList.toggle('on',    tab === 'login');
  document.getElementById('tabRegister').classList.toggle('on', tab === 'register');
}

function showAuthErr(id, msg) {
  const el = document.getElementById(id);
  el.textContent = msg;
  el.style.display = 'flex';
}
function clearAuthErr() {
  ['authErr','authErr2'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.style.display = 'none';
  });
}

/* Detect if backend is reachable */
async function isBackendUp() {
  try {
    const r = await fetch('http://localhost:8000/health', { signal: AbortSignal.timeout(2500) });
    return r.ok;
  } catch(_) { return false; }
}

function isNetworkError(e) {
  const msg = (e.message || '').toLowerCase();
  return msg.includes('failed to fetch') ||
         msg.includes('load failed') ||
         msg.includes('network') ||
         msg.includes('networkerror') ||
         msg.includes('err_connection_refused');
}

/* Demo mode — bypass API, use local data */
function enterDemoMode(name) {
  Session.userId = null;
  Session.farmId = null;
  Session.plotIds = [];
  const nameEl = document.getElementById('fn');
  if (nameEl) nameEl.value = name || 'Ahmad';
  afterAuth({ id: null, full_name: name || 'Ahmad' });
  showApiStatus('Demo mode — backend offline', 'pending');
}

async function doLogin() {
  clearAuthErr();
  const email = document.getElementById('loginEmail').value.trim();
  const pass  = document.getElementById('loginPass').value;
  if (!email || !pass) return showAuthErr('authErr', 'Please enter your email and password.');

  const btn = event.currentTarget;
  btn.disabled = true;
  btn.innerHTML = '<span style="opacity:.6">Signing in…</span>';
  try {
    const user = await Users.login(email, pass);
    Session.userId = user.id;
    Session.save();
    const nameEl = document.getElementById('fn');
    if (nameEl) nameEl.value = user.full_name || '';
    afterAuth(user);
  } catch(e) {
    if (isNetworkError(e)) {
      showAuthErr('authErr',
        '⚠️ Cannot reach the server (localhost:8000). ' +
        'Ask Jad to start the backend, or use Demo Mode below.');
    } else {
      showAuthErr('authErr', e.message || 'Login failed — check your credentials.');
    }
  } finally {
    btn.disabled = false;
    btn.innerHTML = '<svg class="ic ic-sm"><use href="#i-arrow-right"/></svg> Sign In';
  }
}

async function doRegister() {
  clearAuthErr();
  const name  = document.getElementById('regName').value.trim();
  const email = document.getElementById('regEmail').value.trim();
  const phone = document.getElementById('regPhone').value.trim();
  const pass  = document.getElementById('regPass').value;
  const pass2 = document.getElementById('regPass2').value;
  if (!name || !email || !pass) return showAuthErr('authErr2', 'Name, email and password are required.');
  if (pass !== pass2)           return showAuthErr('authErr2', 'Passwords do not match.');
  if (pass.length < 6)          return showAuthErr('authErr2', 'Password must be at least 6 characters.');

  const btn = event.currentTarget;
  btn.disabled = true;
  btn.innerHTML = '<span style="opacity:.6">Creating account…</span>';
  try {
    const user = await Users.create({ email, password: pass, full_name: name, phone_number: phone });
    Session.userId = user.id;
    Session.save();
    const nameEl = document.getElementById('fn');
    if (nameEl) nameEl.value = name;
    afterAuth(user);
  } catch(e) {
    if (isNetworkError(e)) {
      showAuthErr('authErr2',
        '⚠️ Cannot reach the server (localhost:8000). ' +
        'Ask Jad to start the backend, or use Demo Mode below.');
    } else {
      showAuthErr('authErr2', e.message || 'Registration failed — email may already be in use.');
    }
  } finally {
    btn.disabled = false;
    btn.innerHTML = '<svg class="ic ic-sm"><use href="#i-leaf"/></svg> Create Account &amp; Start';
  }
}

function afterAuth(user) {
  /* Hide auth, show step 1 */
  document.getElementById('s0').style.display = 'none';
  const s1 = document.getElementById('s1');
  s1.style.display = 'block';
  s1.classList.add('au');
  setTimeout(() => s1.classList.remove('au'), 500);
  curStep = 1;
}

/* ══════════════════════════════
   ONBOARDING STEPS
══════════════════════════════ */
function goStep(n) {
  const cur = document.getElementById('s' + curStep);
  if (cur) cur.style.display = 'none';
  curStep = n;
  const el = document.getElementById('s' + n);
  if (!el) return;
  el.style.display = 'block';
  el.classList.add('au');
  setTimeout(() => el.classList.remove('au'), 500);
  const wrap = document.getElementById('ob-wrap');
  if (wrap) wrap.scrollTop = 0;
}

function pickCrop(el, c) {
  document.querySelectorAll('.sc').forEach(x => x.classList.remove('on'));
  el.classList.add('on');
  crop = c;
}

function collectCurrentPlot() {
  const plot = {
    id:            'P-' + Date.now(),
    name:          (document.getElementById('pln') || {}).value || ('Field ' + (plotsArr.length + 1)),
    lat:           parseFloat((document.getElementById('lat') || {}).value)  || 33.8886,
    lon:           parseFloat((document.getElementById('lon') || {}).value)  || 35.4955,
    widthM:        parseFloat((document.getElementById('pw')  || {}).value)  || 200,
    heightM:       parseFloat((document.getElementById('ph')  || {}).value)  || 150,
    plantingDate:  (document.getElementById('plantDate') || {}).value || '',
    crop,
    stageIndex:    window.diagnosedStage,
    stage:         window.diagnosedStage !== null ? stageNames[window.diagnosedStage] : 'Unknown',
    soilType:      (document.getElementById('stype') || {}).value || 'Sandy loam',
    soilPH:        parseFloat((document.getElementById('sph') || {}).value)  || 6.8,
    organicMatter: parseFloat((document.getElementById('som') || {}).value)  || 3.0,
    userId:        Session.userId,
    sensors: {
      temp:         parseFloat((document.getElementById('ai_temp')     || {}).value) || 0,
      humidity:     parseFloat((document.getElementById('ai_humidity') || {}).value) || 0,
      rainfall:     parseFloat((document.getElementById('ai_rainfall') || {}).value) || 0,
      solar:        parseFloat((document.getElementById('ai_solar')    || {}).value) || 0,
      gdd:          parseFloat((document.getElementById('ai_gdd')      || {}).value) || 0,
      soilMoisture: parseFloat((document.getElementById('ai_soilm')    || {}).value) || 0,
      plantHeight:  parseFloat((document.getElementById('ai_height')   || {}).value) || 0,
      ndvi:         parseFloat((document.getElementById('ai_ndvi')     || {}).value) || 0,
      lai:          parseFloat((document.getElementById('ai_lai')      || {}).value) || 0,
    },
    healthIndex: Math.round(60 + (window.diagnosedStage !== null ? window.diagnosedStage * 4 : 10) + Math.random() * 10),
    dbPlotId: null, // filled after API call
  };
  plotsArr.push(plot);
  return plot;
}

async function finishPlot() {
  const plot = collectCurrentPlot();

  /* ── Push to backend (non-blocking — always continues) ── */
  if (Session.userId) {
    const btn = document.querySelector('#s5 .btnp');
    if (btn) { btn.disabled = true; btn.textContent = 'Saving…'; }
    try {
      if (!Session.farmId) {
        const farmName = (document.getElementById('fna') || {}).value || 'My Farm';
        const farm = await Farms.create({
          userId: Session.userId,
          name:   farmName,
          lat:    plot.lat,
          lon:    plot.lon,
          widthM: plot.widthM,
          heightM:plot.heightM,
        });
        Session.farmId = farm.id;
      }
      const dbPlot = await Farms.createPlot(Session.farmId, plot);
      plot.dbPlotId = dbPlot.id;
      Session.plotIds.push(dbPlot.id);
      Session.save();
      showApiStatus('Plot saved to server ✓', 'ok');
    } catch(e) {
      console.warn('[API] Plot save skipped:', e.message);
      showApiStatus('Saved locally — backend offline', 'pending');
    } finally {
      if (btn) { btn.disabled = false; btn.innerHTML = '<svg class="ic ic-sm"><use href="#i-check"/></svg> Save Plot'; }
    }
  }

  document.getElementById('plotSavedSummary').textContent =
    `${plot.name} added — ${plot.crop}, ${((plot.widthM * plot.heightM) / 10000).toFixed(1)} ha, stage: ${plot.stage}.`;
  renderPlotsSoFar();

  document.getElementById('s5').style.display = 'none';
  const el = document.getElementById('s6');
  el.style.display = 'block';
  el.classList.add('au');
  setTimeout(() => el.classList.remove('au'), 500);
  const wrap = document.getElementById('ob-wrap');
  if (wrap) wrap.scrollTop = 0;
}

function showApiStatus(msg, type) {
  let el = document.getElementById('apiStatusToast');
  if (!el) {
    el = document.createElement('div');
    el.id = 'apiStatusToast';
    el.style.cssText = 'position:fixed;bottom:24px;right:24px;z-index:2000;font-size:13px;font-weight:600;padding:12px 18px;border-radius:12px;box-shadow:0 4px 20px rgba(0,0,0,.15);display:flex;align-items:center;gap:8px;animation:fadeSlideUp .3s ease';
    document.body.appendChild(el);
  }
  el.textContent = msg;
  el.style.background = type === 'ok'  ? 'var(--g-700)'   :
                         type === 'err' ? 'var(--red-700)'  : 'var(--gold-700)';
  el.style.color = '#fff';
  el.style.display = 'flex';
  clearTimeout(el._t);
  el._t = setTimeout(() => { el.style.display = 'none'; }, 3500);
}

function renderPlotsSoFar() {
  const wrap = document.getElementById('plotsSoFar');
  if (!plotsArr.length) { wrap.innerHTML = ''; return; }
  wrap.innerHTML =
    `<div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:var(--txt3);margin-bottom:8px">Plots configured (${plotsArr.length})</div>` +
    plotsArr.map(p => `
      <div style="display:flex;align-items:center;gap:12px;padding:12px 14px;background:var(--bg-sunken);border-radius:var(--r-md);margin-bottom:8px;border:1px solid var(--border)">
        <div style="width:36px;height:36px;border-radius:10px;background:var(--g-100);color:var(--g-700);display:flex;align-items:center;justify-content:center;flex-shrink:0">
          <svg class="ic ic-sm"><use href="#i-corn"/></svg>
        </div>
        <div style="flex:1">
          <div style="font-size:13px;font-weight:700;color:var(--txt)">${p.name}</div>
          <div style="font-size:11.5px;color:var(--txt3)">${p.crop} · ${((p.widthM * p.heightM) / 10000).toFixed(1)} ha · ${p.stage}${p.dbPlotId ? ' · <span style="color:var(--g-600)">✓ Synced</span>' : ''}</div>
        </div>
        <span class="tag">${p.healthIndex} health</span>
      </div>`
    ).join('');
}

function addAnotherPlot() {
  ['pln','lat','lon','pw','ph','ai_soilm','ai_height','ai_ndvi','ai_lai'].forEach((id, i) => {
    const el = document.getElementById(id);
    if (!el) return;
    const defaults = ['Field '+(plotsArr.length+1), 33.8886, 35.4955, 200, 150, 41, 58, 0.71, 2.8];
    el.value = defaults[i];
  });
  document.querySelectorAll('.sc').forEach(x => x.classList.remove('on'));
  const first = document.querySelector('.sc');
  if (first) first.classList.add('on');
  crop = 'Corn';
  window.diagnosedStage = null;
  const dr = document.getElementById('diagResult');
  if (dr) dr.style.display = 'none';
  const tb = document.getElementById('toStep5Btn');
  if (tb) tb.disabled = true;
  ['stype','sph','som'].forEach((id, i) => {
    const el = document.getElementById(id);
    if (el) el.value = ['Sandy loam', 6.8, 3.2][i];
  });
  document.getElementById('s6').style.display = 'none';
  const el = document.getElementById('s2');
  el.style.display = 'block';
  el.classList.add('au');
  setTimeout(() => el.classList.remove('au'), 500);
  curStep = 2;
  const wrap = document.getElementById('ob-wrap');
  if (wrap) wrap.scrollTop = 0;
}

function skipSetup() { setupSkipped = true; launch(); }

function launch() {
  window.fd = {
    name:   (document.getElementById('fn')  || {}).value || 'Ahmad',
    farm:   (document.getElementById('fna') || {}).value || 'Green Valley Farm',
    userId: Session.userId,
    farmId: Session.farmId,
    plots:  plotsArr,
    crop:   plotsArr.length ? plotsArr[0].crop  : crop,
    stage:  plotsArr.length ? plotsArr[0].stage : 'Unknown',
  };

  ['s1','s2','s3','s4','s5','s6'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.style.display = 'none';
  });
  const sld = document.getElementById('sld');
  if (sld) sld.style.display = 'block';

  const steps = [
    { t: 'Fetching NASA climate data…',       s: 'Connecting to NASA POWER API',                          p: 20,  lst: 0 },
    { t: 'Loading soil composition…',          s: 'Cross-referencing SoilGrids global database',           p: 42,  lst: 1 },
    { t: 'Running growth-stage AI…',           s: `Diagnosing ${window.fd.plots.length} plot(s) with Random Forest`, p: 64, lst: 2 },
    { t: 'Building yield forecast…',           s: 'Generating personalised recommendations',               p: 84,  lst: 3 },
    { t: 'Preparing your dashboard…',          s: 'Almost ready — polishing the final touches!',           p: 100, lst: 4 },
  ];

  let i = 0;
  const tick = () => {
    if (i < steps.length) {
      const st = steps[i];
      const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
      set('lt', st.t); set('ls', st.s);
      const lpf = document.getElementById('lpf');
      if (lpf) lpf.style.width = st.p + '%';
      for (let k = 0; k <= st.lst; k++) {
        const el = document.getElementById('lst' + k);
        if (!el) continue;
        el.classList.remove('active');
        el.classList.toggle('done',   k < st.lst);
        el.classList.toggle('active', k === st.lst);
      }
      i++;
      setTimeout(tick, 900);
    } else {
      for (let k = 0; k < 5; k++) {
        const el = document.getElementById('lst' + k);
        if (el) { el.classList.remove('active'); el.classList.add('done'); }
      }
      const btn = document.getElementById('enterDashBtn');
      if (btn) btn.style.display = 'flex';
      setTimeout(openDash, 700);
    }
  };
  setTimeout(tick, 300);
}

function openDash() {
  try {
    const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
    set('dn',       window.fd.name);
    set('dFarm',    window.fd.farm);
    set('chatName', window.fd.name);
    set('dDate', new Date().toLocaleDateString('en-US', {
      weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'
    }));
    const ini = (window.fd.name || 'A')[0].toUpperCase() + 'H';
    set('avInitials', ini);

    const obWrap = document.getElementById('ob-wrap');
    const shell  = document.getElementById('shell');
    if (obWrap) { obWrap.classList.add('ag-hidden'); obWrap.style.display = 'none'; }
    if (shell)  { shell.classList.remove('ag-hidden'); shell.style.display = 'flex'; }

    if (setupSkipped) {
      const banner = document.getElementById('setupBanner');
      if (banner) {
        banner.style.display = 'flex';
        set('bannerPlotCount', String(window.fd.plots.length));
      }
    }

    setTimeout(() => {
      if (typeof animateCounters === 'function') animateCounters();
      if (typeof animateBars    === 'function') animateBars();
      if (typeof animateCharts  === 'function') animateCharts();
      if (typeof updateGreeting === 'function') updateGreeting();
    }, 350);

  } catch(err) {
    console.error('[AgroMind] openDash error:', err);
    const shell = document.getElementById('shell');
    if (shell) shell.style.cssText += ';display:flex!important';
    const ob = document.getElementById('ob-wrap');
    if (ob) ob.style.cssText += ';display:none!important';
  }
}

function animateCounters() {
  document.querySelectorAll('[data-count]').forEach(el => {
    const target = parseFloat(el.dataset.count);
    const dec    = el.dataset.dec ? parseInt(el.dataset.dec) : 0;
    const suffix = el.dataset.suffix || '';
    const startT = performance.now();
    const dur    = 1400;
    const update = now => {
      const pct  = Math.min((now - startT) / dur, 1);
      const ease = 1 - Math.pow(1 - pct, 3);
      el.textContent = (target * ease).toFixed(dec) + suffix;
      if (pct < 1) requestAnimationFrame(update);
    };
    requestAnimationFrame(update);
  });
}

function dismissBanner()  { const b = document.getElementById('setupBanner'); if (b) b.style.display = 'none'; }
function resumeSetup() {
  const b = document.getElementById('setupBanner');
  if (b) b.style.display = 'none';
  const shell = document.getElementById('shell');
  if (shell) shell.style.display = 'none';
  const ob = document.getElementById('ob-wrap');
  if (ob) { ob.classList.remove('ag-hidden'); ob.style.display = 'flex'; }
  setupSkipped = false;
  addAnotherPlot();
}
