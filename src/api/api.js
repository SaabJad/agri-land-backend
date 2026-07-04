/* ═══════════════════════════════════════════════
   AGRILAND — API Service (Jad's Backend)
   Base: https://agri-land-backend-production.up.railway.app/api/v1
   Ported near-verbatim from js/api.js — framework-agnostic, no DOM coupling.
   ═══════════════════════════════════════════════ */

export const API_BASE = 'https://agri-land-backend-production.up.railway.app/api/v1';
export const HEALTH_BASE = API_BASE.replace('/api/v1', '');

/* FastAPI validation errors (422) return `detail` as an ARRAY of {loc, msg, type} objects, not a
   string — `err.detail || fallback` previously stringified that array as the useless literal
   "[object Object]" instead of the real reason (e.g. "email: value is not a valid email
   address"), hiding genuine validation failures behind a meaningless error message. */
function describeErrorDetail(detail, fallback) {
  if (!detail) return fallback;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail
      .map(d => {
        const field = Array.isArray(d.loc) ? d.loc.filter(p => p !== 'body').join('.') : '';
        return field ? `${field}: ${d.msg}` : d.msg;
      })
      .join('; ') || fallback;
  }
  return fallback;
}

/* ── Shared fetch wrapper ── */
async function apiFetch(path, options = {}) {
  const url = API_BASE + path;
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(describeErrorDetail(err.detail, `API error ${res.status}`));
  }
  return res;
}

async function apiJSON(path, options = {}) {
  const res = await apiFetch(path, options);
  return res.json();
}

/* Multipart (FormData) calls can't go through apiFetch (it always sets a JSON Content-Type),
   so they read+throw manually — this pulls the backend's real `detail` message out of the error
   body instead of just the HTTP status code, e.g. "Audio transcription returned empty text..."
   instead of a bare "422" that explains nothing. */
async function multipartErrorMessage(res, fallbackPrefix) {
  const body = await res.json().catch(() => null);
  return describeErrorDetail(body?.detail, `${fallbackPrefix} ${res.status}`);
}

