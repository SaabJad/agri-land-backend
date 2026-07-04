import { useEffect, useRef, useState } from 'react';
import { useSession } from '../../state/SessionContext.jsx';
import { AI, Diagnosis } from '../../api/api.js';
import { logActivity } from '../../utils/activityLog.js';

/* AI Assistant chat screen — ports js/chatbot.js's full logic: image+plot -> Diagnosis.start,
   image-only -> AI.chatImage, active diagnosis -> Diagnosis.reply, plain text -> AI.chat, plus
   MediaRecorder-based voice recording -> AI.chatVoice. DOM mutation (innerHTML/appendChild) is
   replaced with a `messages` state array rendered as JSX; the API-call branching and session
   bookkeeping (diagSession) is preserved exactly. */

function fmtTime() {
  return new Date().toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
}

function formatBotText(text) {
  return (text || '').replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>').replace(/\n/g, '<br>');
}

let msgIdCounter = 0;
function nextId() { return ++msgIdCounter; }

/* The diagnosis question graph (ml_models/agri_ai_system/core/question_graph.py) returns a real
   `options` array per question — e.g. ["fungicide","insecticide","fertilizer","other","unknown"]
   or ["all","some","unknown"] — not always yes/no. Labels here are for DISPLAY only; the value
   sent back to the backend is always the original English token, since that's what the backend's
   answer-matching logic expects regardless of UI language. */
const OPTION_LABELS_AR = {
  yes: 'نعم', no: 'لا', unknown: 'غير معروف', not_sure: 'غير متأكد',
  all: 'الكل', some: 'بعض', other: 'أخرى', both: 'كلاهما',
  fungicide: 'مبيد فطري', insecticide: 'مبيد حشري', fertilizer: 'سماد',
  spray: 'رش', soil: 'تربة', seed: 'بذرة',
  low: 'منخفض', moderate: 'متوسط', high: 'مرتفع',
  older_or_lower_leaves: 'الأوراق القديمة/السفلية',
  younger_or_upper_leaves: 'الأوراق الأصغر/العلوية',
  // Backend suggested_actions keys
  view_plot_records: 'عرض سجلات الحقل',
  consult_agronomist: 'استشارة خبير زراعي',
  take_picture: 'رفع صورة',
  schedule_irrigation: 'جدولة الري',
  apply_treatment: 'تطبيق العلاج',
  check_soil: 'فحص التربة',
  monitor_crop: 'متابعة المحصول',
};

function optionLabel(value, lang) {
  if (lang === 'ar' && OPTION_LABELS_AR[value]) return OPTION_LABELS_AR[value];
  return value.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase());
}

/* Builds the {label, value} choice list for a pending_question, or [] if it's a free-text /
   numeric question that shouldn't show any quick-reply buttons at all. */
function choicesForPendingQuestion(pendingQuestion, lang) {
  if (!pendingQuestion || pendingQuestion.answer_type !== 'choice') return [];
  const options = pendingQuestion.options || [];
  return options.map((value) => ({ label: optionLabel(value, lang), value }));
}

/* These three are frontend-invented follow-up suggestions (not sourced from a pending_question),
   shown once a diagnosis reaches the advisory phase. */
function advisorySuggestions(lang) {
  if (lang === 'ar') {
    return [
      { label: 'اسأل سؤالاً آخر', value: 'Ask another question' },
      { label: 'تحقق من الطقس', value: 'Check weather' },
      { label: 'أظهر خطة الري', value: 'Show irrigation plan' },
    ];
  }
  return ['Ask another question', 'Check weather', 'Show irrigation plan'];
}

function makeInitialMessage(name, lang = 'en') {
  if (lang === 'ar') {
    return {
      id: nextId(),
      isUser: false,
      html: `أهلاً <strong id="chatName">${name || 'صديقي'}</strong>! أنا مساعدك الذكي AgriLand. يمكنني المساعدة في:<br><br>• تشخيص أمراض المحاصيل من الصور<br>• نصائح الري والتسميد<br>• توصيات حسب الطقس<br>• استراتيجيات تحسين المحصول`,
      quickReplies: ['الري', 'تحليل المحصول', 'تنبيهات الآفات', 'التسميد'],
      quickReplyValues: [
        'ما الذي يجب أن أفعله بخصوص الري اليوم؟',
        'حلل مرحلة نمو الذرة عندي',
        'ما هي الآفات التي يجب أن أنتبه لها؟',
        'أعطني جدول تسميد',
      ],
      time: 'الآن',
    };
  }
  return {
    id: nextId(),
    isUser: false,
    html: `Hello <strong id="chatName">${name || 'Ahmad'}</strong>! I'm your AgriLand AI. I can help with:<br><br>• Crop disease diagnosis from photos<br>• Irrigation &amp; fertilization advice<br>• Weather-based recommendations<br>• Yield optimization strategies`,
    quickReplies: ['Irrigation', 'Crop analysis', 'Pest alerts', 'Fertilizer'],
    quickReplyValues: [
      'What should I do about irrigation today?',
      'Analyze my corn growth stage',
      'What pests should I watch for?',
      'Give me a fertilization schedule',
    ],
    time: 'Just now',
  };
}

