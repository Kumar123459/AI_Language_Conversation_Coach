import os

import assemblyai as aai

from config import LANGUAGES


class TranscriptionError(RuntimeError):
    pass


def transcribe_audio(file_storage, language: str):
    api_key = os.getenv("ASSEMBLYAI_API_KEY")
    if not api_key or api_key.startswith("your_"):
        raise TranscriptionError("AssemblyAI API key is missing.")
    if language not in LANGUAGES:
        raise TranscriptionError("Unsupported language.")

    aai.settings.api_key = api_key
    language_code = LANGUAGES[language][0]

    try:
        transcript = aai.Transcriber().transcribe(
            file_storage,
            config=aai.TranscriptionConfig(language_code=language_code),
        )
    except Exception as exc:
        raise TranscriptionError(f"AssemblyAI transcription failed: {exc}") from exc

    if transcript.status == aai.TranscriptStatus.error:
        raise TranscriptionError(transcript.error or "AssemblyAI could not transcribe the recording.")
    if not transcript.text or not transcript.text.strip():
        raise TranscriptionError("No speech was detected. Please try recording again.")
    return transcript.text.strip()