/* ══════════════════════════════
   USERS
══════════════════════════════ */
export const Users = {
  /** POST /users/ — register a new user */
  async create({ email, password, full_name, phone_number = '' }) {
    return apiJSON('/users/', {
      method: 'POST',
      body: JSON.stringify({ email, password, full_name, phone_number, accessibility_settings: {} }),
    });
  },

  /** POST /users/login — login, returns UserResponse */
  async login(email, password) {
    return apiJSON('/users/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },

  /** POST /users/auth/google/check — verify token, returns { is_new, email, full_name }. No DB write. */
  async googleCheck(token) {
    return apiJSON('/users/auth/google/check', {
      method: 'POST',
      body: JSON.stringify({ token }),
    });
  },

  /** POST /users/auth/google/complete — create account (new) or sign in (returning). */
  async googleComplete(token, password = null) {
    return apiJSON('/users/auth/google/complete', {
      method: 'POST',
      body: JSON.stringify({ token, password }),
    });
  },

  /** POST /users/auth/verify-email — submit the 6-digit OTP */
  async verifyEmail(email, code) {
    return apiJSON('/users/auth/verify-email', {
      method: 'POST',
      body: JSON.stringify({ email, code }),
    });
  },

  /** POST /users/auth/resend-verification — resend the OTP */
  async resendVerification(email) {
    return apiJSON('/users/auth/resend-verification', {
      method: 'POST',
      body: JSON.stringify({ email }),
    });
  },

  /** GET /users/{id} */
  async get(userId) {
    return apiJSON(`/users/${userId}`);
  },

  /** PUT /users/{id} */
  async update(userId, data) {
    return apiJSON(`/users/${userId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },
};

/* ══════════════════════════════
   FARMS & PLOTS
   LEGACY — DO NOT USE. This API never triggers the AI computation pipeline and never returns
   growth/weather/agronomy data. Farm/plot creation now goes through Unity.uploadScene() below,
   which is the same API Unity itself uses. Kept only for reference.
══════════════════════════════ */
export const Farms = {
  /** POST /farms/ — create a farm */
  async create({ userId, name, lat, lon, widthM, heightM }) {
    return apiJSON('/farms/', {
      method: 'POST',
      body: JSON.stringify({
        user_id: userId,
        farmId: `F-${Date.now()}`,
        name,
        location: {
          country: 'Lebanon',
          region: 'Bekaa',
          district: 'Zahle',
          latitude: lat,
          longitude: lon,
        },
        dimensions: { width: widthM, length: heightM, unit: 'meters' },
        defaultSoil: { type: 'LOAMY', state: 'MOIST' },
      }),
    });
  },

  /** GET /farms/{id} — full farm with plots */
  async get(farmId) {
    return apiJSON(`/farms/${farmId}`);
  },

  /** PUT /farms/{farmId} — update name/location/dimensions/default soil. */
  async update(farmId, updates) {
    return apiJSON(`/farms/${farmId}`, {
      method: 'PUT',
      body: JSON.stringify(updates),
    });
  },

  /** GET /farms/ */
  async list() {
    return apiJSON('/farms/');
  },

  /** POST /farms/{farmId}/plots — create a plot */
  async createPlot(farmId, plot) {
    return apiJSON(`/farms/${farmId}/plots`, {
      method: 'POST',
      body: JSON.stringify({
        user_id: plot.userId,
        plotId: plot.id || `P-${Date.now()}`,
        dimensions: { width: plot.widthM, length: plot.heightM, unit: 'm' },
        position: { x: 0, y: 0, z: 0 },
        soil: {
          useDefault: false,
          type: (plot.soilType || 'LOAMY').toUpperCase().replace(/\s+/g, '_'),
          state: 'MOIST',
        },
        crop: {
          type: plot.crop,
          variety: 'Standard',
          plantingDate: plot.plantingDate || new Date().toISOString().split('T')[0],
        },
        status: 'active',
      }),
    });
  },

  /** GET /farms/{farmId}/plots */
  async listPlots(farmId) {
    return apiJSON(`/farms/${farmId}/plots`);
  },

  /** GET /farms/{farmId}/plots/{plotId} */
  async getPlot(farmId, plotId) {
    return apiJSON(`/farms/${farmId}/plots/${plotId}`);
  },
};

/* ══════════════════════════════
   UNITY INTEGRATION
══════════════════════════════ */
export const Unity = {
  /** GET /unity/farms/{farmId}/full — layout + AI advice combined */
  async getFull(farmId, userId) {
    return apiJSON(`/unity/farms/${farmId}/full?user_id=${userId}`);
  },

  /** GET /unity/farms/{farmId}/computed — AI agronomy data only */
  async getComputed(farmId, userId) {
    return apiJSON(`/unity/farms/${farmId}/computed?user_id=${userId}`);
  },

  /** GET /unity/farms/ — list all farms for user */
  async list(userId) {
    return apiJSON(`/unity/farms/?user_id=${userId}`);
  },

  /** POST /unity/farms/ — upload full Unity scene from Farah */
  async uploadScene(userId, farmObj, plotsArr) {
    return apiJSON(`/unity/farms/?user_id=${userId}`, {
      method: 'POST',
      body: JSON.stringify({ farm: farmObj, plots: plotsArr }),
    });
  },

  /** POST /unity/farms/{farmId}/plots — add a single plot to an existing farm */
  async addPlot(farmId, plot) {
    return apiJSON(`/unity/farms/${farmId}/plots`, {
      method: 'POST',
      body: JSON.stringify(plot),
    });
  },
};

/* ══════════════════════════════
   IRRIGATION
══════════════════════════════ */
export const Irrigation = {
  /** POST /plots/{plotId}/irrigation-log — log a real irrigation event */
  async log(plotId, amountMm) {
    return apiJSON(`/plots/${plotId}/irrigation-log`, {
      method: 'POST',
      body: JSON.stringify({ amountMm }),
    });
  },

  /** GET /plots/{plotId}/irrigation-log — history + the current rule-based schedule */
  async getLog(plotId) {
    return apiJSON(`/plots/${plotId}/irrigation-log`);
  },
};

/* ══════════════════════════════
   NOTIFICATIONS
══════════════════════════════ */
export const Notifications = {
  /** GET /farms/{farmId}/notifications — real notifications derived from plot conditions */
  async list(farmId) {
    return apiJSON(`/farms/${farmId}/notifications`);
  },
};

/* ══════════════════════════════
   AI CHAT ADVISOR
══════════════════════════════ */
export const AI = {
  _sessionId: null,

  /** POST /ai/chat — text message */
  async chat({ userId, message, farmId = null, plotId = null, language = 'en' }) {
    const body = {
      user_id: userId,
      message,
      language,
      session_id: AI._sessionId,
      farm_id: farmId,
      plot_id: plotId,
    };
    const data = await apiJSON('/ai/chat', { method: 'POST', body: JSON.stringify(body) });
    AI._sessionId = data.session_id;
    return data;
  },

  /** POST /ai/chat/image — text + plant photo */
  async chatImage({ userId, message, imageFile, farmId = null, plotId = null, diagnosisType = 'symptom', language = 'en' }) {
    const form = new FormData();
    form.append('user_id', String(userId));
    form.append('message', message || 'Analyze this plant');
    form.append('image', imageFile);
    form.append('diagnosis_type', diagnosisType);
    form.append('language', language);
    if (AI._sessionId) form.append('session_id', String(AI._sessionId));
    if (farmId) form.append('farm_id', String(farmId));
    if (plotId) form.append('plot_id', String(plotId));

    const res = await fetch(API_BASE + '/ai/chat/image', { method: 'POST', body: form });
    if (!res.ok) throw new Error(await multipartErrorMessage(res, 'AI image error'));
    const data = await res.json();
    AI._sessionId = data.session_id;
    return data;
  },

  /** POST /ai/chat/voice/audio — voice blob upload, get text reply */
  async chatVoice({ userId, audioBlob, language = 'en' }) {
    const form = new FormData();
    form.append('user_id', String(userId));
    form.append('audio', audioBlob, 'voice.webm');
    form.append('voice_language', language);
    if (AI._sessionId) form.append('session_id', String(AI._sessionId));

    const res = await fetch(API_BASE + '/ai/chat/voice/audio', { method: 'POST', body: form });
    if (!res.ok) throw new Error(await multipartErrorMessage(res, 'Voice error'));
    const data = await res.json();
    AI._sessionId = data.session_id;
    return data; // { transcript, answer, session_id, ... }
  },

  /** POST /ai/chat/voice/audio/speak — voice in, audio stream out */
  async chatVoiceSpeak({ userId, audioBlob, language = 'en' }) {
    const form = new FormData();
    form.append('user_id', String(userId));
    form.append('audio', audioBlob, 'voice.webm');
    form.append('voice_language', language);
    if (AI._sessionId) form.append('session_id', String(AI._sessionId));

    const res = await fetch(API_BASE + '/ai/chat/voice/audio/speak', { method: 'POST', body: form });
    if (!res.ok) throw new Error(await multipartErrorMessage(res, 'Voice speak error'));

    /* Read exposed headers */
    const transcript = decodeURIComponent(res.headers.get('X-Transcript') || '');
    const sid = res.headers.get('X-Session-Id');
    if (sid) AI._sessionId = parseInt(sid);

    const audioBuffer = await res.arrayBuffer();
    const audioBlob2 = new Blob([audioBuffer], { type: 'audio/mpeg' });
    const audioUrl = URL.createObjectURL(audioBlob2);
    return { audioUrl, transcript };
  },

  /** POST /ai/text-to-speech — synthesize plain text directly (no audio input needed).
      Used when the farmer prefers spoken replies even for typed-text questions. */
  async textToSpeech({ text, language = 'en' }) {
    const form = new FormData();
    form.append('text', text);
    form.append('language', language);

    const res = await fetch(API_BASE + '/ai/text-to-speech', { method: 'POST', body: form });
    if (!res.ok) throw new Error(await multipartErrorMessage(res, 'Text-to-speech error'));
    const audioBuffer = await res.arrayBuffer();
    const audioBlob = new Blob([audioBuffer], { type: 'audio/mpeg' });
    return URL.createObjectURL(audioBlob);
  },

  resetSession() { AI._sessionId = null; },
};

/* ══════════════════════════════
   PLANT DISEASE DIAGNOSIS
══════════════════════════════ */
export const Diagnosis = {
  _activeSessions: {}, // plotId → sessionId

  /** POST /plots/{plotId}/diagnosis — start with leaf image */
  async start({ plotId, imageFile, diagnosisType = 'symptom', language = 'en', includeAudio = false }) {
    const form = new FormData();
    form.append('image', imageFile);
    form.append('diagnosis_type', diagnosisType);
    form.append('language', language);
    form.append('include_ai_audio', String(includeAudio));

    const res = await fetch(API_BASE + `/plots/${plotId}/diagnosis`, { method: 'POST', body: form });
    if (!res.ok) throw new Error(await multipartErrorMessage(res, 'Diagnosis start error'));
    const data = await res.json();
    if (data.ai_audio?.base64_audio) {
      data.ai_audio.audioUrl = `data:${data.ai_audio.mime_type};base64,${data.ai_audio.base64_audio}`;
    }
    Diagnosis._activeSessions[plotId] = data.id;
    return data;
  },

  /** POST /diagnosis-sessions/{sessionId}/messages — send answer */
  async reply({ sessionId, content, language = 'en', includeAudio = false }) {
    const data = await apiJSON(`/diagnosis-sessions/${sessionId}/messages`, {
      method: 'POST',
      body: JSON.stringify({ role: 'user', content, language, include_ai_audio: includeAudio }),
    });
    if (data.ai_audio?.base64_audio) {
      data.ai_audio.audioUrl = `data:${data.ai_audio.mime_type};base64,${data.ai_audio.base64_audio}`;
    }
    return data;
  },

  /** POST /diagnosis-sessions/{sessionId}/voice-message — voice answer */
  async replyVoice({ sessionId, audioBlob, language = 'en', includeAudio = true }) {
    const form = new FormData();
    form.append('audio', audioBlob, 'voice.webm');
    form.append('language', language);
    form.append('include_ai_audio', String(includeAudio));

    const res = await fetch(API_BASE + `/diagnosis-sessions/${sessionId}/voice-message`, {
      method: 'POST', body: form,
    });
    if (!res.ok) throw new Error(await multipartErrorMessage(res, 'Diagnosis voice error'));
    const data = await res.json();
    if (data.ai_audio?.base64_audio) {
      data.ai_audio.audioUrl = `data:${data.ai_audio.mime_type};base64,${data.ai_audio.base64_audio}`;
    }
    return data;
  },

  /** GET /diagnosis-sessions/{sessionId} — full session history */
  async getSession(sessionId) {
    return apiJSON(`/diagnosis-sessions/${sessionId}`);
  },
};

/* ══════════════════════════════
   COMPUTER VISION DETECTION
══════════════════════════════ */
export const Detection = {
  /** POST /detection/analyze — single image */
  async analyze(imageFile) {
    const form = new FormData();
    form.append('file', imageFile);
    const res = await fetch(API_BASE + '/detection/analyze', { method: 'POST', body: form });
    if (!res.ok) throw new Error(await multipartErrorMessage(res, 'Detection error'));
    return res.json();
  },

  /** POST /detection/analyze-batch */
  async analyzeBatch(files) {
    const form = new FormData();
    files.forEach(f => form.append('files', f));
    const res = await fetch(API_BASE + '/detection/analyze-batch', { method: 'POST', body: form });
    if (!res.ok) throw new Error(await multipartErrorMessage(res, 'Batch detection error'));
    return res.json();
  },
};

/* ══════════════════════════════
   GROWTH-STAGE PREVIEW
   Real NASA POWER weather + real model prediction, no farm/plot required yet.
══════════════════════════════ */
export const Preview = {
  /** POST /ml/preview/growth-stage */
  async growthStage({ latitude, longitude, plantingDate, plantHeightCategory, cropGreennessLevel, leafCanopyDensity }) {
    return apiJSON('/ml/preview/growth-stage', {
      method: 'POST',
      body: JSON.stringify({ latitude, longitude, plantingDate, plantHeightCategory, cropGreennessLevel, leafCanopyDensity }),
    });
  },
};

/* ══════════════════════════════
   SESSION STORE
   Persists user/farm/plot IDs
   across the session
══════════════════════════════ */
export const Session = {
  userId: null,
  farmId: null,
  plotIds: [],  // array of db plot IDs

  save() {
    try {
      sessionStorage.setItem('agro_session', JSON.stringify({
        userId: Session.userId,
        farmId: Session.farmId,
        plotIds: Session.plotIds,
      }));
    } catch (_) {}
  },

  load() {
    try {
      const raw = sessionStorage.getItem('agro_session');
      if (!raw) return false;
      const s = JSON.parse(raw);
      Session.userId = s.userId;
      Session.farmId = s.farmId;
      Session.plotIds = s.plotIds || [];
      return true;
    } catch (_) { return false; }
  },

  clear() {
    Session.userId = null;
    Session.farmId = null;
    Session.plotIds = [];
    try { sessionStorage.removeItem('agro_session'); } catch (_) {}
  },
};
