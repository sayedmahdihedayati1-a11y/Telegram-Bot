"""
Message classifier.

Decides whether a message needs:
  - Web search (needs_web_search)
  - Image search (is_image_search_request)
  - Image generation (is_image_generate_request)
  - News (is_news_request)
  - Direct AI answer (default)
"""
import re

# ── Greeting patterns ─────────────────────────────────────────────────────────

GREETING_PATTERNS = [
    r"^(hi|hey|hello|howdy|sup|yo|hiya)[\s!?.]*$",
    r"^(good\s*(morning|evening|night|afternoon|day))[\s!?.]*$",
    r"^(سلام|درود|صبح\s*بخیر|شب\s*بخیر|عصر\s*بخیر|چطوری|حالت\s*چطوره?)[\s!?.؟]*$",
    r"^(مرحب[اً]?|أهلاً?|صباح\s*الخير|مساء\s*الخير|كيف\s*حالك?|كيفك?)[\s!?.؟]*$",
]

DIRECT_AI_KEYWORDS = {
    "how are you", "how r u", "what's up", "whats up", "what are you",
    "who are you", "what can you do", "tell me about yourself",
    "are you a bot", "are you ai", "are you human",
    "thank you", "thanks", "ok", "okay", "sure", "got it", "nice",
    "great", "awesome", "cool", "perfect", "sounds good", "bye", "goodbye",
    "tell me a joke", "say something", "make me laugh",
    "my name is", "i am", "i'm", "i feel", "i think", "i want",
    "what do you think", "can you help", "help me",
    "explain", "describe", "define", "what does", "what is the meaning",
    "translate", "how to say", "how do you say",
    "write a", "write me", "generate a poem", "create a poem", "tell me a story",
    "summarize", "make a list", "give me ideas",
    "solve", "calculate", "what is", "how many", "how much is",
    "convert", "formula", "equation",
    "ممنون", "خوبی", "چطوری", "کمک", "بگو", "توضیح", "تعریف",
    "چه کسی هستی", "چی هستی", "می‌تونی کمک", "برام بنویس",
    "ترجمه", "معنی", "مفهوم", "داستان", "شعر", "لطیفه",
    "محاسبه", "حل کن", "فرمول",
    "شكرا", "شكراً", "اشكرك", "كيف", "ما هو", "من أنت",
    "هل يمكنك", "ساعدني", "اكتب", "اشرح", "ترجم", "معنى",
    "قصيدة", "قصة", "نكتة", "احسب",
}

WEB_SEARCH_KEYWORDS = [
    "latest", "newest", "recent", "right now", "currently",
    "today's", "today news", "today price", "today rate",
    "this week", "this month", "this year", "2024", "2025", "2026",
    "آخرین", "جدیدترین", "امروز", "الآن", "اخبار",
    "أحدث", "الآن", "اليوم", "هذا الأسبوع",
    "price", "cost", "how much does", "قیمت", "سعر",
    "stock", "crypto", "bitcoin", "exchange rate", "نرخ", "سهام",
    "news", "breaking", "happening", "خبر", "أخبار",
    "update", "announcement", "release",
    "weather", "forecast", "temperature", "آب‌وهوا", "الطقس",
    "who is the current", "who won", "who is president", "election",
    "population of", "capital of", "located in", "headquarters",
    "version", "download", "official site", "release date",
    "نسخه", "دانلود", "إصدار",
    "how far", "distance from", "phone number", "address",
    "opening hours", "when does", "schedule", "timetable",
]

# ── Image detection ───────────────────────────────────────────────────────────
# Rule: image noun + action verb must BOTH be present.
# This prevents bare mentions of "عکس" or "image" from triggering.

_IMAGE_NOUNS = {
    # Persian
    "عکس", "تصویر", "تصاویر", "عکسی", "تصویری",
    # English
    "photo", "image", "picture", "pic", "artwork", "illustration",
    # Arabic
    "صورة", "صور",
}

