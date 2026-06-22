/* ═══════════════════════════════════════════════
   AGROMIND — AI Chatbot (Real API: /ai/chat)
   ═══════════════════════════════════════════════ */

let imgs      = [];      // pending image File objects
let isRec     = false;
let recSec    = 0;
let recInt    = null;
let mediaRec  = null;
let recChunks = [];

/* Active diagnosis session (when photo triggers /plots/{id}/diagnosis) */
let diagSession = null;  // { sessionId, plotId, phase }

/* ── DOM helpers ── */
const msgsList = () => document.getElementById('msgs');

function addMsg(html, isUser, imgHtml = '') {
  const msgs = msgsList();
  const t = new Date().toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
  const d = document.createElement('div');
  d.className = `msg ${isUser ? 'u' : 'b'}`;
  d.innerHTML = `
    <div class="mav ${isUser ? 'ua' : 'ba'}"><svg class="ic ic-sm"><use href="#i-${isUser ? 'leaf' : 'leaf'}"/></svg></div>
    <div>
      ${imgHtml ? `<div style="margin-bottom:7px">${imgHtml}</div>` : ''}
      <div class="mb">${html}</div>
      <div class="mt">${t}</div>
    </div>`;
  msgs.appendChild(d);
  msgs.scrollTop = msgs.scrollHeight;
}

function addTyping() {
  const msgs = msgsList();
  const d = document.createElement('div');
  d.className = 'msg b'; d.id = 'typing';
  d.innerHTML = `
    <div class="mav ba"><svg class="ic ic-sm"><use href="#i-leaf"/></svg></div>
    <div><div class="typi"><div class="td"></div><div class="td"></div><div class="td"></div></div></div>`;
  msgs.appendChild(d);
  msgs.scrollTop = msgs.scrollHeight;
}
function rmTyping() { document.getElementById('typing')?.remove(); }

function addBot(text, quickReplies = []) {
  const msgs = msgsList();
  const t = new Date().toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
  const d = document.createElement('div');
  d.className = 'msg b';
  const fmt = (text || '').replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>').replace(/\n/g, '<br>');
  const qh  = quickReplies.length
    ? `<div class="qr">${quickReplies.map(q => `<button class="qrb" onclick="sq('${q.replace(/'/g, '&apos;')}')">${q}</button>`).join('')}</div>`
    : '';
  d.innerHTML = `
    <div class="mav ba"><svg class="ic ic-sm"><use href="#i-leaf"/></svg></div>
    <div><div class="mb">${fmt}</div>${qh}<div class="mt">${t}</div></div>`;
  msgs.appendChild(d);
  msgs.scrollTop = msgs.scrollHeight;
}

/* ── Send message ── */
async function sendMsg() {
  const ci  = document.getElementById('ci');
  const txt = ci.value.trim();
  const hasImg = imgs.length > 0;
  if (!txt && !hasImg) return;

  /* Show user message + image preview */
  let iHtml = '';
  let imgFile = null;
  if (hasImg) {
    imgFile = imgs[0];
    const previewUrl = URL.createObjectURL(imgFile);
    iHtml = `<img src="${previewUrl}" style="max-width:190px;border-radius:9px;display:block">`;
    imgs = [];
    const pr = document.getElementById('iprev');
    if (pr) { pr.innerHTML = ''; pr.style.display = 'none'; }
  }
  addMsg(txt ? txt.replace(/</g, '&lt;') : 'Analyzing the image…', true, iHtml);
  ci.value = ''; ar(ci);
  addTyping();

  try {
    const userId = Session.userId || 1;
    const farmId = Session.farmId || null;
    const plotId = Session.plotIds[0] || null;

    let answer = '';
    let suggestedActions = [];

    if (hasImg && diagSession?.phase !== 'completed') {
      /* ── Image message: use /ai/chat/image OR start diagnosis ── */
      if (plotId) {
        /* If we have a plot, start a proper diagnosis session */
        try {
          const ds = await Diagnosis.start({ plotId, imageFile: imgFile, language: 'en' });
          diagSession = { sessionId: ds.id, plotId, phase: ds.metadata_json?.chatbot_state?.phase || 'questionnaire' };
          const firstMsg = ds.messages?.[0]?.content || '';
          const pending  = ds.metadata_json?.chatbot_state?.pending_question?.text || '';
          answer = firstMsg || `Leaf analysed — initial prediction: **${ds.initial_prediction}** (${Math.round((ds.initial_confidence || 0) * 100)}% confidence).\n\n${pending}`;
          suggestedActions = ['Yes', 'No', 'Not sure'];
        } catch (_) {
          /* Fallback to image chat */
          const r = await AI.chatImage({ userId, message: txt || 'Analyze this plant', imageFile: imgFile, farmId, plotId });
          answer = r.answer || r.message || '';
          if (r.requires_image) answer += '\n\nPlease upload a clearer photo for better analysis.';
        }
      } else {
        const r = await AI.chatImage({ userId, message: txt || 'Analyze this plant', imageFile: imgFile, farmId, plotId });
        answer = r.answer || r.message || '';
      }

    } else if (diagSession && diagSession.phase !== 'completed') {
      /* ── Continuing an active diagnosis session ── */
      const r = await Diagnosis.reply({ sessionId: diagSession.sessionId, content: txt, language: 'en' });
      diagSession.phase = r.phase;
      if (r.phase === 'advisory' || r.status === 'completed') {
        diagSession.phase = 'completed';
        answer = r.ai_message?.content || r.diagnosis_summary || 'Diagnosis complete.';
        suggestedActions = ['Ask another question', 'Check weather', 'Show irrigation plan'];
      } else {
        answer = r.ai_message?.content || '';
        if (r.pending_question?.text) suggestedActions = ['Yes', 'No', 'Not sure'];
      }

    } else {
      /* ── Standard AI chat ── */
      const r = await AI.chat({ userId, message: txt, farmId, plotId });
      answer = r.answer || '';
      if (r.requires_image) {
        suggestedActions = ['Upload photo'];
        answer += '\n\n📸 For a more accurate diagnosis, please upload a photo of the affected leaves.';
      } else if (r.suggested_actions?.length) {
        suggestedActions = r.suggested_actions.map(a =>
          a === 'take_picture' ? 'Upload photo' : a.replace(/_/g, ' ')
        );
      }
    }

    rmTyping();
    addBot(answer, suggestedActions);

  } catch(e) {
    rmTyping();
    console.error('[Chat API]', e);
    addBot(`Sorry, I couldn't reach the server right now. (${e.message})\n\nPlease check that the backend is running at \`localhost:8000\`.`, ['Try again', 'Check weather', 'Irrigation advice']);
  }
}

