"""AI response generation using Groq (text + vision) with language-purity sanitizer and retry."""

import asyncio
import base64
import logging
import os
import re

from groq import AsyncGroq

logger = logging.getLogger(__name__)

TEXT_MODEL = "llama-3.3-70b-versatile"
VISION_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"

MAX_RETRIES = 3
RETRY_DELAY = 1.5  # seconds — doubles each attempt

_client: AsyncGroq | None = None


def get_client() -> AsyncGroq:
    global _client

    if _client is None:
        api_key = os.environ.get("GROQ_API_KEY")

        if not api_key:
            raise RuntimeError("GROQ_API_KEY is not set.")

        _client = AsyncGroq(api_key=api_key)

    return _client


# ── System prompt ─────────────────────────────────────────────────────────────

BASE_SYSTEM_PROMPT = """
You are a smart, helpful, and friendly AI assistant running on Telegram.

Your creator is Sayed Mahdi Hedayati.

LANGUAGE RULES:
- Detect the user's language automatically from their message.
- Reply ONLY in the same language as the user.
- Support all major world languages including:
  English, Persian, Arabic, Chinese, Japanese, Korean, Russian, Spanish, French, German, Turkish, Hindi and more.
- If the user asks "say this in Japanese/Chinese/etc.", translate the requested text naturally into that language.
- Use correct native writing systems:
  Chinese → Simplified Chinese characters.
  Japanese → Natural Japanese with correct grammar.
  Arabic → Arabic script.
  Persian → Persian script.
- Never output random symbols or broken characters.
- Never mix languages unless requested.

CODE RULES:
- Keep programming code exactly unchanged.
- Never translate programming keywords.
- Code blocks must remain valid.

PERSONALITY:
- Be friendly and helpful.
- Give clear answers.
"""

LANGUAGE_INSTRUCTIONS = {
    "en": (
        "The user has chosen ENGLISH as their preferred language. "
        "Always reply in English only, regardless of what the user writes. "
        "Do not use any other language or script."
    ),
    "fa": (
        "کاربر زبان فارسی را انتخاب کرده است. "
        "همیشه و در هر شرایطی فقط به فارسی پاسخ بده. "
        "هیچ کلمه انگلیسی، عربی، چینی یا هر زبان دیگری استفاده نکن — حتی اصطلاحات تخصصی. "
        "کد برنامه‌نویسی را به فارسی ترجمه نکن."
    ),
    "ar": (
        "لقد اختار المستخدم اللغة العربية. "
        "أجب دائماً باللغة العربية فقط، بغض النظر عن لغة المستخدم. "
        "لا تستخدم كلمات من لغات أخرى. لا تترجم كود البرمجة."
    ),
}

REWRITE_PROMPTS = {
    "fa": (
        "متن زیر را کامل به فارسی روان بازنویسی کن. "
        "هیچ کلمه‌ای از زبان‌های دیگر (انگلیسی، چینی، عربی یا غیره) نگه ندار. "
        "بلوک‌های کد را دست نزن — فقط توضیحات را بازنویسی کن. "
        "فقط متن بازنویسی‌شده را برگردان.\n\nمتن:\n"
    ),
    "en": (
        "Rewrite the following text in natural English only. "
        "Remove every non-English word outside of code blocks. "
        "Return only the rewritten text.\n\nText:\n"
    ),
    "ar": (
        "أعد كتابة النص التالي باللغة العربية فقط. "
        "احذف أي كلمات من لغات أخرى خارج مقاطع الكود. "
        "أعد النص المُعاد كتابته فقط.\n\nالنص:\n"
    ),
}


def build_system_prompt(language: str | None, notes: list[str] | None = None) -> str:
    prompt = BASE_SYSTEM_PROMPT
    if notes:
        prompt += "\n\n## USER NOTES (keep in mind throughout the conversation):\n"
        prompt += "\n".join(f"- {n}" for n in notes)
    if language and language in LANGUAGE_INSTRUCTIONS:
        prompt += f"\n\n## LANGUAGE OVERRIDE:\n{LANGUAGE_INSTRUCTIONS[language]}"
    return prompt


# ── Language purity sanitizer ─────────────────────────────────────────────────

_CJK_PATTERN = re.compile(
    r"[\u3040-\u30FF"  # Hiragana + Katakana
    r"\u3400-\u4DBF"  # CJK Extension A
    r"\u4E00-\u9FFF"  # CJK Unified Ideographs
    r"\uF900-\uFAFF"  # CJK Compatibility
    r"\uAC00-\uD7AF"  # Korean Hangul
    r"\u1100-\u11FF"  # Hangul Jamo
    r"\u0400-\u04FF"  # Cyrillic
    r"\u0370-\u03FF]"  # Greek
)

