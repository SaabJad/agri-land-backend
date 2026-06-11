# Agri-Land Voice Feature Status

## Current Transcript Voice Support

- `POST /api/v1/ai/chat/voice` accepts a pre-transcribed `transcript` plus `voice_language`.
- Supported `voice_language` values are `en`, `ar`, and `leb`.
- Transcript voice uses the same AI Farm Advisor path as text chat:
  - assistant sessions
  - assistant messages
  - farm context
  - normal Gemini chat provider when configured
  - deterministic fallback when Gemini is unavailable or fails
- It does not use Gemini Live API.

## New Audio Voice Support

- `POST /api/v1/ai/chat/voice/audio` accepts multipart form data:
  - `user_id`
  - optional `session_id`
  - optional `farm_id`
  - optional `plot_id`
  - `voice_language`: `en`, `ar`, or `leb`
  - `audio`
- The endpoint transcribes uploaded audio, then sends the transcript into the existing AI Farm Advisor flow.
- Response includes:
  - `transcript`
  - `answer`
  - `session_id`
  - `message_id`
  - `voice_language`
  - `requires_image`
  - `suggested_actions`
  - existing assistant metadata such as `intent` and `context_used`

## Supported Languages

- `en`: English transcription hint and English answer style.
- `ar`: Arabic transcription hint and Modern Standard Arabic answer style.
- `leb`: Arabic transcription hint, with Lebanese Arabic response instructions preserved in the assistant prompt.

## What Uses Whisper

- `app/services/voice_service.py` wraps `ml_models/agri_ai_system/core/voice.py`.
- `VoiceAssistant.transcribe_audio_bytes()` writes the upload to a temporary file and calls `transcribe_audio_file()`.
- `transcribe_audio_file()` first tries `faster-whisper` using the `base` model on CPU.
- If Whisper fails, it tries `SpeechRecognition` with Google speech recognition.
- Lebanese input maps to Arabic transcription (`leb -> ar`) because Whisper does not use a separate Lebanese language code.

## What Uses Gemini

- Voice audio does not call Gemini directly.
- After transcription, the endpoint creates an `AssistantChatRequest` and calls `handle_assistant_chat_request()`.
- If `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` is configured, the existing normal Gemini chat model path generates the answer.
- If Gemini is missing, unavailable, or returns an empty/failing result, the existing deterministic fallback generates the answer.
- Gemini Live API is not used in this phase.

## Text-to-Speech Status

- Reusable TTS helpers exist:
  - `VoiceAssistant.synthesize_speech_bytes()`
  - `app.services.voice_service.synthesize_text_to_base64()`
  - `app.services.voice_service.synthesize_text_to_bytes()`
- Arabic TTS uses `edge-tts` voices.
- English TTS uses `edge-tts`, with `pyttsx3` fallback in some paths.
- The new audio endpoint does not generate audio responses yet because TTS depends on optional local/runtime packages and should not block chat replies.
- Treat response audio as Phase 4B.

## Reusable Existing Pieces

- `voice_language_to_transcription_hint()` for `en/ar/leb` transcription mapping.
- `transcribe_audio_bytes()` for uploaded audio transcription.
- `AssistantChatRequest` and `handle_assistant_chat_request()` for the unified Farm Advisor flow.
- Existing LLM provider abstraction and deterministic fallback.
- Existing assistant session/message persistence.
- Existing image diagnosis tool path remains unchanged.

## Missing Or Still Limited

- No real-time streaming voice conversation yet.
- No Gemini Live API integration yet.
- No guaranteed production TTS output yet.
- Whisper model availability depends on runtime packages and model download/cache state.
- The fallback Google speech recognition path may require network access.
- Audio format support depends on the installed speech libraries and codecs.

## Future Gemini Live API Plan

Gemini Live API should be added later as a separate real-time streaming path, likely WebSocket or WebRTC, for low-latency continuous audio interactions.

That future path should still route completed user turns into the same AI Farm Advisor session and context model, rather than creating a separate voice bot.
