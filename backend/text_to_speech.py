import json
import os
from typing import Iterable

import requests
from murf import Murf

from config import LANGUAGES


class TextToSpeechError(RuntimeError):
    pass


def _voice_map():
    raw = os.getenv("MURF_VOICE_IDS", "")
    if raw:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
    return {}


def _catalog_voice(locale: str, api_key: str, preferred_voice: str = ""):
    try:
        response = requests.get(
            "https://api.murf.ai/v1/speech/voices",
            params={"model": "falcon-2.1"},
            headers={"api-key": api_key, "Accept": "application/json"},
            timeout=15,
        )
    except requests.RequestException as exc:
        raise TextToSpeechError("Could not retrieve Murf's supported voice catalog.") from exc
    if not response.ok:
        raise TextToSpeechError(
            f"Murf voice catalog request failed with HTTP {response.status_code}."
        )
    try:
        catalog = response.json()
    except requests.JSONDecodeError as exc:
        raise TextToSpeechError("Murf returned an invalid voice catalog response.") from exc

    voices = catalog if isinstance(catalog, list) else catalog.get("voices", [])
    compatible = []
    for voice in voices:
        supported = voice.get("supportedLocales") or voice.get("supported_locales") or []
        if locale in supported:
            voice_id = voice.get("voiceId") or voice.get("voice_id")
            if voice_id:
                compatible.append((voice, voice_id))

    for voice, voice_id in compatible:
        if preferred_voice in {
            voice_id,
            voice.get("name"),
            voice.get("voiceName"),
        }:
            return voice_id
    return compatible[0][1] if compatible else None


def stream_speech(text: str, language: str) -> Iterable[bytes]:
    api_key = os.getenv("MURF_API_KEY")
    if not api_key or api_key.startswith("your_"):
        raise TextToSpeechError("Murf API key is missing.")
    if language not in LANGUAGES:
        raise TextToSpeechError("Unsupported language.")

    locale = LANGUAGES[language][1]
    voice_id = _catalog_voice(locale, api_key, _voice_map().get(language, ""))
    if not voice_id:
        raise TextToSpeechError(
            f"No compatible Murf Falcon 2.1 voice was found for {locale}. "
            "Set MURF_VOICE_IDS in backend/.env."
        )

    try:
        client = Murf(api_key=api_key)
        return client.text_to_speech.stream(
            text=text,
            voice_id=voice_id,
            model="falcon-2.1",
            locale=locale,
            format="MP3",
            channel_type="MONO",
            sample_rate=44100,
        )
    except Exception as exc:
        raise TextToSpeechError(f"Murf speech generation failed: {exc}") from exc