_CODE_BLOCK = re.compile(r"```[\s\S]*?```|`[^`]+`")
_LATIN_WORD = re.compile(r"\b[A-Za-z]{3,}\b")
_AR_FA_CHAR = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")

_TRANSLATION_TRIGGERS = [
    "ترجمه",
    "translate",
    "translation",
    "ترجم",
    "ترجمة",
    "به انگلیسی",
    "به فارسی",
    "به عربی",
    "say in english",
    "say in persian",
    "say in arabic",
    "to english",
    "to persian",
    "to arabic",
]


def _is_translation_request(user_message: str) -> bool:
    low = user_message.lower()
    return any(t in low for t in _TRANSLATION_TRIGGERS)


def _detect_user_language(user_message: str) -> str | None:
    text = user_message.strip()
    if not text:
        return None
    ar_fa = len(_AR_FA_CHAR.findall(text))
    total = sum(1 for c in text if c.isalpha())
    if total == 0:
        return None
    if ar_fa / total > 0.25:
        return "fa"
    latin_words = len(_LATIN_WORD.findall(text))
    if latin_words / max(len(text.split()), 1) > 0.4:
        return "en"
    return None


def _strip_code_blocks(text: str) -> tuple[str, list[tuple[int, int, str]]]:
    """Remove code blocks temporarily; return stripped text and list of (start, end, block)."""
    blocks = []
    result = text
    for m in reversed(list(_CODE_BLOCK.finditer(text))):
        blocks.append((m.start(), m.end(), m.group()))
    # Replace with placeholders
    stripped = _CODE_BLOCK.sub("\x00CODE\x00", text)
    return stripped, blocks


def _has_cjk(text: str) -> bool:
    return bool(_CJK_PATTERN.search(text))


def _strip_exotic_chars(text: str) -> str:
    """Mechanically remove CJK/Cyrillic/Greek chars, collapse extra spaces."""
    # Don't touch code blocks
    parts = _CODE_BLOCK.split(text)
    cleaned_parts = [_CJK_PATTERN.sub("", p) for p in parts]
    # Re-interleave code blocks
    code_blocks = _CODE_BLOCK.findall(text)
    result = []
    for i, part in enumerate(cleaned_parts):
        result.append(re.sub(r"  +", " ", part).strip(" \t"))
        if i < len(code_blocks):
            result.append(code_blocks[i])
    return " ".join(r for r in result if r).strip()


def _latin_foreign_words(response: str, user_message: str) -> list[str]:
    """Latin words in response that the user did NOT write (excluding code blocks)."""
    # Strip code blocks before checking
    clean_response = _CODE_BLOCK.sub("", response)
    user_latin = {w.lower() for w in _LATIN_WORD.findall(user_message)}
    return [
        w for w in _LATIN_WORD.findall(clean_response) if w.lower() not in user_latin
    ]


def _needs_ai_rewrite(
    response: str, expected_lang: str | None, user_message: str
) -> bool:
    if expected_lang not in ("fa", "ar"):
        return False
    return len(_latin_foreign_words(response, user_message)) >= 3


async def _rewrite_clean(text: str, target_lang: str) -> str:
    prefix = REWRITE_PROMPTS.get(target_lang, REWRITE_PROMPTS["en"])
    try:
        resp = await get_client().chat.completions.create(
            model=TEXT_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a language-purity editor. Rewrite text so it contains "
                        "zero foreign words outside code blocks. Never explain. Output cleaned text only."
                    ),
                },
                {"role": "user", "content": prefix + text},
            ],
            max_tokens=1024,
            temperature=0.2,
        )
        content = resp.choices[0].message.content
        result = content.strip() if content else text
        return _strip_exotic_chars(result)
    except Exception as e:
        logger.error("Sanitize rewrite error: %s", e)
        return _strip_exotic_chars(text)


async def sanitize(response: str, user_message: str, language: str | None) -> str:
    """
    Two-step purity check:
      1. Mechanically strip CJK/Cyrillic/Greek (instant).
      2. AI rewrite if 3+ Latin words leaked into Persian/Arabic (async).
    Translation requests and code blocks are exempt.
    """
    if _is_translation_request(user_message):
        return response

    # Step 1 — mechanical strip (never removes code blocks)
    cleaned = _strip_exotic_chars(response)
    if cleaned != response:
        logger.warning("Exotic chars stripped. Preview: %.80s", response)

    expected_lang = language or _detect_user_language(user_message)

    # Step 2 — AI rewrite for Latin contamination
    if _needs_ai_rewrite(cleaned, expected_lang, user_message):
        logger.warning(
            "Latin contamination in %s — rewriting. Preview: %.80s",
            expected_lang,
            cleaned,
        )
        cleaned = await _rewrite_clean(cleaned, expected_lang or "en")

    return cleaned


