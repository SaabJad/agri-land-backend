# Agri-Land Backend Status

## Project Snapshot

This backend is currently centered around:

- Unity/web/mobile-compatible farm and plot storage
- image-based diagnosis sessions
- a backend-integrated chatbot flow based on `ml_models/agri_ai_system`
- early voice input/output support for diagnosis sessions

The main active work has been moving the chatbot out of the standalone CLI flow and into the FastAPI backend so it can later power a frontend chat experience.

---

## What Is Working

### Core backend

- FastAPI app boots successfully
- PostgreSQL connection is working
- tables are initializing in debug mode
- farms, plots, users, diagnosis sessions, and diagnosis messages are available in the backend

### Unity / farm data flow

- Unity-style farm payloads are accepted by the backend
- farms and plots are saved correctly
- raw Unity payloads are preserved in the database
- computed plot AI data is stored in `plot_metadata.ai`

### Diagnosis session flow

- `POST /plots/{plot_id}/diagnosis` creates a diagnosis session
- the diagnosis session stores ML result metadata
- the backend now seeds the session with chatbot messages and the first pending question
- `POST /diagnosis-sessions/{session_id}/messages` now advances the conversation instead of only saving text
- the session moves through:
  - differential phase when top predictions are close
  - questionnaire phase
  - advisory phase

### Chatbot backend integration

- the `agri_ai_system` chatbot logic is integrated into the backend
- the backend uses real plot/farm data instead of only mock context
- diagnosis confidence is refined using the chatbot answers
- severity and assessment level are computed
- treatment/recommendation output is generated
- useful memory is persisted back into `plot_metadata.chatbot_memory`
- latest diagnosis summary is persisted into `plot_metadata.ai.latestDiagnosis`

### Advisory chat

- after diagnosis is finalized, the same session can answer follow-up case-based questions
- supported follow-up topics include:
  - why this diagnosis
  - why this treatment
  - confidence
  - cause
  - weather
  - irrigation
  - fertilizer
  - product suitability
  - monitoring
  - yield risk

### Voice endpoint structure

- `POST /diagnosis-sessions/{session_id}/voice-message` exists
- audio upload is routed into the same diagnosis/advisory session flow
- AI reply audio generation is supported in the response schema
- the backend now returns clearer transcription setup errors instead of only saying transcription failed
- a UTF-8 `requirements-ml.txt` now exists at the repo root for backend ML/voice setup

---

## What Is Partially Working

### Image diagnosis ML

- the diagnosis endpoint structure is working
- the backend venv now imports `cv2`, `torch`, `torchvision`, and `ultralytics` successfully
- the real ML pipeline import now works from the FastAPI backend environment
- a local smoke test against `sticky.png` returned a real inference result instead of mock fallback
- mock fallback still exists for environments where the heavy ML stack is missing

### Voice transcription

- the backend voice path is implemented
- the uploaded audio format we checked looked valid
- first-time Whisper usage can trigger a model download from Hugging Face
- voice transcription depends on local packages such as:
  - `faster-whisper` or `SpeechRecognition`

### Voice synthesis

- audio synthesis response support is implemented
- actual synthesis depends on local packages such as:
  - `edge-tts`
  - `pyttsx3`
  - `playsound`

---

## What Is Pending

### 1. Finish real ML environment setup

Pending:

- verify the Swagger/API path now returns live inference instead of mock fallback after backend restart
- test more real uploaded field images across both `symptom` and `insect` flows

### 2. Finish voice environment setup

Pending:

- install missing voice dependencies in the active environment
- complete first Whisper model download and cache warm-up
- verify `/voice-message` end to end with a real Arabic and English sample
- confirm AI audio generation returns usable base64 audio

### 3. Improve voice performance

Recommended next improvements:

- cache the Whisper model globally instead of loading it on demand
- optionally switch from Whisper `base` to `tiny` for faster local/backend testing
- avoid server-side TTS initialization unless audio output is explicitly requested

### 4. Frontend/API readiness improvements

Pending:

- define the exact frontend contract for chatbot session rendering
- expose session state more cleanly if the frontend needs explicit status cards or summaries
- decide whether to keep one unified chat endpoint or split diagnosis chat from general farm advisory chat later

### 5. General farm chatbot expansion

Right now the chatbot is primarily diagnosis-grounded.

Pending if we want broader farm conversation:

- add non-diagnosis farm advisory intents
- let the model answer more about stored farm/plot context outside the image-diagnosis flow
- define what long-term farm memory should be stored beyond diagnosis memory

### 6. Testing and hardening

Pending:

- add proper automated tests for chatbot session transitions
- add tests for advisory mode responses
- add tests for voice message failure/success cases
- verify behavior when session state is missing or corrupted
- review and normalize error responses

---

## Known Issues / Notes

- `requirements-ml.txt` is the intended backend install path for real diagnosis dependencies
- `requirements-ml.txt` now pins `numpy<2` and `opencv-python<4.13` to avoid the pandas/OpenCV version conflict we hit during setup
- first-time `faster-whisper` usage may be slow because the model downloads from Hugging Face
- Hugging Face warnings about missing `HF_TOKEN` are not fatal
- Windows dev environments may show cache/symlink warnings during Whisper download
- voice features are implemented in code, but local dependencies still determine whether they work live

---

## Current Recommendation

The backend is in a good state for:

- text-based diagnosis chat testing
- advisory follow-up testing
- preparing a frontend chat integration

The most important next step is:

1. finish the local voice/image ML dependency setup
2. verify real end-to-end voice flow
3. then decide whether to expand from diagnosis chat into a broader farm assistant
