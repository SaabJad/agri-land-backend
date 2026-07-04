from __future__ import annotations

import asyncio
import os
import re
import tempfile
from pathlib import Path
from typing import Optional, Tuple


_whisper_model = None  # process-wide cache: loaded once, reused by every request


def _get_whisper_model():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel

        # "tiny" is the Railway-safe default: "base" reliably crashed the container on the
        # free/starter plan (502 on first load, memory pressure from torch + ultralytics +
        # scikit-learn all resident). Locally or on a plan with more RAM, set
        # WHISPER_MODEL_SIZE=base (or "small") in .env for much better Arabic accuracy.
        model_size = os.environ.get("WHISPER_MODEL_SIZE", "tiny")
        _whisper_model = WhisperModel(model_size, device="cpu", compute_type="int8")
    return _whisper_model


class VoiceAssistant:
    def __init__(self):
        self.tts_engine = None

        try:
            import pyttsx3

            self.tts_engine = pyttsx3.init()
            self.tts_engine.setProperty("rate", 155)
        except Exception as exc:
            print(f"[VOICE WARNING] pyttsx3 could not be initialized: {exc}")

    def _contains_arabic(self, text: str) -> bool:
        return any("\u0600" <= ch <= "\u06FF" for ch in text)

    def _normalize_language_hint(self, language_hint: Optional[str]) -> str:
        if not language_hint:
            return "auto"

        lowered = language_hint.strip().lower()
        if lowered in {"ar", "arabic"}:
            return "arabic"
        if lowered in {"en", "english"}:
            return "english"
        return "auto"

    async def _create_tts_audio(self, text: str, audio_path: str, voice: str) -> None:
        import edge_tts

        communicate = edge_tts.Communicate(text=text, voice=voice)
        await communicate.save(audio_path)

    def _play_audio(self, audio_path: str) -> None:
        try:
            from playsound import playsound

            playsound(audio_path)
        except Exception as exc:
            print(f"[VOICE ERROR] Audio playback failed: {exc}")
            print("[VOICE WARNING] Install playsound: pip install playsound==1.2.2")

    def _speak_arabic(self, text: str) -> None:
        self._speak_with_edge_tts(text=text, voice="ar-EG-SalmaNeural")

    def _speak_english(self, text: str) -> None:
        if self.tts_engine is None:
            print("[VOICE WARNING] English TTS engine not available.")
            return

        try:
            self.tts_engine.say(text)
            self.tts_engine.runAndWait()
        except Exception as exc:
            print(f"[VOICE ERROR] English voice failed: {exc}")

    def _speak_with_edge_tts(self, text: str, voice: str) -> None:
        temp_path = None

        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as temp_audio:
                temp_path = temp_audio.name

            loop = asyncio.new_event_loop()
            try:
                loop.run_until_complete(self._create_tts_audio(text, temp_path, voice))
            finally:
                loop.close()
            self._play_audio(temp_path)
        except Exception as exc:
            print(f"[VOICE ERROR] edge-tts playback failed: {exc}")
            print("[VOICE WARNING] Install edge-tts: pip install edge-tts")
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    pass

    def speak(self, text: str) -> None:
        print(f"[VOICE] Speaking: {text}")

        if self._contains_arabic(text):
            self._speak_arabic(text)
        else:
            self._speak_english(text)

    def transcribe_audio_file(self, audio_path: str, language_hint: Optional[str] = None) -> str:
        if not audio_path or not os.path.exists(audio_path):
            print("[VOICE ERROR] Audio file does not exist.")
            return ""

        normalized_hint = self._normalize_language_hint(language_hint)
        whisper_language = None
        google_language = "en-US"

        if normalized_hint == "arabic":
            whisper_language = "ar"
            google_language = "ar-LB"
        elif normalized_hint == "english":
            whisper_language = "en"
            google_language = "en-US"

        try:
            model = _get_whisper_model()
            segments, _ = model.transcribe(
                audio_path,
                beam_size=5,
                language=whisper_language,
            )

            text = " ".join(segment.text.strip() for segment in segments).strip()
            print(f"[Transcribed audio]: {text}")
            return text
        except Exception as exc:
            print(f"[VOICE WARNING] Whisper failed: {exc}")

        try:
            import speech_recognition as sr

            recognizer = sr.Recognizer()

            with sr.AudioFile(audio_path) as source:
                audio = recognizer.record(source)

            try:
                text = recognizer.recognize_google(audio, language=google_language)
                print(f"[Google transcript]: {text}")
                return text
            except Exception:
                fallback_language = "en-US" if google_language != "en-US" else "ar-LB"
                text = recognizer.recognize_google(audio, language=fallback_language)
                print(f"[Google fallback]: {text}")
                return text
        except Exception as exc:
            print(f"[VOICE ERROR] Speech recognition failed: {exc}")
            return ""

    def transcribe_audio_bytes(
        self,
        audio_bytes: bytes,
        filename: str = "audio.wav",
        language_hint: Optional[str] = None,
    ) -> str:
        suffix = Path(filename).suffix or ".wav"
        temp_path = None

        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_audio:
                temp_audio.write(audio_bytes)
                temp_path = temp_audio.name

            return self.transcribe_audio_file(temp_path, language_hint=language_hint)
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    pass

    def _clean_for_tts(self, text: str, use_arabic: bool) -> str:
        # Strip option-hint parentheticals that appear at the end of questions, e.g.
        # "(yes/no/unknown)" or "(نعم/لا/غير معروف)" — TTS reads them literally as
        # "open paren yes slash no slash unknown close paren" which sounds terrible.
        cleaned = re.sub(r"\s*\([^)]*\)\s*", " ", text).strip()
        # Replace "/" with the spoken word for the language (TTS reads "/" as "slash").
        cleaned = cleaned.replace("/", " أو " if use_arabic else " or ")
        return cleaned.strip()

    def synthesize_speech_bytes(
        self,
        text: str,
        language_hint: Optional[str] = None,
    ) -> Tuple[bytes, str, str]:
        normalized_hint = self._normalize_language_hint(language_hint)
        use_arabic = normalized_hint == "arabic" or (
            normalized_hint == "auto" and self._contains_arabic(text)
        )

        text = self._clean_for_tts(text, use_arabic)

        temp_path = None
        mime_type = "audio/mpeg"
        filename = "reply_ar.mp3" if use_arabic else "reply_en.mp3"
        voice = "ar-EG-SalmaNeural" if use_arabic else "en-US-JennyNeural"

        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as temp_audio:
                temp_path = temp_audio.name

            try:
                # asyncio.run() creates a new event loop in the current thread.
                # This is called from a thread-pool executor (via run_in_executor),
                # so the thread has no running loop — asyncio.run() is safe here.
                # Using a new loop explicitly avoids the "loop already running" error
                # that would occur if this were mistakenly called from an async context.
                loop = asyncio.new_event_loop()
                try:
                    loop.run_until_complete(self._create_tts_audio(text, temp_path, voice))
                finally:
                    loop.close()
            except Exception:
                if use_arabic or self.tts_engine is None:
                    raise
                self.tts_engine.save_to_file(text, temp_path)
                self.tts_engine.runAndWait()

            with open(temp_path, "rb") as audio_file:
                return audio_file.read(), mime_type, filename
        except Exception as exc:
            raise RuntimeError(f"Speech synthesis failed: {exc}") from exc
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    pass

    def record_microphone(self, output_path: str, duration_seconds: int = 5) -> None:
        try:
            import sounddevice as sd
            from scipy.io.wavfile import write

            sample_rate = 16000

            print(f"[VOICE] Recording for {duration_seconds} seconds...")
            recording = sd.rec(
                int(duration_seconds * sample_rate),
                samplerate=sample_rate,
                channels=1,
                dtype="int16",
            )
            sd.wait()

            write(output_path, sample_rate, recording)
            print(f"[VOICE] Saved recording to: {output_path}")
        except Exception as exc:
            print(f"[VOICE ERROR] Microphone recording failed: {exc}")

    def list_available_voices(self) -> None:
        print("Arabic voice: edge-tts (ar-EG-SalmaNeural)")
        print("English voice: pyttsx3 or edge-tts (en-US-JennyNeural)")

        if self.tts_engine:
            try:
                voices = self.tts_engine.getProperty("voices")
                print("\n=== PYTTSX3 VOICES ===")
                for voice in voices:
                    print(voice.name)
            except Exception:
                pass


if __name__ == "__main__":
    assistant = VoiceAssistant()
    assistant.speak("Hello, this is an English test.")
    assistant.speak("مرحبا، كيفك اليوم؟ هيدا اختبار للصوت اللبناني.")