_IMAGE_SEARCH_VERBS = {
    # Persian — send / find / show / bring
    "بفرست", "ارسال کن", "بده", "بیار", "بیارید",
    "پیدا کن", "پیدا کنید", "جستجو کن", "نشون بده", "نشان بده",
    "نشانم بده", "نشونم بده", "بفرستید",
    # English
    "show me", "send me", "find me", "get me",
    "show", "send", "find", "fetch", "look for", "search for",
    # Arabic
    "أرسل", "أرسلي", "أعطني", "أرني", "أحضر", "ابحث",
}

_IMAGE_GENERATE_VERBS = {
    # Persian — create / draw / design
    "بساز", "بسازید", "طراحی کن", "طراحی کنید",
    "ایجاد کن", "ایجاد کنید", "خلق کن", "درست کن",
    "رسم کن", "رسم کنید", "نقاشی کن", "بکش", "بکشید",
    # English
    "generate", "create", "make", "draw", "design",
    "paint", "produce", "render", "imagine",
    # Arabic
    "أنشئ", "اصنع", "ارسم", "ابتكر", "خلق", "أنشئ لي",
}


def _has_image_noun(text_lower: str) -> bool:
    return any(noun in text_lower for noun in _IMAGE_NOUNS)


def _has_search_verb(text_lower: str) -> bool:
    return any(verb in text_lower for verb in _IMAGE_SEARCH_VERBS)


def _has_generate_verb(text_lower: str) -> bool:
    return any(verb in text_lower for verb in _IMAGE_GENERATE_VERBS)


def is_image_search_request(text: str) -> bool:
    """
    فقط وقتی کاربر دنبال پیدا کردن عکس موجود است True شود.
    """

    tl = text.lower()

    search_words = [
        "پیدا کن",
        "بفرست",
        "ارسال کن",
        "نشون بده",
        "نشان بده",
        "show me",
        "send me",
        "find",
        "search"
    ]

    image_words = [
        "عکس",
        "تصویر",
        "photo",
        "image",
        "picture",
        "صورة"
    ]

    return (
        any(img in tl for img in image_words)
        and
        any(act in tl for act in search_words)
    )
    

def is_image_generate_request(text: str) -> bool:
    """
    Return True when the user wants an AI-generated image.
    """
    tl = text.lower()

    if _has_image_noun(tl) and _has_generate_verb(tl):
        return True

    standalone = [
        "generate an image",
        "generate a photo",
        "generate a picture",
        "create an image",
        "create a photo",
        "create a picture",
        "ai art",
        "ai image",
        "یک عکس بساز",
        "تصویر بساز",
        "عکس بساز",
        "أنشئ صورة",
        "اصنع صورة",
    ]

    if any(s in tl for s in standalone):
        return True

    visual_verbs = [
        "draw ",
        "paint ",
        "sketch ",
        "render ",
        "illustrate ",
    ]

    if any(tl.startswith(v) or f" {v}" in tl for v in visual_verbs):
        return True

    return False
    