function sq(t) {
  const ci = document.getElementById('ci');
  if (ci) ci.value = t;
  sendMsg();
}
function chatKey(e) { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMsg(); } }
function ar(ta) { ta.style.height = 'auto'; ta.style.height = Math.min(ta.scrollHeight, 120) + 'px'; }

/* ── Clear chat ── */
function clearChat() {
  AI.resetSession();
  diagSession = null;
  const m = msgsList();
  m.innerHTML = '';
  addBot('Chat cleared. Ready to help with your farm.', ['Irrigation advice', 'Pest alerts', 'Upload leaf photo']);
}

/* ── Photo upload ── */
function handlePhoto(inp) {
  Array.from(inp.files).forEach(f => {
    imgs.push(f);
    const pr = document.getElementById('iprev');
    if (!pr) return;
    pr.style.display = 'flex';
    const item = document.createElement('div');
    item.className = 'ipi';
    const url = URL.createObjectURL(f);
    item.innerHTML = `<img src="${url}">
      <button class="ipr" onclick="rmImg(this)" aria-label="Remove image">
        <svg class="ic ic-sm"><use href="#i-x"/></svg></button>`;
    item._file = f;
    pr.appendChild(item);
  });
  inp.value = '';
  nav('chat');
}

function rmImg(btn) {
  const item = btn.parentElement;
  const idx  = Array.from(item.parentElement.children).indexOf(item);
  imgs.splice(idx, 1);
  item.remove();
  const pr = document.getElementById('iprev');
  if (pr && !imgs.length) pr.style.display = 'none';
}

/* ── Voice recording ── */
function togRec() { isRec ? stopRec() : startRec(); }

async function startRec() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    recChunks = [];
    mediaRec  = new MediaRecorder(stream);
    mediaRec.ondataavailable = e => { if (e.data.size > 0) recChunks.push(e.data); };
    mediaRec.start();
    isRec  = true;
    recSec = 0;
    document.getElementById('vbtn')?.classList.add('on');
    document.getElementById('recind').style.display = 'flex';
    recInt = setInterval(() => {
      recSec++;
      const m = Math.floor(recSec / 60), s = recSec % 60;
      const rt = document.getElementById('rtime');
      if (rt) rt.textContent = `${m}:${s.toString().padStart(2,'0')}`;
    }, 1000);
    nav('chat');
  } catch(_) {
    addBot('Microphone access denied. Please allow microphone permission in your browser settings.');
  }
}

async function stopRec() {
  if (!mediaRec) return;
  isRec = false;
  clearInterval(recInt);
  document.getElementById('vbtn')?.classList.remove('on');
  document.getElementById('recind').style.display = 'none';

  mediaRec.stop();
  mediaRec.stream.getTracks().forEach(t => t.stop());

  /* Wait for data */
  await new Promise(r => { mediaRec.onstop = r; });
  const blob = new Blob(recChunks, { type: 'audio/webm' });

  addMsg(`🎤 Voice message (${recSec}s)`, true);
  addTyping();

  try {
    const r = await AI.chatVoice({ userId: Session.userId || 1, audioBlob: blob, language: 'en' });
    rmTyping();
    /* Show transcript in smaller text, then answer */
    const transcriptNote = r.transcript ? `<em style="font-size:11.5px;color:var(--txt3)">"${r.transcript}"</em><br><br>` : '';
    addBot(transcriptNote + (r.answer || ''));
  } catch(e) {
    rmTyping();
    addBot(`Voice processing failed: ${e.message}`);
  }
}
