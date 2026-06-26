"""Text-to-speech using OpenAI TTS API."""
import logging
import os

logger = logging.getLogger(__name__)

TTS_MODEL = "tts-1"
TTS_VOICE = "nova"          # Natural, multilingual-friendly voice
TTS_FORMAT = "opus"         # Telegram-compatible audio format
MAX_TTS_CHARS = 2000        # Prevent runaway costs / timeouts


async def text_to_speech(text: str) -> bytes | None:
    """
    Convert text to speech audio bytes (opus format).
    Returns raw bytes on success, None on failure.
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        logger.warning("OPENAI_API_KEY not set — TTS unavailable.")
        return None

    text = text.strip()
    if not text:
        return None

    # Trim very long texts gracefully
    if len(text) > MAX_TTS_CHARS:
        text = text[:MAX_TTS_CHARS] + "…"

    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=api_key)
        response = await client.audio.speech.create(
            model=TTS_MODEL,
            voice=TTS_VOICE,
            input=text,
            response_format=TTS_FORMAT,
        )
        audio_bytes = response.content
        return audio_bytes if audio_bytes else None
    except Exception as e:
        logger.error("TTS error: %s", e)
        return None