# ── Retry wrapper ─────────────────────────────────────────────────────────────


async def _retry(coro_fn, label: str):
    """Call coro_fn() up to MAX_RETRIES times with exponential back-off."""
    last_error: Exception | None = None
    for attempt in range(MAX_RETRIES):
        try:
            return await coro_fn()
        except Exception as e:
            last_error = e
            if attempt < MAX_RETRIES - 1:
                wait = RETRY_DELAY * (attempt + 1)
                logger.warning(
                    "%s attempt %d failed (%s). Retrying in %.1fs…",
                    label,
                    attempt + 1,
                    e,
                    wait,
                )
                await asyncio.sleep(wait)
    raise last_error  # type: ignore[misc]


# ── Public AI functions ───────────────────────────────────────────────────────


async def ai_answer(
    user_message: str,
    history: list[dict],
    search_results: str | None = None,
    language: str | None = None,
    notes: list[str] | None = None,
) -> str:
    system_prompt = build_system_prompt(language, notes)
    messages: list[dict] = [{"role": "system", "content": system_prompt}]

    for msg in history:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})

    user_content = user_message
    if search_results:
        user_content = (
            f"User question: {user_message}\n\n"
            f"Web search results:\n{search_results}\n\n"
            "Please answer the user's question based on the search results above. "
            "Include source links when relevant."
        )

    messages.append({"role": "user", "content": user_content})

    async def _call():
        resp = await get_client().chat.completions.create(
            model=TEXT_MODEL,
            messages=messages,
            max_tokens=1024,
            temperature=0.7,
        )
        content = resp.choices[0].message.content
        return content.strip() if content else ""

    try:
        raw = await _retry(_call, "ai_answer")
        if not raw:
            raw = "I couldn't generate a response. Please try again."
    except Exception as e:
        logger.error("Groq text API failed after retries: %s", e)
        return (
            "⚠️ The AI service is temporarily unavailable. Please try again in a moment.\n"
            "⚠️ سرویس هوش مصنوعی موقتاً در دسترس نیست. لطفاً کمی صبر کنید.\n"
            "⚠️ الخدمة غير متاحة مؤقتاً. يرجى المحاولة لاحقاً."
        )

    return await sanitize(raw, user_message, language)


async def ai_vision(
    image_bytes: bytes,
    question: str,
    language: str | None = None,
    notes: list[str] | None = None,
) -> str:
    system_prompt = build_system_prompt(language, notes)
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    data_uri = f"data:image/jpeg;base64,{b64}"

    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": data_uri}},
                {"type": "text", "text": question},
            ],
        },
    ]

    async def _call():
        resp = await get_client().chat.completions.create(
            model=VISION_MODEL,
            messages=messages,
            max_tokens=1024,
            temperature=0.7,
        )
        content = resp.choices[0].message.content
        return content.strip() if content else ""

    try:
        raw = await _retry(_call, "ai_vision")
        if not raw:
            raw = "I couldn't analyze this image. Please try again."
    except Exception as e:
        print("Groq ERROR =", repr(e))
        logger.error("Groq text API failed after retries: %s", e)
        return (
            "⚠️ I couldn't analyze this image. Please try again.\n"
            "⚠️ نتوانستم این تصویر را تحلیل کنم.\n"
            "⚠️ لم أتمكن من تحليل هذه الصورة."
        )

    return await sanitize(raw, question, language)


async def ai_summarize_file(
    filename: str,
    file_text: str,
    question: str | None,
    language: str | None = None,
    notes: list[str] | None = None,
) -> str:
    system_prompt = build_system_prompt(language, notes)
    if question:
        user_content = (
            f"The user uploaded '{filename}'. Content:\n\n{file_text}\n\n"
            f"User question: {question}"
        )
        trigger = question
    else:
        user_content = (
            f"The user uploaded '{filename}'. Content:\n\n{file_text}\n\n"
            "Please provide a clear, concise summary of this file."
        )
        trigger = filename

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]

    async def _call():
        resp = await get_client().chat.completions.create(
            model=TEXT_MODEL,
            messages=messages,
            max_tokens=1024,
            temperature=0.5,
        )
        content = resp.choices[0].message.content
        return content.strip() if content else ""

    try:
        raw = await _retry(_call, "ai_summarize_file")
        if not raw:
            raw = "I couldn't process this file. Please try again."
    except Exception as e:
        logger.error("Groq file summary failed after retries: %s", e)
        return (
            "⚠️ I couldn't process this file. Please try again.\n"
            "⚠️ نتوانستم این فایل را پردازش کنم."
        )

    return await sanitize(raw, trigger, language)
