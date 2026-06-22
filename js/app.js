/* ═══════════════════════════════════════════════
   AGROMIND — Core App: Nav, Modals, Utilities
   ═══════════════════════════════════════════════ */

/* ── Navigation ── */
function nav(id) {
  document.querySelectorAll('.scr').forEach(s => s.classList.remove('on'));
  document.querySelectorAll('.nb').forEach(b => b.classList.remove('on'));
  const s = document.getElementById('scr-' + id);
  if (s) s.classList.add('on');
  const b = document.getElementById('nb-' + id);
  if (b) b.classList.add('on');
  const main = document.getElementById('main');
  if (main) main.scrollTop = 0;
}

/* ── Notifications ── */
function toggleN() { document.getElementById('np').classList.toggle('on'); }

/* Close notif panel on outside click */
document.addEventListener('click', e => {
  const np = document.getElementById('np');
  if (np && np.classList.contains('on')) {
    if (!np.contains(e.target) && !e.target.closest('[onclick="toggleN()"]')) {
      np.classList.remove('on');
    }
  }
});

/* ── Modals ── */
function omod(id) { document.getElementById(id).classList.add('on'); }
function cmod(id) { document.getElementById(id).classList.remove('on'); }

document.addEventListener('DOMContentLoaded', () => {
  const apm = document.getElementById('apm');
  if (apm) apm.addEventListener('click', e => { if (e.target === apm) cmod('apm'); });
});

/* ── Map cell selection ── */
function selP(el) {
  document.querySelectorAll('.pcell').forEach(c => c.classList.remove('on'));
  el.classList.add('on');
}

/* ── Button ripple effect ── */
document.addEventListener('click', e => {
  const btn = e.target.closest('.btnp');
  if (!btn) return;
  const rect = btn.getBoundingClientRect();
  const x = e.clientX - rect.left;
  const y = e.clientY - rect.top;
  const ripple = document.createElement('span');
  ripple.className = 'ripple';
  ripple.style.left = x + 'px';
  ripple.style.top  = y + 'px';
  btn.appendChild(ripple);
  setTimeout(() => ripple.remove(), 700);
});

/* ── Export for Unity (Farah) via Jad's /unity/farms/{id}/full ── */
async function exportPlotsJSON() {
  const btn = event?.currentTarget;
  if (btn) { btn.disabled = true; btn.textContent = 'Fetching from server…'; }

  try {
    let payload;

    if (Session.farmId && Session.userId) {
      /* Fetch the full Unity payload from Jad's backend */
      payload = await Unity.getFull(Session.farmId, Session.userId);
      console.log('[Unity Export] Got payload from /unity/farms/' + Session.farmId + '/full');
    } else {
      /* Fallback: build from local data */
      payload = {
        farm:       window.fd?.farm || 'AgroMind Farm',
        farmer:     window.fd?.name || 'Farmer',
        exportedAt: new Date().toISOString(),
        plots:      (window.plotsArr || []).map(p => ({
          id:         p.dbPlotId || p.id,
          name:       p.name,
          crop:       p.crop,
          stage:      p.stage,
          position:   { x: 0, y: 0, z: 0 },
          dimensions: { width: p.widthM, length: p.heightM, unit: 'm' },
          sensors:    p.sensors,
          healthIndex:p.healthIndex,
        })),
      };
    }

    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url  = URL.createObjectURL(blob);
    const a    = document.createElement('a');
    a.href = url; a.download = 'agromind_unity_export.json';
    document.body.appendChild(a); a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);

    if (typeof showApiStatus === 'function')
      showApiStatus('Unity JSON exported — send to Farah ✓', 'ok');

  } catch(e) {
    console.error('[Unity Export]', e);
    if (typeof showApiStatus === 'function')
      showApiStatus('Export failed: ' + e.message, 'err');
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = '<svg class="ic ic-sm"><use href="#i-export"/></svg> Export Plots JSON';
    }
  }
}

/* ── Backend health check (runs on page load) ── */
async function checkServerHealth() {
  const dot = document.getElementById('serverDot');
  const msg = document.getElementById('serverMsg');
  try {
    const r = await fetch('http://localhost:8000/health', {
      signal: AbortSignal.timeout(3000)
    });
    if (r.ok) {
      if (dot) dot.style.background = 'var(--g-500)';
      if (msg) msg.textContent = 'Backend online — localhost:8000 ✓';
    } else {
      throw new Error('not ok');
    }
  } catch(_) {
    if (dot) { dot.style.background = 'var(--red-500)'; dot.style.animation = 'none'; }
    if (msg) msg.innerHTML = 'Backend offline &mdash; use Demo Mode or ask Jad to start the server';
  }
}
checkServerHealth();

/* ── Date display ── */
function updateDate() {
  const el = document.getElementById('dDate');
  if (el) el.textContent = new Date().toLocaleDateString('en-US', {
    weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'
  });
}
updateDate();

/* ── Greeting based on time ── */
function updateGreeting() {
  const h  = new Date().getHours();
  const el = document.querySelector('.dg');
  if (!el) return;
  const name = document.getElementById('dn')?.textContent || '';
  if (h < 12)      el.textContent = `Good morning, ${name}`;
  else if (h < 17) el.textContent = `Good afternoon, ${name}`;
  else             el.textContent = `Good evening, ${name}`;
}
setTimeout(updateGreeting, 500);

/* ── Animate health bars when dashboard opens ── */
function animateBars() {
  document.querySelectorAll('.mbarf').forEach(bar => {
    const w = bar.style.getPropertyValue('--w') || bar.style.width;
    bar.style.setProperty('--w', w);
    bar.style.width = '0';
    requestAnimationFrame(() => {
      bar.style.transition = 'width 1.2s cubic-bezier(.16,1,.3,1)';
      bar.style.width = w;
    });
  });
}

/* ── Chart line draw-on animation (SVG stroke-dasharray trick) ── */
function animateCharts() {
  document.querySelectorAll('.chart-line-animated').forEach(path => {
    try {
      const len = path.getTotalLength();
      path.style.strokeDasharray  = len;
      path.style.strokeDashoffset = len;
      requestAnimationFrame(() => {
        path.style.transition = 'stroke-dashoffset 2s cubic-bezier(.22,1,.36,1) .3s';
        path.style.strokeDashoffset = '0';
      });
    } catch(_) {}
  });
}

/* ── Keyboard shortcuts ── */
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    document.querySelectorAll('.mover.on').forEach(m => m.classList.remove('on'));
    document.getElementById('np')?.classList.remove('on');
  }
});
