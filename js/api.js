/* ═══════════════════════════════════════════════
   AGROMIND — API Service (Jad's Backend)
   Base: https://agri-land-backend-production.up.railway.app/api/v1
   ═══════════════════════════════════════════════ */

const API_BASE = 'https://agri-land-backend-production.up.railway.app/api/v1';
const HEALTH_BASE = API_BASE.replace('/api/v1', '');

/* ── Shared fetch wrapper ── */
async function apiFetch(path, options = {}) {
  const url = API_BASE + path;
  const res  = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `API error ${res.status}`);
  }
  return res;
}

async function apiJSON(path, options = {}) {
  const res = await apiFetch(path, options);
  return res.json();
}

/* ══════════════════════════════
   USERS
══════════════════════════════ */
const Users = {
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
const Farms = {
  /** POST /farms/ — create a farm */
  async create({ userId, name, lat, lon, widthM, heightM }) {
    return apiJSON('/farms/', {
      method: 'POST',
      body: JSON.stringify({
        user_id: userId,
        farmId:  `F-${Date.now()}`,
        name,
        location: {
          country:   'Lebanon',
          region:    'Bekaa',
          district:  'Zahle',
          latitude:  lat,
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

  /** GET /farms/ */
  async list() {
    return apiJSON('/farms/');
  },

  /** POST /farms/{farmId}/plots — create a plot */
  async createPlot(farmId, plot) {
    return apiJSON(`/farms/${farmId}/plots`, {
      method: 'POST',
      body: JSON.stringify({
        user_id:  plot.userId,
        plotId:   plot.id || `P-${Date.now()}`,
        dimensions: { width: plot.widthM, length: plot.heightM, unit: 'm' },
        position:   { x: 0, y: 0, z: 0 },
        soil: {
          useDefault: false,
          type:  (plot.soilType || 'LOAMY').toUpperCase().replace(/\s+/g, '_'),
          state: 'MOIST',
        },
        crop: {
          type:         plot.crop,
          variety:      'Standard',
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
const Unity = {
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
};

/* ══════════════════════════════
   AI CHAT ADVISOR
══════════════════════════════ */
const AI = {
  _sessionId: null,

  /** POST /ai/chat — text message */
  async chat({ userId, message, farmId = null, plotId = null }) {
    const body = {
      user_id:    userId,
      message,
      language:   'en',
      session_id: AI._sessionId,
      farm_id:    farmId,
      plot_id:    plotId,
    };
    const data = await apiJSON('/ai/chat', { method: 'POST', body: JSON.stringify(body) });
    AI._sessionId = data.session_id;
    return data;
  },

  /** POST /ai/chat/image — text + plant photo */
  async chatImage({ userId, message, imageFile, farmId = null, plotId = null }) {
    const form = new FormData();
    form.append('user_id',        String(userId));
    form.append('message',        message || 'Analyze this plant');
    form.append('image',          imageFile);
    form.append('diagnosis_type', 'symptom');
    if (AI._sessionId) form.append('session_id', String(AI._sessionId));
    if (farmId)        form.append('farm_id',    String(farmId));
    if (plotId)        form.append('plot_id',    String(plotId));

    const res = await fetch(API_BASE + '/ai/chat/image', { method: 'POST', body: form });
    if (!res.ok) throw new Error(`AI image error ${res.status}`);
    const data = await res.json();
    AI._sessionId = data.session_id;
    return data;
  },

  /** POST /ai/chat/voice/audio — voice blob upload, get text reply */
  async chatVoice({ userId, audioBlob, language = 'en' }) {
    const form = new FormData();
    form.append('user_id',        String(userId));
    form.append('audio',          audioBlob, 'voice.webm');
    form.append('voice_language', language);
    if (AI._sessionId) form.append('session_id', String(AI._sessionId));

    const res = await fetch(API_BASE + '/ai/chat/voice/audio', { method: 'POST', body: form });
    if (!res.ok) throw new Error(`Voice error ${res.status}`);
    const data = await res.json();
    AI._sessionId = data.session_id;
    return data; // { transcript, answer, session_id, ... }
  },

  /** POST /ai/chat/voice/audio/speak — voice in, audio stream out */
  async chatVoiceSpeak({ userId, audioBlob, language = 'en' }) {
    const form = new FormData();
    form.append('user_id',        String(userId));
    form.append('audio',          audioBlob, 'voice.webm');
    form.append('voice_language', language);
    if (AI._sessionId) form.append('session_id', String(AI._sessionId));

    const res = await fetch(API_BASE + '/ai/chat/voice/audio/speak', { method: 'POST', body: form });
    if (!res.ok) throw new Error(`Voice speak error ${res.status}`);

    /* Read exposed headers */
    const transcript = decodeURIComponent(res.headers.get('X-Transcript') || '');
    const sid        = res.headers.get('X-Session-Id');
    if (sid) AI._sessionId = parseInt(sid);

    const audioBuffer = await res.arrayBuffer();
    const audioBlob2  = new Blob([audioBuffer], { type: 'audio/mpeg' });
    const audioUrl    = URL.createObjectURL(audioBlob2);
    return { audioUrl, transcript };
  },

  resetSession() { AI._sessionId = null; },
};

/* ══════════════════════════════
   PLANT DISEASE DIAGNOSIS
══════════════════════════════ */
const Diagnosis = {
  _activeSessions: {}, // plotId → sessionId

  /** POST /plots/{plotId}/diagnosis — start with leaf image */
  async start({ plotId, imageFile, diagnosisType = 'symptom', language = 'en' }) {
    const form = new FormData();
    form.append('image',          imageFile);
    form.append('diagnosis_type', diagnosisType);
    form.append('language',       language);

    const res = await fetch(API_BASE + `/plots/${plotId}/diagnosis`, { method: 'POST', body: form });
    if (!res.ok) throw new Error(`Diagnosis start error ${res.status}`);
    const data = await res.json();
    Diagnosis._activeSessions[plotId] = data.id;
    return data;
  },

  /** POST /diagnosis-sessions/{sessionId}/messages — send answer */
  async reply({ sessionId, content, language = 'en' }) {
    return apiJSON(`/diagnosis-sessions/${sessionId}/messages`, {
      method: 'POST',
      body: JSON.stringify({ role: 'user', content, language }),
    });
  },

  /** POST /diagnosis-sessions/{sessionId}/voice-message — voice answer */
  async replyVoice({ sessionId, audioBlob, language = 'en', includeAudio = true }) {
    const form = new FormData();
    form.append('audio',            audioBlob, 'voice.webm');
    form.append('language',         language);
    form.append('include_ai_audio', String(includeAudio));

    const res = await fetch(API_BASE + `/diagnosis-sessions/${sessionId}/voice-message`, {
      method: 'POST', body: form,
    });
    if (!res.ok) throw new Error(`Diagnosis voice error ${res.status}`);
    return res.json();
  },

  /** GET /diagnosis-sessions/{sessionId} — full session history */
  async getSession(sessionId) {
    return apiJSON(`/diagnosis-sessions/${sessionId}`);
  },
};

/* ══════════════════════════════
   COMPUTER VISION DETECTION
══════════════════════════════ */
const Detection = {
  /** POST /detection/analyze — single image */
  async analyze(imageFile) {
    const form = new FormData();
    form.append('file', imageFile);
    const res = await fetch(API_BASE + '/detection/analyze', { method: 'POST', body: form });
    if (!res.ok) throw new Error(`Detection error ${res.status}`);
    return res.json();
  },

  /** POST /detection/analyze-batch */
  async analyzeBatch(files) {
    const form = new FormData();
    files.forEach(f => form.append('files', f));
    const res = await fetch(API_BASE + '/detection/analyze-batch', { method: 'POST', body: form });
    if (!res.ok) throw new Error(`Batch detection error ${res.status}`);
    return res.json();
  },
};

/* ══════════════════════════════
   GROWTH-STAGE PREVIEW
   Real NASA POWER weather + real model prediction, no farm/plot required yet.
══════════════════════════════ */
const Preview = {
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
const Session = {
  userId:  null,
  farmId:  null,
  plotIds: [],  // array of db plot IDs

  save() {
    try {
      sessionStorage.setItem('agro_session', JSON.stringify({
        userId:  Session.userId,
        farmId:  Session.farmId,
        plotIds: Session.plotIds,
      }));
    } catch(_) {}
  },

  load() {
    try {
      const raw = sessionStorage.getItem('agro_session');
      if (!raw) return false;
      const s = JSON.parse(raw);
      Session.userId  = s.userId;
      Session.farmId  = s.farmId;
      Session.plotIds = s.plotIds || [];
      return true;
    } catch(_) { return false; }
  },

  clear() {
    Session.userId = null;
    Session.farmId = null;
    Session.plotIds = [];
    try { sessionStorage.removeItem('agro_session'); } catch(_) {}
  },
};
