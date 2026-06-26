"""Voice transcription using Groq Whisper."""
import io
import logging
import os
from groq import AsyncGroq

logger = logging.getLogger(__name__)

WHISPER_MODEL = "whisper-large-v3-turbo"


async def transcribe_voice(audio_bytes: bytes, filename: str = "voice.ogg") -> str | None:
    """
    Transcribe voice/audio bytes to text using Groq Whisper.
    Returns the transcribed text, or None on failure.
    """
    try:
        api_key = os.environ.get("GROQ_API_KEY")
        client = AsyncGroq(api_key=api_key)
        transcription = await client.audio.transcriptions.create(
            file=(filename, io.BytesIO(audio_bytes)),
            model=WHISPER_MODEL,
            response_format="text",
        )
        if isinstance(transcription, str):
            return transcription.strip() or None
        # Some SDK versions return an object
        text = getattr(transcription, "text", None) or str(transcription)
        return text.strip() or None
    except Exception as e:
        logger.error("Voice transcription error: %s", e)
        return None