export default function Chat({ active, name, plots, pendingImages, onConsumePendingImages }) {
  const Session = useSession();
  const [messages, setMessages] = useState(() => [{
    id: 0, isUser: false, time: 'Just now',
    html: 'Hi! Before we start, which language would you like to use?<br><span style="font-size:11.5px;color:var(--txt3)">قبل أن نبدأ، ما هي اللغة التي تفضلها؟</span>',
    languageChoice: [
      { label: 'English', value: 'en' },
      { label: 'العربية', value: 'ar' },
    ],
  }]);
  const [input, setInput] = useState('');
  const [imgs, setImgs] = useState([]); // pending image File objects
  const [typing, setTyping] = useState(false);
  const [isRec, setIsRec] = useState(false);
  const [recSec, setRecSec] = useState(0);
  const [pendingDiagnosisImage, setPendingDiagnosisImage] = useState(null); // { file, txt } awaiting a disease/insect choice
  const [pendingPlotChoice, setPendingPlotChoice] = useState(null); // { file, txt, diagnosisType } awaiting which-plot choice
  const [aiAudioUrl, setAiAudioUrl] = useState(null); // currently playable AI reply audio, or null
  const [isSpeaking, setIsSpeaking] = useState(false); // true while the <audio> element is actually playing
  const [chatLanguage, setChatLanguage] = useState(null); // 'en' | 'ar' — null until chosen
  const [responseMode, setResponseMode] = useState(null); // 'voice' | 'text' — null until chosen
  const [liveCaption, setLiveCaption] = useState(''); // live on-screen words while recording

  const msgsRef = useRef(null);
  const textareaRef = useRef(null);
  const mediaRecRef = useRef(null);
  const recChunksRef = useRef([]);
  const recIntRef = useRef(null);
  const recognitionRef = useRef(null); // browser SpeechRecognition instance, for live captions
  const diagSessionRef = useRef(null); // { sessionId, plotId, phase }
  const audioRef = useRef(null);

  // Pick up images handed off from elsewhere (e.g. a future photo-upload entry point) the same
  // way handlePhoto() used to push into the shared `imgs` array and nav('chat').
  useEffect(() => {
    if (pendingImages && pendingImages.length) {
      setImgs(prev => [...prev, ...pendingImages]);
      onConsumePendingImages?.();
    }
  }, [pendingImages, onConsumePendingImages]);

  useEffect(() => {
    const el = msgsRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, typing]);

  function addUserMsg(text, imgFile) {
    let imgHtml = '';
    if (imgFile) {
      const url = URL.createObjectURL(imgFile);
      imgHtml = `<img src="${url}" style="max-width:190px;border-radius:9px;display:block">`;
    }
    const id = nextId();
    setMessages(prev => [...prev, {
      id, isUser: true, html: text || (chatLanguage === 'ar' ? 'جاري تحليل الصورة…' : 'Analyzing the image…'), imgHtml, time: fmtTime(),
    }]);
    return id;
  }

  /* Swaps a user message's placeholder text (e.g. "🎤 Voice message (5s)") for the real
     transcript once the backend returns it — so the sent bubble reads like an actual chat
     message instead of staying a generic audio placeholder forever. */
  function updateUserMsgText(id, text) {
    if (!text) return;
    setMessages(prev => prev.map(m => (m.id === id ? { ...m, html: text.replace(/</g, '&lt;') } : m)));
  }

  /* `choices` items may be plain strings (label === value, today's existing static suggestions)
     or {label, value} objects (dynamic, localized options sourced from the backend's actual
     pending_question.options) — normalize to parallel label/value arrays either way. */
  function splitChoices(choices) {
    const labels = choices.map(c => (typeof c === 'string' ? c : c.label));
    const values = choices.map(c => (typeof c === 'string' ? c : c.value));
    return { labels, values };
  }

  function addBotMsg(text, choices = [], audioUrl = null) {
    const { labels, values } = splitChoices(choices);
    setMessages(prev => [...prev, {
      id: nextId(), isUser: false, html: formatBotText(text), quickReplies: labels, quickReplyValues: values, audioUrl, time: fmtTime(),
    }]);
  }

  /* Adds a bot message and, if the farmer's preference is "voice", also synthesizes and plays
     it — covering typed questions too, not just ones asked by voice. TTS failure never blocks
     the text reply that's already on screen. */
  async function addBotMsgWithVoice(text, choices = []) {
    const id = nextId();
    const { labels, values } = splitChoices(choices);
    setMessages(prev => [...prev, {
      id, isUser: false, html: formatBotText(text), quickReplies: labels, quickReplyValues: values, audioUrl: null, time: fmtTime(),
    }]);
    if (responseMode === 'voice') {
      try {
        const url = await AI.textToSpeech({ text, language: chatLanguage || 'en' });
        setMessages(prev => prev.map(m => (m.id === id ? { ...m, audioUrl: url } : m)));
        setAiAudioUrl(url);
      } catch (_) { /* keep the text reply even if speech synthesis fails */ }
    }
  }

  function chooseLanguage(lang) {
    setChatLanguage(lang);
    setMessages(prev => [...prev, {
      id: nextId(), isUser: false, time: fmtTime(),
      html: lang === 'ar'
        ? 'تمام! هل تفضل أن يرد عليك المساعد بالصوت أم بالنص؟'
        : 'Got it! Would you like the assistant to reply with voice or text?',
      responseModeChoice: [
        { label: lang === 'ar' ? '🔊 صوت' : '🔊 Voice', value: 'voice' },
        { label: lang === 'ar' ? '💬 نص' : '💬 Text', value: 'text' },
      ],
    }]);
  }

  function chooseResponseMode(mode) {
    setResponseMode(mode);
    setMessages(prev => [...prev, makeInitialMessage(name, chatLanguage || 'en')]);
  }

  /* Like addBotMsg, but the buttons trigger the disease/insect choice instead of resending text. */
  function addDiagnosisChoiceMsg() {
    const isAr = chatLanguage === 'ar';
    setMessages(prev => [...prev, {
      id: nextId(), isUser: false, time: fmtTime(),
      html: formatBotText(isAr ? 'ما الذي يجب أن أتحقق منه في هذه الصورة؟' : 'What should I check for in this photo?'),
      diagnosisChoice: [
        { label: isAr ? '🌿 مرض / عرض' : '🌿 Disease / Symptom', value: 'symptom' },
        { label: isAr ? '🐛 حشرة / آفة' : '🐛 Insect / Pest', value: 'insect' },
      ],
    }]);
  }

  /* Asks which plot this photo is actually about, instead of silently filing every diagnosis
     under whichever plot happens to be first - the diagnosis history (and the "Diagnosed" field
     Unity's plot panel shows) is per-plot on the backend (DiagnosisSession.plot_id), so guessing
     wrong here means the right plot never shows the problem and an unrelated plot does. */
  function addPlotChoiceMsg() {
    const isAr = chatLanguage === 'ar';
    setMessages(prev => [...prev, {
      id: nextId(), isUser: false, time: fmtTime(),
      html: formatBotText(isAr ? 'أي قطعة أرض يتعلق بها هذا؟' : 'Which plot is this about?'),
      plotChoice: (plots || []).map((p, i) => ({ label: p.name || `Plot ${i + 1}`, value: p.dbPlotId })),
    }]);
  }

  function ar() {
    const ta = textareaRef.current;
    if (!ta) return;
    ta.style.height = 'auto';
    ta.style.height = Math.min(ta.scrollHeight, 120) + 'px';
  }

  /* Runs the actual image-diagnosis API call once a disease/insect choice (and, when there's more
     than one plot, a which-plot choice) has been made. Extracted out of sendMsg so the choice
     prompts can intercept before any network call. plotId is the farmer's actual choice now, not
     an assumed default - see addPlotChoiceMsg. */
  async function runImageDiagnosis(imageFile, diagnosisType, txt, plotId) {
    const userId = Session.userId || 1;
    const farmId = Session.farmId || null;

    let answer = '';
    let suggestedActions = [];
    let introAudioUrl = null;

    const language = chatLanguage || 'en';
    const wantsAudio = responseMode !== 'text';

    if (plotId) {
      try {
        const ds = await Diagnosis.start({ plotId, imageFile, diagnosisType, language, includeAudio: wantsAudio });
        diagSessionRef.current = { sessionId: ds.id, plotId, phase: ds.metadata_json?.chatbot_state?.phase || 'questionnaire' };
        const pendingQuestion = ds.metadata_json?.chatbot_state?.pending_question;
        const introMsgs = (ds.messages || []).map(m => m.content).filter(Boolean);
        const pending = pendingQuestion?.text || '';
        answer = introMsgs.length
          ? introMsgs.join('\n\n')
          : language === 'ar'
            ? `تم تحليل الصورة — التوقع الأولي: **${ds.initial_prediction}** (بثقة ${Math.round((ds.initial_confidence || 0) * 100)}%).\n\n${pending}`
            : `Leaf analysed — initial prediction: **${ds.initial_prediction}** (${Math.round((ds.initial_confidence || 0) * 100)}% confidence).\n\n${pending}`;
        suggestedActions = choicesForPendingQuestion(pendingQuestion, language);
        introAudioUrl = ds.ai_audio?.audioUrl || null;
      } catch (_) {
        const baseMsg = diagnosisType === 'insect'
          ? 'diagnose insect damage in this plant image'
          : 'diagnose disease symptoms in this plant image';
        const r = await AI.chatImage({ userId, message: txt ? `${txt} — ${baseMsg}` : baseMsg, imageFile, farmId, plotId, diagnosisType, language });
        answer = r.answer || r.message || '';
        if (r.requires_image) answer += language === 'ar'
          ? '\n\n📸 يُرجى رفع صورة أوضح للحصول على تشخيص أدق.'
          : '\n\n📸 Please upload a clearer photo for better analysis.';
      }
    } else {
      const baseMsg = diagnosisType === 'insect'
        ? 'diagnose insect damage in this plant image'
        : 'diagnose disease symptoms in this plant image';
      const r = await AI.chatImage({ userId, message: txt ? `${txt} — ${baseMsg}` : baseMsg, imageFile, farmId, plotId, diagnosisType, language });
      answer = r.answer || r.message || '';
    }

    return { answer, suggestedActions, introAudioUrl };
  }

  /* Fires once the farmer picks "Disease / Symptom" or "Insect / Pest" for a pending photo.
     With 0-1 plots there's nothing to ask, so it goes straight to diagnosis (a solo plot is
     unambiguous); with 2+, the which-plot prompt intercepts before any network call. */
  async function chooseDiagnosisType(type) {
    const pending = pendingDiagnosisImage;
    if (!pending) return;
    setPendingDiagnosisImage(null);

    if ((plots || []).length >= 1) {
      setPendingPlotChoice({ file: pending.file, txt: pending.txt, diagnosisType: type });
      addPlotChoiceMsg();
      return;
    }

    // No plots configured yet — run analysis without a plot link
    await finishImageDiagnosis(pending.file, type, pending.txt, Session.plotIds[0] || null, null);
  }

  /* Fires once the farmer picks which plot a photo's problem belongs to. */
  async function choosePlotForDiagnosis(plotId) {
    const pending = pendingPlotChoice;
    if (!pending) return;
    setPendingPlotChoice(null);
    const chosenPlot = (plots || []).find(p => p.dbPlotId === plotId);
    await finishImageDiagnosis(pending.file, pending.diagnosisType, pending.txt, plotId, chosenPlot?.name);
  }

  async function finishImageDiagnosis(file, diagnosisType, txt, plotId, plotName) {
    setTyping(true);
    try {
      const { answer, suggestedActions, introAudioUrl } = await runImageDiagnosis(file, diagnosisType, txt, plotId);
      setTyping(false);
      if (introAudioUrl) {
        // Backend already synthesized audio using the same path as Q2+ replies — use it
        // directly so Q1 and Q2 are guaranteed to use the same voice engine, with no
        // async race from a separate /text-to-speech call returning late.
        addBotMsg(answer, suggestedActions, introAudioUrl);
        setAiAudioUrl(introAudioUrl);
      } else {
        addBotMsgWithVoice(answer, suggestedActions);
      }
      // Log the diagnosis to the activity history so it shows on the Dashboard
      if (Session.farmId) {
        logActivity(Session.farmId, {
          type: 'diagnosis_run', title: 'AI Diagnosis run',
          detail: `${diagnosisType || 'Image diagnosis'} — AI response recorded.`,
          plotName: plotName || null,
        });
      }
    } catch (e) {
      setTyping(false);
      console.error('[Chat API]', e);
      const isNet = e.message === 'Failed to fetch' || e.message?.includes('NetworkError') || e.message?.includes('fetch');
      addBotMsg(chatLanguage === 'ar'
        ? (isNet ? 'تعذّر الوصول إلى الخادم. يُرجى المحاولة مرة أخرى.' : `تعذّر تحليل الصورة: ${e.message}`)
        : `Sorry, I couldn't reach the server right now. Please try again shortly.`,
        ['Try again']);
    }
  }

  async function sendMsg(overrideText, displayText) {
    const txt = (overrideText !== undefined ? overrideText : input).trim();
    const hasImg = imgs.length > 0;
    if (!txt && !hasImg) return;

    let imgFile = null;
    if (hasImg) {
      imgFile = imgs[0];
      setImgs([]);
    }
    const shown = displayText !== undefined ? displayText : txt;
    addUserMsg(shown ? shown.replace(/</g, '&lt;') : '', imgFile);
    setInput('');
    requestAnimationFrame(ar);

    const diagSessionForImg = diagSessionRef.current;
    if (hasImg && diagSessionForImg?.phase !== 'completed') {
      /* Don't call any diagnosis/chat-image endpoint yet — ask which kind of problem this is
         first, so the right classifier (disease/symptom vs insect) actually gets used. */
      setPendingDiagnosisImage({ file: imgFile, txt });
      addDiagnosisChoiceMsg();
      return;
    }

    setTyping(true);

    try {
      const userId = Session.userId || 1;
      const farmId = Session.farmId || null;
      const plotId = Session.plotIds[0] || null;

      let answer = '';
      let suggestedActions = [];
      let diagnosisAudioUrl = null;
      const diagSession = diagSessionRef.current;

      const language = chatLanguage || 'en';
      const wantsAudio = responseMode !== 'text';

      if (diagSession) {
        /* ── Continuing an active diagnosis session ──
           "advisory" is a real, ongoing backend phase (not a sign the session is "done") - it's
           where follow-ups like "what if I delay treatment a day?" get answered using the actual
           diagnosis/severity context. Keep routing through the diagnosis session for as long as
           it exists; switching to the unrelated general chat here was silently discarding that
           context and falling back to a generic "no simulation connected" non-answer. */
        const r = await Diagnosis.reply({ sessionId: diagSession.sessionId, content: txt, language, includeAudio: wantsAudio });
        diagSessionRef.current = { ...diagSession, phase: r.phase };
        diagnosisAudioUrl = r.ai_audio?.audioUrl || null;
        if (r.phase === 'advisory') {
          answer = r.ai_message?.content || r.diagnosis_summary || (language === 'ar' ? 'اكتمل التشخيص.' : 'Diagnosis complete.');
          suggestedActions = advisorySuggestions(language);
        } else {
          answer = r.ai_message?.content || '';
          suggestedActions = choicesForPendingQuestion(r.pending_question, language);
        }

      } else {
        /* ── Standard AI chat ── */
        const r = await AI.chat({ userId, message: txt, farmId, plotId, language });
        answer = r.answer || '';
        if (r.requires_image) {
          suggestedActions = [{ label: language === 'ar' ? 'رفع صورة' : 'Upload photo', value: 'Upload photo' }];
          answer += language === 'ar'
            ? '\n\n📸 للحصول على تشخيص أدق، يُرجى رفع صورة للأوراق أو المنطقة المتضررة.'
            : '\n\n📸 For a more accurate diagnosis, please upload a photo of the affected leaves.';
        } else if (r.suggested_actions?.length) {
          suggestedActions = r.suggested_actions.map(a => ({ label: optionLabel(a, language), value: a }));
        }
      }

      setTyping(false);
      if (diagnosisAudioUrl) {
        // Diagnosis.reply already bundled synthesized audio in this same response — use it
        // directly instead of firing a second, redundant text-to-speech round trip.
        addBotMsg(answer, suggestedActions, diagnosisAudioUrl);
        setAiAudioUrl(diagnosisAudioUrl);
      } else {
        addBotMsgWithVoice(answer, suggestedActions);
      }

    } catch (e) {
      setTyping(false);
      console.error('[Chat API]', e);
      const isNet = e.message === 'Failed to fetch' || e.message?.includes('NetworkError') || e.message?.includes('fetch');
      addBotMsg(chatLanguage === 'ar'
        ? (isNet ? 'تعذّر الوصول إلى الخادم. يُرجى المحاولة مرة أخرى.' : `تعذّر الاتصال بالمساعد: ${e.message}`)
        : `Sorry, I couldn't reach the server right now. Please try again shortly.`,
        ['Try again', 'Check weather', 'Irrigation advice']);
    }
  }

  function sq(value, displayLabel) {
    setInput(value);
    sendMsg(value, displayLabel);
  }

  function chatKey(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMsg();
    }
  }

  function clearChat() {
    const isAr = chatLanguage === 'ar';
    const confirmed = window.confirm(
      isAr ? 'هل تريد مسح المحادثة وبدء محادثة جديدة؟' : 'Clear the chat and start a new conversation?'
    );
    if (!confirmed) return;
    AI.resetSession();
    diagSessionRef.current = null;
    // Reset language and response-mode so the full onboarding flow replays
    setChatLanguage(null);
    setResponseMode(null);
    setAiAudioUrl(null);
    setMessages([{
      id: nextId(), isUser: false, time: fmtTime(),
      html: 'Hi! Before we start, which language would you like to use?<br><span style="font-size:11.5px;color:var(--txt3)">قبل أن نبدأ، ما هي اللغة التي تفضلها؟</span>',
      languageChoice: [
        { label: 'English', value: 'en' },
        { label: 'العربية', value: 'ar' },
      ],
    }]);
  }

  /* Phone camera photos can be 4000px+/several MB — uploading that as-is risks the backend
     running out of memory decoding it (confirmed: a 5.8MB test image triggered a 502
     "Application failed to respond" from a real container crash, while a small one worked
     fine). Resizing client-side keeps uploads fast and keeps the server-side decode cheap,
     without losing the detail diagnosis actually needs. */
  function resizeImageFile(file, maxDimension = 1600, quality = 0.85) {
    return new Promise((resolve) => {
      const img = new Image();
      const url = URL.createObjectURL(file);
      img.onload = () => {
        let { width, height } = img;
        if (width > maxDimension || height > maxDimension) {
          if (width >= height) {
            height = Math.round(height * (maxDimension / width));
            width = maxDimension;
          } else {
            width = Math.round(width * (maxDimension / height));
            height = maxDimension;
          }
        }
        const canvas = document.createElement('canvas');
        canvas.width = width;
        canvas.height = height;
        canvas.getContext('2d').drawImage(img, 0, 0, width, height);
        URL.revokeObjectURL(url);
        canvas.toBlob((blob) => {
          if (!blob) { resolve(file); return; } // fall back to the original on any failure
          resolve(new File([blob], file.name.replace(/\.\w+$/, '.jpg'), { type: 'image/jpeg' }));
        }, 'image/jpeg', quality);
      };
      img.onerror = () => resolve(file); // not a decodable image client-side — let the server decide
      img.src = url;
    });
  }

  async function handlePhotoInput(e) {
    const files = Array.from(e.target.files || []);
    e.target.value = '';
    if (!files.length) return;
    const resized = await Promise.all(files.map(f => resizeImageFile(f)));
    setImgs(prev => [...prev, ...resized]);
  }

  function rmImg(idx) {
    setImgs(prev => prev.filter((_, i) => i !== idx));
  }

  function togRec() { isRec ? stopRec() : startRec(); }

  /* Live, on-screen captions while recording — purely a visual aid using the browser's own
     speech recognition (Chrome/Edge). The actual transcript sent to the AI still comes from the
     recorded audio blob via the backend's Whisper pipeline, unaffected by this — if the browser
     doesn't support live recognition (e.g. Firefox), recording just proceeds without captions. */
  function startLiveCaption() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      console.warn('[liveCaption] SpeechRecognition not supported in this browser.');
      return;
    }
    try {
      const recognition = new SR();
      recognition.continuous = true;
      recognition.interimResults = true;
      // 'ar-LB' (Lebanese) is too narrow a locale for several browsers' speech-recognition
      // support (TTS locale support is broader than recognition locale support) — 'ar-SA' is
      // far more consistently recognized.
      recognition.lang = chatLanguage === 'ar' ? 'ar-SA' : 'en-US';
      recognition.onresult = (e) => {
        let text = '';
        for (let i = 0; i < e.results.length; i++) text += e.results[i][0].transcript;
        setLiveCaption(text);
      };
      let hadError = false;
      recognition.onerror = (e) => {
        console.warn('[liveCaption] SpeechRecognition error:', e.error);
        // "network" means the browser's speech-recognition backend is unreachable in this
        // environment — retrying immediately just repeats the same failure forever (this is
        // what was actually happening before: an unbounded restart loop on every failure).
        // Give up silently for this recording; the actual audio recording/transcription is
        // completely unaffected, captions are a bonus when available, not a dependency.
        if (e.error === 'network' || e.error === 'not-allowed' || e.error === 'service-not-allowed') {
          hadError = true;
        }
      };
      recognition.onend = () => {
        // Chrome auto-stops recognition after a period of silence even mid-recording — restart
        // seamlessly unless stopLiveCaption() already cleared the ref (i.e. we actually stopped)
        // or we just hit a persistent error above.
        if (recognitionRef.current === recognition && !hadError) {
          try { recognition.start(); } catch (_) {}
        }
      };
      recognition.start();
      recognitionRef.current = recognition;
    } catch (e) {
      console.warn('[liveCaption] Failed to start:', e);
    }
  }

  function stopLiveCaption() {
    try { recognitionRef.current?.stop(); } catch (_) {}
    recognitionRef.current = null;
    setLiveCaption('');
  }

  async function startRec() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      recChunksRef.current = [];
      const mediaRec = new MediaRecorder(stream);
      mediaRec.ondataavailable = (e) => { if (e.data.size > 0) recChunksRef.current.push(e.data); };
      mediaRec.start();
      mediaRecRef.current = mediaRec;
      setIsRec(true);
      setRecSec(0);
      recIntRef.current = setInterval(() => {
        setRecSec(s => s + 1);
      }, 1000);
      startLiveCaption();
    } catch (_) {
      addBotMsg('Microphone access denied. Please allow microphone permission in your browser settings.');
    }
  }

  /* Lets the farmer cut off a spoken reply mid-sentence instead of having to wait it out. */
  function stopSpeaking() {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
    }
    setAiAudioUrl(null);
    setIsSpeaking(false);
  }

  async function stopRec() {
    const mediaRec = mediaRecRef.current;
    if (!mediaRec) return;
    const capturedCaption = liveCaption; // grab before stopLiveCaption() clears it
    setIsRec(false);
    clearInterval(recIntRef.current);
    stopLiveCaption();

    mediaRec.stop();
    mediaRec.stream.getTracks().forEach(t => t.stop());

    await new Promise(r => { mediaRec.onstop = r; });
    const blob = new Blob(recChunksRef.current, { type: 'audio/webm' });
    const seconds = recSec;

    /* Confirmed by direct testing: very short clips (<~2s) crash the backend's transcription
       step at a level it can't recover from cleanly (502, not a normal error) — a known
       Whisper/CTranslate2 edge case with near-empty audio. 3s+ is reliably safe. Block short
       recordings client-side rather than risk the crash. */
    if (seconds < 2) {
      addBotMsg(chatLanguage === 'ar'
        ? 'كان التسجيل قصيرًا جدًا. حاول مرة أخرى وتحدث لمدة ثانيتين على الأقل.'
        : 'That recording was too short. Please hold the mic a little longer (at least 2 seconds) and try again.');
      return;
    }

    /* Photo + voice together: there's no backend endpoint that accepts an image and an audio
       file in one request, so when a photo is already attached we use the live, on-screen
       transcript (the same Web Speech API captions, not the backend's Whisper pipeline) as the
       message text that travels alongside the photo through the normal image-diagnosis flow,
       instead of sending the audio blob anywhere. Voice-only (no photo) is unaffected below. */
    if (imgs.length > 0 && capturedCaption.trim()) {
      const imgFile = imgs[0];
      setImgs([]);
      addUserMsg(capturedCaption.replace(/</g, '&lt;'), imgFile);
      setPendingDiagnosisImage({ file: imgFile, txt: capturedCaption });
      addDiagnosisChoiceMsg();
      return;
    }

    const voiceMsgId = addUserMsg(chatLanguage === 'ar' ? `🎤 رسالة صوتية (${seconds}ث)` : `🎤 Voice message (${seconds}s)`, null);
    setTyping(true);

    const diagSession = diagSessionRef.current;
    const language = chatLanguage || 'en';
    const wantsAudio = responseMode !== 'text';

    /* PRIMARY PATH: Use the browser's Speech Recognition transcript (already captured above as
       capturedCaption) instead of sending audio to the backend for Whisper transcription.
       This fixes two things at once:
       1. Lebanese/Arabic dialect accuracy — Google's Speech API (browser) handles it far better
          than Whisper-tiny, which is all Railway's free-tier RAM budget can fit.
       2. OOM prevention — Whisper+PyTorch loading on top of the already-resident YOLO model
          was exceeding the container memory limit and crashing the server on every voice call.
       FALLBACK: if the browser's Speech Recognition returned nothing (Firefox, network issue,
       mic too quiet), fall back to sending the audio blob for server-side transcription. */
    const useCaption = capturedCaption.trim().length > 0;

    try {
      if (diagSession) {
        let r;
        if (useCaption) {
          updateUserMsgText(voiceMsgId, capturedCaption);
          r = await Diagnosis.reply({ sessionId: diagSession.sessionId, content: capturedCaption, language, includeAudio: wantsAudio });
        } else {
          r = await Diagnosis.replyVoice({ sessionId: diagSession.sessionId, audioBlob: blob, language, includeAudio: wantsAudio });
          updateUserMsgText(voiceMsgId, r.transcript);
        }
        diagSessionRef.current = { ...diagSession, phase: r.phase };
        setTyping(false);
        let answer; let suggestedActions = [];
        if (r.phase === 'advisory') {
          answer = r.ai_message?.content || r.diagnosis_summary || (language === 'ar' ? 'اكتمل التشخيص.' : 'Diagnosis complete.');
          suggestedActions = advisorySuggestions(language);
        } else {
          answer = r.ai_message?.content || '';
          suggestedActions = choicesForPendingQuestion(r.pending_question, language);
        }
        addBotMsg(answer, suggestedActions, r.ai_audio?.audioUrl || null);
        if (r.ai_audio?.audioUrl) setAiAudioUrl(r.ai_audio.audioUrl);
      } else if (wantsAudio) {
        if (useCaption) {
          updateUserMsgText(voiceMsgId, capturedCaption);
          const r = await AI.chat({ userId: Session.userId || 1, message: capturedCaption, farmId: Session.farmId || null, plotId: Session.plotIds[0] || null, language });
          setTyping(false);
          addBotMsgWithVoice(r.answer || '', r.suggested_actions || []);
        } else {
          const r = await AI.chatVoiceSpeak({ userId: Session.userId || 1, audioBlob: blob, language });
          setTyping(false);
          updateUserMsgText(voiceMsgId, r.transcript);
          addBotMsg('', [], r.audioUrl || null);
          if (r.audioUrl) setAiAudioUrl(r.audioUrl);
        }
      } else {
        if (useCaption) {
          updateUserMsgText(voiceMsgId, capturedCaption);
          const r = await AI.chat({ userId: Session.userId || 1, message: capturedCaption, farmId: Session.farmId || null, plotId: Session.plotIds[0] || null, language });
          setTyping(false);
          addBotMsg(r.answer || '');
        } else {
          const r = await AI.chatVoice({ userId: Session.userId || 1, audioBlob: blob, language });
          setTyping(false);
          updateUserMsgText(voiceMsgId, r.transcript);
          addBotMsg(r.answer || '');
        }
      }
    } catch (e) {
      setTyping(false);
      const isNet = e.message === 'Failed to fetch' || e.message?.includes('NetworkError') || e.message?.includes('fetch');
      addBotMsg(chatLanguage === 'ar'
        ? (isNet ? 'تعذّر الوصول إلى الخادم. يُرجى المحاولة مرة أخرى.' : `فشل معالجة الصوت: ${e.message}`)
        : (isNet ? 'Could not reach the server. Please try again in a moment.' : `Voice processing failed: ${e.message}`));
    }
  }

  const recMin = Math.floor(recSec / 60);
  const recSecDisp = (recSec % 60).toString().padStart(2, '0');

  return (
    <div id="scr-chat" className={`scr${active === 'chat' ? ' on' : ''}`}>
      <div id="chatbot-scr">
        <div className="ctop">
          <div className="cav"><svg className="ic"><use href="#i-leaf" /></svg></div>
          <div>
            <div className="cn">AgriLand AI</div>
            <div className="cst2"><span className="sdot"></span>Online · Agronomy specialist</div>
          </div>
          <div style={{ marginLeft: 'auto', display: 'flex', gap: 8 }}>
            <button
              className="ib"
              onClick={clearChat}
              title={chatLanguage === 'ar' ? 'مسح المحادثة' : 'Clear chat'}
              aria-label="Clear chat"
              style={{ display: 'flex', alignItems: 'center', gap: 5, padding: '0 10px', width: 'auto', borderRadius: 14, fontSize: 12 }}
            >
              <svg className="ic ic-sm"><use href="#i-trash" /></svg>
              <span>{chatLanguage === 'ar' ? 'مسح' : 'Clear'}</span>
            </button>
          </div>
        </div>

        <div className="cmsgs" id="msgs" ref={msgsRef}>
          {messages.map(m => (
            <div className={`msg ${m.isUser ? 'u' : 'b'}`} key={m.id}>
              <div className={`mav ${m.isUser ? 'ua' : 'ba'}`}><svg className="ic ic-sm"><use href="#i-leaf" /></svg></div>
              <div>
                {m.imgHtml ? <div style={{ marginBottom: 7 }} dangerouslySetInnerHTML={{ __html: m.imgHtml }} /> : null}
                <div className="mb" dangerouslySetInnerHTML={{ __html: m.html }} />
                {m.diagnosisChoice && (
                  <div className="qr">
                    {m.diagnosisChoice.map((choice, i) => (
                      <button key={i} className="qrb" onClick={() => chooseDiagnosisType(choice.value)}>{choice.label}</button>
                    ))}
                  </div>
                )}
                {m.plotChoice && (
                  <div className="qr">
                    {m.plotChoice.map((choice, i) => (
                      <button key={i} className="qrb" onClick={() => choosePlotForDiagnosis(choice.value)}>{choice.label}</button>
                    ))}
                  </div>
                )}
                {m.languageChoice && (
                  <div className="qr">
                    {m.languageChoice.map((choice, i) => (
                      <button key={i} className="qrb" onClick={() => chooseLanguage(choice.value)}>{choice.label}</button>
                    ))}
                  </div>
                )}
                {m.responseModeChoice && (
                  <div className="qr">
                    {m.responseModeChoice.map((choice, i) => (
                      <button key={i} className="qrb" onClick={() => chooseResponseMode(choice.value)}>{choice.label}</button>
                    ))}
                  </div>
                )}
                {m.quickReplies && m.quickReplies.length > 0 && (
                  <div className="qr">
                    {m.quickReplies.map((label, i) => (
                      <button key={i} className="qrb" onClick={() => sq(m.quickReplyValues[i], label)}>{label}</button>
                    ))}
                  </div>
                )}
                {!m.isUser && m.audioUrl && (
                  <button
                    className="ib"
                    onClick={() => { setAiAudioUrl(m.audioUrl); requestAnimationFrame(() => audioRef.current?.play()); }}
                    title="Play voice reply"
                    aria-label="Play voice reply"
                    style={{ width: 28, height: 28, marginTop: 4 }}
                  >
                    <svg className="ic ic-sm"><use href="#i-volume" /></svg>
                  </button>
                )}
                <div className="mt">{m.time}</div>
              </div>
            </div>
          ))}
          {typing && (
            <div className="msg b" id="typing">
              <div className="mav ba"><svg className="ic ic-sm"><use href="#i-leaf" /></svg></div>
              <div><div className="typi"><div className="td"></div><div className="td"></div><div className="td"></div></div></div>
            </div>
          )}
        </div>

        {aiAudioUrl && (
          <audio
            ref={audioRef}
            src={aiAudioUrl}
            autoPlay
            onPlay={() => setIsSpeaking(true)}
            onPause={() => setIsSpeaking(false)}
            onEnded={() => { setAiAudioUrl(null); setIsSpeaking(false); }}
            style={{ display: 'none' }}
          />
        )}

        {isSpeaking && (
          <div style={{ display: 'flex', justifyContent: 'center', padding: '4px 0' }}>
            <button
              className="ib"
              onClick={stopSpeaking}
              title={chatLanguage === 'ar' ? 'كتم الصوت' : 'Stop speaking'}
              aria-label="Stop speaking"
              style={{ width: 'auto', height: 28, padding: '0 12px', display: 'flex', alignItems: 'center', gap: 6, borderRadius: 14 }}
            >
              <svg className="ic ic-sm"><use href="#i-volume-x" /></svg>
              <span style={{ fontSize: 12 }}>{chatLanguage === 'ar' ? 'كتم الصوت' : 'Stop speaking'}</span>
            </button>
          </div>
        )}

        <div className="cia">
          <div id="iprev" className="iprev" style={{ display: imgs.length ? 'flex' : 'none' }}>
            {imgs.map((f, i) => {
              const url = URL.createObjectURL(f);
              return (
                <div className="ipi" key={i}>
                  <img src={url} alt="" />
                  <button className="ipr" onClick={() => rmImg(i)} aria-label="Remove image">
                    <svg className="ic ic-sm"><use href="#i-x" /></svg>
                  </button>
                </div>
              );
            })}
          </div>
          {isRec && liveCaption && (
            <div style={{ padding: '8px 14px', fontSize: 13, color: 'var(--txt2)', fontStyle: 'italic', direction: chatLanguage === 'ar' ? 'rtl' : 'ltr' }}>
              {liveCaption}
            </div>
          )}
          <div id="recind" className="recind" style={{ display: isRec ? 'flex' : 'none' }}>
            <div className="rdot"></div>
            <div className="rbars">
              <div className="rbar" style={{ height: 7 }}></div>
              <div className="rbar" style={{ height: 13 }}></div>
              <div className="rbar" style={{ height: 17 }}></div>
              <div className="rbar" style={{ height: 10 }}></div>
            </div>
            <div className="rtxt">{chatLanguage === 'ar' ? 'جاري التسجيل…' : 'Recording…'}</div>
            <div className="rtime" id="rtime">{recMin}:{recSecDisp}</div>
            <button className="rstop" onClick={stopRec}>{chatLanguage === 'ar' ? 'إيقاف' : 'Stop'}</button>
          </div>
          <div className="crow">
            <div className="ctls">
              <label className="ctb" title="Photo" aria-label="Upload photo" htmlFor="phu-chat">
                <svg className="ic"><use href="#i-camera" /></svg>
              </label>
              <input type="file" id="phu-chat" style={{ display: 'none' }} accept="image/*" multiple onChange={handlePhotoInput} />
              <button className={`ctb${isRec ? ' on' : ''}`} id="vbtn" title="Voice" aria-label="Voice message" onClick={togRec}>
                <svg className="ic"><use href="#i-mic" /></svg>
              </button>
            </div>
            <div className="ciwrap">
              <textarea
                id="ci"
                ref={textareaRef}
                placeholder={chatLanguage === 'ar' ? 'اسأل عن المحاصيل، التربة، الطقس، الآفات…' : 'Ask about crops, soil, weather, pests…'}
                rows={1}
                value={input}
                onChange={(e) => { setInput(e.target.value); ar(); }}
                onKeyDown={chatKey}
              />
            </div>
            <button className="sbtn" onClick={() => sendMsg()} aria-label="Send message"><svg className="ic"><use href="#i-send" /></svg></button>
          </div>
        </div>
      </div>
    </div>
  );
}