def extract_image_subject(text: str) -> str:
    """
    Extract the subject/topic the user wants an image of.
    Strips trigger verbs and image nouns, returning the descriptive part.
    """
    result = text.strip()
    # Remove leading trigger phrases
    remove_phrases = [
        # Persian
        "یک عکس از", "یک تصویر از", "عکس از", "تصویر از",
        "یک عکس بساز از", "یک تصویر بساز از",
        "برام عکس بساز از", "برام تصویر بساز از",
        "یک عکس بفرست از", "یک تصویر بفرست از",
        "نشونم بده عکس از", "نشانم بده تصویر از",
        "یک عکس", "یک تصویر", "عکس", "تصویر",
        # English
        "generate an image of", "generate a photo of", "generate a picture of",
        "create an image of", "create a photo of", "create a picture of",
        "make an image of", "make a photo of", "make a picture of",
        "show me a photo of", "show me an image of", "show me a picture of",
        "send me a photo of", "send me an image of", "find a photo of",
        "photo of", "image of", "picture of",
        "show me", "send me", "find me",
        # Arabic
        "أنشئ صورة لـ", "أنشئ صورة من", "اصنع صورة لـ",
        "أرسل لي صورة من", "أرني صورة من",
        "صورة من", "صورة عن",
    ]
    tl = result.lower()
    for phrase in sorted(remove_phrases, key=len, reverse=True):
        if tl.startswith(phrase):
            result = result[len(phrase):].strip()
            tl = result.lower()
            break
        if phrase in tl:
            idx = tl.find(phrase)
            before = result[:idx].strip()
            after = result[idx + len(phrase):].strip()
            result = (after or before).strip()
            tl = result.lower()
            break

    # Remove trailing action verbs
    trailing_verbs = [
        "بساز", "بکش", "طراحی کن", "ایجاد کن", "بفرست", "پیدا کن",
        "بده", "نشان بده", "ارسال کن",
    ]
    for verb in trailing_verbs:
        if result.lower().endswith(verb):
            result = result[: -len(verb)].strip(" ،,.-")
            break

    return result or text.strip()


# ── News detection ────────────────────────────────────────────────────────────

NEWS_KEYWORDS = [
    # English
    "news", "headlines", "latest news", "breaking news",
    "current events", "what's happening", "whats happening",
    "top stories", "today's news",
    # Persian
    "اخبار", "خبر", "خبرها", "آخرین اخبار", "تیتر",
    "رویداد", "حوادث", "اتفاقات",
    # Arabic
    "أخبار", "أحداث", "عناوين", "آخر الأخبار", "نشرة الأخبار",
]

NEWS_TOPICS = {
    "tech": ["technology", "tech", "تکنولوژی", "فناوری", "تقنية", "هوش مصنوعی"],
    "sports": ["sport", "sports", "football", "soccer", "basketball", "ورزش", "فوتبال", "رياضة"],
    "science": ["science", "research", "علم", "علوم", "تحقیق", "بحث علمي"],
    "crypto": ["crypto", "bitcoin", "blockchain", "ارز دیجیتال", "بیت کوین", "عملة رقمية"],
    "politics": ["politics", "election", "government", "سیاست", "انتخابات", "دولت", "سياسة"],
    "world": ["world", "international", "global", "جهانی", "بین‌الملل", "عالمي"],
}

def is_news_request(text: str) -> bool:
    tl = text.lower()
    return any(kw in tl for kw in NEWS_KEYWORDS)


def extract_news_topic(text: str) -> str:
    tl = text.lower()

    for topic_key, keywords in NEWS_TOPICS.items():
        for kw in keywords:
            if kw in tl:
                topic_map = {
                    "tech": "technology news",
                    "sports": "sports news",
                    "science": "science news",
                    "crypto": "cryptocurrency news",
                    "politics": "politics news",
                    "world": "world news",
                }
                return topic_map[topic_key]

    return "latest news today"

# ── Web search classifier ─────────────────────────────────────────────────────

_GREETING_RES = [re.compile(p, re.IGNORECASE | re.UNICODE) for p in GREETING_PATTERNS]


def needs_web_search(text: str) -> bool:
    """
    Return True if the message would benefit from a live web search.
    News requests are handled separately and should not reach this function.
    """


    stripped = text.strip()
    if len(stripped) <= 8:
        return False
    for pattern in _GREETING_RES:
        if pattern.match(stripped):
            return False

    text_lower = stripped.lower()

    for kw in WEB_SEARCH_KEYWORDS:
        if kw in text_lower:
            return True

    for kw in DIRECT_AI_KEYWORDS:
        if kw in text_lower:
            return False

    if ("?" in stripped or "؟" in stripped) and len(stripped) > 30:
        return True

    return False
