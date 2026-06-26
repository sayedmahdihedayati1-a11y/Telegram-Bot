"""Main Telegram bot — full-featured AI assistant."""

import io
import logging
import os
from ai import ai_answer, ai_vision, ai_summarize_file
import memory_manager

smart_memory = memory_manager.smart_memory

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import admin as stats_db
from ai import ai_answer, ai_vision, ai_summarize_file
from classifier import (
    needs_web_search,
    is_image_search_request,
    is_image_generate_request,
    is_news_request,
    extract_image_subject,
    extract_news_topic,
)
from files import extract_text, is_supported
from imagine import generate_image
from memory import (
    SUPPORTED_LANGUAGES,
    add_note,
    append_messages,
    clear_history,
    clear_language,
    clear_notes,
    get_language,
    get_voice_mode,
    load_history,
    load_notes,
    set_language,
    set_voice_mode,
)
from search import image_search, web_search
from tts import text_to_speech
from voice import transcribe_voice

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# File size limit: 20 MB (Telegram's bot API cap)
MAX_FILE_BYTES = 20 * 1024 * 1024

# ── Static messages ───────────────────────────────────────────────────────────

CREATOR_RESPONSE = (
    "🤖 I was created by Sayed Mahdi Hedayati.\n"
    "سازنده من سید مهدی هدایتی است.\n"
    "تم إنشائي بواسطة سيد مهدي هدايتي."
)

CREATOR_TRIGGERS = [
    "who created you",
    "who made you",
    "who built you",
    "who is your creator",
    "who developed you",
    "who are you made by",
    "چه کسی تو را ساخت",
    "سازنده تو کیست",
    "کی تو رو ساخت",
    "تو رو کی ساخته",
    "چه کسی ساختت",
    "کی ساختتت",
    "سازنده‌ات کیه",
    "سازنده‌ات کیست",
    "من صنعك",
    "من طورك",
    "من أنشأك",
    "من صممك",
    "من بناك",
]

WELCOME_MESSAGE = """\
👋 *Welcome! / سلام! / مرحباً!*

━━━━━━━━━━━━━━━━━━
🇬🇧 *English*
I am your AI assistant. Here is what I can do:
• 🧠 Chat & answer questions with AI
• 🔍 Search the internet for current information
• 🖼 Find images on the web for you
• 🎨 Generate AI images (DALL-E)
• 📷 Analyse photos you send me
• 🎙 Transcribe voice messages & reply
• 🔊 Reply with a voice message (/voice)
• 📄 Read & summarise PDF, Word, TXT files
• 📰 Get the latest news (/news)
• 🌍 Supports Persian, English & Arabic
• 🧵 Remembers your conversation history
• 💾 Save personal notes (/remember)

Type /help for all commands.

━━━━━━━━━━━━━━━━━━
🇮🇷 *فارسی*
من دستیار هوش مصنوعی شما هستم. قابلیت‌های من:
• 🧠 گفتگو و پاسخ به سوالات با هوش مصنوعی
• 🔍 جستجو در اینترنت برای اطلاعات جدید
• 🖼 پیدا کردن تصاویر از وب
• 🎨 ساخت تصویر با هوش مصنوعی (DALL-E)
• 📷 تحلیل و توصیف عکس‌های ارسالی
• 🎙 رونویسی پیام‌های صوتی و پاسخ به آن‌ها
• 🔊 پاسخ با پیام صوتی (/voice)
• 📄 خواندن و خلاصه‌سازی فایل‌های PDF، Word، TXT
• 📰 دریافت آخرین اخبار (/news)
• 🌍 پشتیبانی از فارسی، انگلیسی و عربی
• 🧵 حفظ تاریخچه مکالمات
• 💾 ذخیره یادداشت‌های شخصی (/remember)

برای مشاهده همه دستورات /help را بزنید.

━━━━━━━━━━━━━━━━━━
🇸🇦 *العربية*
أنا مساعدك الذكي. إليك ما يمكنني فعله:
• 🧠 المحادثة والإجابة على الأسئلة بالذكاء الاصطناعي
• 🔍 البحث في الإنترنت عن معلومات حديثة
• 🖼 إيجاد الصور من الويب
• 🎨 إنشاء صور بالذكاء الاصطناعي (DALL-E)
• 📷 تحليل ووصف الصور المُرسلة
• 🎙 نسخ الرسائل الصوتية والرد عليها
• 🔊 الرد برسالة صوتية (/voice)
• 📄 قراءة وتلخيص ملفات PDF وWord وTXT
• 📰 الحصول على آخر الأخبار (/news)
• 🌍 دعم الفارسية والإنجليزية والعربية
• 🧵 تذكر سجل المحادثات
• 💾 حفظ ملاحظات شخصية (/remember)

اكتب /help لعرض جميع الأوامر.\
"""

HELP_MESSAGE = """\
📖 *Help / راهنما / مساعدة*

━━━━━━━━━━━━━━━━━━
🇬🇧 *English Commands*
• *Text* — ask anything; I'll search + answer with AI
• *Photo* — send a photo; I'll describe/analyse it
• *Voice* — send a voice note; I'll transcribe & reply
• *File* — send PDF/Word/TXT; I'll summarise or answer questions

*Commands:*
/start — welcome message
/help — this help message
/clear — clear conversation history
/remember [fact] — save a fact for me to remember
/language — set your preferred reply language
/voice — toggle voice-reply mode on/off
/news [topic] — get latest news (tech/sport/science/crypto…)
/imagine [description] — generate an AI image

*Image search:* "find a photo of a sunset" / "send me an image of mountains"
*Image generate:* "generate an image of a futuristic robot"
*Groups:* mention @botname or reply to my messages

━━━━━━━━━━━━━━━━━━
🇮🇷 *دستورات فارسی*
• *متن* — هر سوالی بپرسید؛ جستجو و پاسخ با هوش مصنوعی
• *عکس* — تصویر بفرستید؛ توصیف یا تحلیل می‌کنم
• *صوتی* — پیام صوتی بفرستید؛ رونویسی و پاسخ می‌دهم
• *فایل* — PDF/Word/TXT بفرستید؛ خلاصه یا پاسخ به سوال

*دستورات:*
/start — پیام خوش‌آمدگویی
/help — این راهنما
/clear — پاک کردن تاریخچه مکالمه
/remember [متن] — ذخیره یادداشت برای حافظه من
/language — انتخاب زبان پاسخ‌گویی
/voice — روشن/خاموش کردن پاسخ صوتی
/news [موضوع] — دریافت آخرین اخبار
/imagine [توضیح] — ساخت تصویر با هوش مصنوعی

*جستجوی تصویر:* «یک عکس از غروب آفتاب پیدا کن»
*ساخت تصویر:* «یک عکس از یک ربات آینده بساز»
*گروه‌ها:* @بات را منشن کنید یا به پیامم ریپلای دهید

━━━━━━━━━━━━━━━━━━
🇸🇦 *أوامر العربية*
• *نص* — اسأل أي شيء؛ أبحث وأجيب بالذكاء الاصطناعي
• *صورة* — أرسل صورة؛ سأصفها أو أحللها
• *صوتي* — أرسل رسالة صوتية؛ سأنسخها وأرد
• *ملف* — أرسل PDF/Word/TXT؛ سألخصه أو أجيب على أسئلتك

*الأوامر:*
/start — رسالة الترحيب
/help — هذه المساعدة
/clear — مسح سجل المحادثة
/remember [نص] — احفظ معلومة لأتذكرها
/language — اختيار لغة الرد
/voice — تفعيل/إيقاف الرد الصوتي
/news [موضوع] — آخر الأخبار
/imagine [وصف] — إنشاء صورة بالذكاء الاصطناعي

*بحث عن صورة:* "أرني صورة غروب الشمس"
*إنشاء صورة:* "أنشئ صورة لروبوت مستقبلي"
*المجموعات:* اذكرني @botname أو رد على رسائلي\
"""


# ── Group helpers ─────────────────────────────────────────────────────────────

GROUP_TYPES = {"group", "supergroup"}


def in_group(update: Update) -> bool:
    return update.effective_chat.type in GROUP_TYPES


async def bot_is_mentioned(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    msg = update.message
    if not msg:
        return False
    if msg.reply_to_message and msg.reply_to_message.from_user.id == context.bot.id:
        return True
    bot_username = (await context.bot.get_me()).username
    text = msg.text or msg.caption or ""
    return f"@{bot_username}" in text


def strip_mention(text: str, bot_username: str) -> str:
    return text.replace(f"@{bot_username}", "").strip()


# Admin helpers are in admin.py — imported via stats_db alias.


# ── File download ─────────────────────────────────────────────────────────────


async def _download_bytes(
    update: Update, file_id: str, file_size: int | None = None
) -> bytes | None:
    if file_size and file_size > MAX_FILE_BYTES:
        await update.message.reply_text(
            "⚠️ This file is too large (max 20 MB).\n"
            "⚠️ این فایل خیلی بزرگ است (حداکثر ۲۰ مگابایت).\n"
            "⚠️ الملف كبير جداً (الحد الأقصى 20 ميغابايت)."
        )
        return None
    try:
        file = await update.effective_message.get_bot().get_file(file_id)
        bio = await file.download_as_bytearray()
        return bytes(bio)
    except Exception as e:
        logger.error("File download error: %s", e)
        return None


# ── Core text processor ───────────────────────────────────────────────────────


async def _process_text(update: Update, user_id: int, user_text: str) -> None:
    """Classify → (search) → AI → save → reply (text or voice)."""

    language = get_language(user_id)
    notes = load_notes(user_id)

    history = await smart_memory(user_id, ai_answer)

    status_msg = await update.message.reply_text("🧠 در حال فکر کردن...")

    search_results = None

    if needs_web_search(user_text):
        try:
            search_results = await web_search(user_text)
        except Exception as e:
            logger.warning("Web search failed, continuing without: %s", e)

    answer = await ai_answer(
        user_message=user_text,
        history=history,
        search_results=search_results,
        language=language,
        notes=notes or None,
    )

    append_messages(user_id, ("user", user_text), ("assistant", answer))
    stats_db.increment("total_messages")

    if get_voice_mode(user_id):
        audio = await text_to_speech(answer)

        if audio:
            stats_db.increment("tts_requests")
            await status_msg.delete()

            await update.message.reply_voice(voice=io.BytesIO(audio))
            return

    await status_msg.delete()
    await update.message.reply_text(answer)


# ── Command handlers ──────────────────────────────────────────────────────────


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    stats_db.register_user(user_id)
    await update.message.reply_text(WELCOME_MESSAGE, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_MESSAGE, parse_mode="Markdown")


async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    clear_history(user_id)
    await update.message.reply_text(
        "✅ Conversation history cleared.\nتاریخچه مکالمه پاک شد.\nتم مسح سجل المحادثة."
    )


async def remember_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    note = " ".join(context.args).strip() if context.args else ""
    if not note:
        await update.message.reply_text(
            "Usage: /remember [something to remember]\n"
            "مثال: /remember اسمم علی است\n"
            "مثال: /remember أنا أفضل الردود باللغة العربية"
        )
        return
    add_note(user_id, note)
    await update.message.reply_text(f"✅ Noted! / یادداشت شد!\n{note}")


async def language_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    current = get_language(user_id)
    current_label = (
        SUPPORTED_LANGUAGES.get(current, "Auto-detect 🌍")
        if current
        else "Auto-detect 🌍"
    )

    keyboard = [
        [
            InlineKeyboardButton("English 🇬🇧", callback_data="lang_en"),
            InlineKeyboardButton("فارسی 🇮🇷", callback_data="lang_fa"),
            InlineKeyboardButton("العربية 🇸🇦", callback_data="lang_ar"),
        ],
        [
            InlineKeyboardButton("Deutsch 🇩🇪", callback_data="lang_de"),
            InlineKeyboardButton("Français 🇫🇷", callback_data="lang_fr"),
            InlineKeyboardButton("Español 🇪🇸", callback_data="lang_es"),
        ],
        [
            InlineKeyboardButton("Türkçe 🇹🇷", callback_data="lang_tr"),
            InlineKeyboardButton("Русский 🇷🇺", callback_data="lang_ru"),
            InlineKeyboardButton("中文 🇨🇳", callback_data="lang_zh"),
        ],
        [
            InlineKeyboardButton("Auto-detect 🌍", callback_data="lang_auto"),
        ],
    ]
    await update.message.reply_text(
        f"🌍 Choose your preferred reply language.\n"
        f"زبان پاسخ‌گویی مورد نظر خود را انتخاب کنید.\n"
        f"اختر لغة الرد المفضلة لديك.\n\n"
        f"Current / فعلی / الحالية: *{current_label}*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )


async def language_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data
    if not data.startswith("lang_"):
        return
    lang_code = data[5:]
    if lang_code == "auto":
        clear_language(user_id)
        label = "Auto-detect 🌍"
    else:
        set_language(user_id, lang_code)
        label = SUPPORTED_LANGUAGES[lang_code]
    await query.edit_message_text(
        f"✅ Language set to: *{label}*\n"
        f"زبان تنظیم شد: *{label}*\n"
        f"تم تعيين اللغة: *{label}*",
        parse_mode="Markdown",
    )


async def voice_toggle_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Toggle voice-reply mode for the user."""
    user_id = update.effective_user.id
    groq_key = os.environ.get("GROQ_API_KEY")
    if not groq_key:
        await update.message.reply_text(
            "⚠️ Voice reply requires an OpenAI API key which is not configured.\n"
            "⚠️ پاسخ صوتی نیاز به کلید OpenAI دارد که تنظیم نشده است."
        )
        return

    current = get_voice_mode(user_id)
    new_state = not current
    set_voice_mode(user_id, new_state)

    if new_state:
        await update.message.reply_text(
            "🔊 Voice reply *ON* — I will now answer with voice messages.\n"
            "🔊 پاسخ صوتی *روشن* — از این به بعد با پیام صوتی پاسخ می‌دهم.\n"
            "🔊 الرد الصوتي *مفعّل* — سأرد برسائل صوتية من الآن.",
            parse_mode="Markdown",
        )
    else:
        await update.message.reply_text(
            "🔇 Voice reply *OFF* — back to text replies.\n"
            "🔇 پاسخ صوتی *خاموش* — برگشتم به پاسخ متنی.\n"
            "🔇 الرد الصوتي *معطّل* — عدت إلى الردود النصية.",
            parse_mode="Markdown",
        )


async def imagine_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/imagine [prompt] — generate an AI image."""
    user_id = update.effective_user.id
    prompt = " ".join(context.args).strip() if context.args else ""
    if not prompt:
        await update.message.reply_text(
            "Usage: /imagine [description]\n"
            "Example: /imagine a futuristic city at sunset\n"
            "مثال: /imagine یک شهر آینده‌نگرانه در غروب آفتاب\n"
            "مثال: /imagine مدينة مستقبلية عند غروب الشمس"
        )
        return
    await update.message.reply_chat_action("upload_photo")
    await _send_generated_image(update, prompt)
    stats_db.increment("images_generated")


async def news_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/news [topic] — fetch and summarise latest news."""
    user_id = update.effective_user.id
    topic = " ".join(context.args).strip() if context.args else ""
    if not topic:
        topic = "latest news today"
    else:
        topic = topic + " news"

    await update.message.reply_chat_action("typing")
    await _send_news(update, user_id, topic)
    stats_db.increment("news_requests")


async def setadmin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/setadmin — claim or transfer admin access."""
    user_id = update.effective_user.id
    username = update.effective_user.username or update.effective_user.first_name

    # Case 1: no admin configured yet → first caller wins
    if not stats_db.admin_configured():
        stats_db.set_admin_id(user_id)
        logger.info("Admin claimed by %s (user_id=%d)", username, user_id)
        await update.message.reply_text(
            f"✅ *Admin access granted!*\n\n"
            f"Your Telegram user ID `{user_id}` has been registered as the bot owner.\n"
            f"You can now use `/stats` to view the dashboard.\n\n"
            f"To make this permanent, add `ADMIN_USER_ID = {user_id}` to your Replit Secrets.",
            parse_mode="Markdown",
        )
        return

    # Case 2: admin already configured — only current admin may reassign
    if not stats_db.is_admin(user_id):
        await update.message.reply_text(
            "⛔ Admin is already configured. Only the current admin can reassign it."
        )
        return

    # Case 3: current admin ran /setadmin → show their own ID (useful reminder)
    await update.message.reply_text(
        f"ℹ️ You are already the admin (user ID: `{user_id}`).\n"
        f"To transfer admin to another user, they must send `/setadmin` after you remove\n"
        f"the current admin config (`admin_config.json`).",
        parse_mode="Markdown",
    )


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/stats — admin-only bot usage dashboard."""
    user_id = update.effective_user.id

    if not stats_db.admin_configured():
        await update.message.reply_text(
            "⚠️ No admin is configured yet.\n"
            "Send /setadmin to claim admin access, then use /stats."
        )
        return

    if not stats_db.is_admin(user_id):
        await update.message.reply_text(
            "⛔ This command is only available to the bot owner."
        )
        return

    s = stats_db.get_stats()
    text = (
        "📊 *Bot Statistics*\n\n"
        f"👥 Total users: `{s.get('total_users', 0)}`\n"
        f"💬 Total messages: `{s.get('total_messages', 0)}`\n"
        f"📄 Files processed: `{s.get('files_processed', 0)}`\n"
        f"🎙 Voice messages: `{s.get('voices_processed', 0)}`\n"
        f"🖼 Image searches: `{s.get('image_requests', 0)}`\n"
        f"🎨 Images generated: `{s.get('images_generated', 0)}`\n"
        f"📰 News requests: `{s.get('news_requests', 0)}`\n"
        f"🔊 TTS requests: `{s.get('tts_requests', 0)}`\n"
        f"❌ Errors logged: `{s.get('errors', 0)}`\n"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# ── Message handlers ──────────────────────────────────────────────────────────


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if in_group(update) and not await bot_is_mentioned(update, context):
        return

    user_id = update.effective_user.id
    raw_text = (update.message.text or "").strip()

    print("USER MESSAGE:", raw_text)

    stats_db.register_user(user_id)

    # Strip @mention in groups
    if in_group(update):
        me = await context.bot.get_me()
        raw_text = strip_mention(raw_text, me.username)

    if not raw_text:
        return

    # Creator question
    if any(t in raw_text.lower() for t in CREATOR_TRIGGERS):
        await update.message.reply_text(CREATOR_RESPONSE)
        return

    await update.message.reply_chat_action("typing")

    # ── Image generation ────────────────────────────────────────────────────
    if is_image_generate_request(raw_text):
        print("IMAGE GENERATE TRIGGER:", raw_text)

        status_msg = await update.message.reply_text("🎨 در حال ساخت تصویر...")

        subject = extract_image_subject(raw_text)
        print("IMAGE PROMPT SENT:", subject)

        if not subject:
            subject = raw_text

        await _send_generated_image(update, subject)

        await status_msg.delete()

        stats_db.increment("images_generated")
        return

    # ── Image search ────────────────────────────────────────────────────────
    if is_image_search_request(raw_text):
        print("IMAGE SEARCH TRIGGER:", raw_text)

        status_msg = await update.message.reply_text("🖼 در حال پیدا کردن تصویر...")

        subject = extract_image_subject(raw_text)

        if not subject:
            subject = raw_text

        await _send_image_search(update, subject)

        await status_msg.delete()

        stats_db.increment("image_requests")
        return

    # ── News request ────────────────────────────────────────────────────────
    if is_news_request(raw_text):
        topic = extract_news_topic(raw_text)
        status_msg = await update.message.reply_text("📰 در حال دریافت خبرها...")
        await status_msg.delete()
        await _send_news(update, user_id, topic)
        stats_db.increment("news_requests")
        return

    # ── Standard AI answer ──────────────────────────────────────────────────
    await _process_text(update, user_id, raw_text)


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if in_group(update) and not await bot_is_mentioned(update, context):
        return

    user_id = update.effective_user.id
    stats_db.register_user(user_id)
    caption = (update.message.caption or "").strip()
    if in_group(update):
        me = await context.bot.get_me()
        caption = strip_mention(caption, me.username)

    question = caption if caption else "Please describe this image in detail."
    await update.message.reply_chat_action("typing")

    photo = update.message.photo[-1]
    image_bytes = await _download_bytes(update, photo.file_id, photo.file_size)
    if not image_bytes:
        return

    language = get_language(user_id)
    notes = load_notes(user_id)
    answer = await ai_vision(
        image_bytes=image_bytes,
        question=question,
        language=language,
        notes=notes or None,
    )

    user_label = f"[Sent an image] {caption}" if caption else "[Sent an image]"
    append_messages(user_id, ("user", user_label), ("assistant", answer))
    stats_db.increment("image_requests")
    await update.message.reply_text(answer)


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if in_group(update) and not await bot_is_mentioned(update, context):
        return

    user_id = update.effective_user.id
    stats_db.register_user(user_id)
    await update.message.reply_chat_action("typing")

    voice = update.message.voice
    audio_bytes = await _download_bytes(update, voice.file_id, voice.file_size)
    if not audio_bytes:
        await update.message.reply_text(
            "⚠️ Couldn't download the voice message.\nنتوانستم پیام صوتی را دانلود کنم."
        )
        return

    transcription = await transcribe_voice(audio_bytes, filename="voice.ogg")
    if not transcription:
        await update.message.reply_text(
            "⚠️ Couldn't transcribe the voice message. Please try again or send text.\n"
            "متأسفم، رونویسی پیام صوتی ممکن نشد."
        )
        stats_db.increment("errors")
        return

    await update.message.reply_text(
        f"🎙 *Transcribed:* {transcription}", parse_mode="Markdown"
    )
    await update.message.reply_chat_action("typing")
    stats_db.increment("voices_processed")
    await _process_text(update, user_id, transcription)


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if in_group(update) and not await bot_is_mentioned(update, context):
        return

    user_id = update.effective_user.id
    stats_db.register_user(user_id)
    doc = update.message.document
    filename = doc.file_name or "document"
    caption = (update.message.caption or "").strip()
    if in_group(update):
        me = await context.bot.get_me()
        caption = strip_mention(caption, me.username)

    if not is_supported(filename):
        await update.message.reply_text(
            "I can read PDF, Word (.docx), and plain text files (.txt, .md, .csv).\n"
            "من PDF، Word و فایل‌های متنی را می‌خوانم.\n"
            "يمكنني قراءة ملفات PDF وWord والنصوص."
        )
        return

    if doc.file_size and doc.file_size > MAX_FILE_BYTES:
        await update.message.reply_text(
            "⚠️ File too large (max 20 MB).\n⚠️ فایل خیلی بزرگ است (حداکثر ۲۰ مگابایت)."
        )
        return

    await update.message.reply_chat_action("typing")
    file_bytes = await _download_bytes(update, doc.file_id, doc.file_size)
    if not file_bytes:
        await update.message.reply_text(
            "⚠️ Couldn't download the file.\nنتوانستم فایل را دانلود کنم."
        )
        return

    file_text = extract_text(file_bytes, filename)
    if not file_text:
        await update.message.reply_text(
            "⚠️ Couldn't read this file. It may be empty, encrypted, or corrupted.\n"
            "نتوانستم این فایل را بخوانم. ممکن است خالی، رمزگذاری‌شده یا خراب باشد."
        )
        return

    language = get_language(user_id)
    notes = load_notes(user_id)
    answer = await ai_summarize_file(
        filename=filename,
        file_text=file_text,
        question=caption if caption else None,
        language=language,
        notes=notes or None,
    )

    user_label = f"[File: {filename}] {caption}" if caption else f"[File: {filename}]"
    append_messages(user_id, ("user", user_label), ("assistant", answer))
    stats_db.increment("files_processed")
    await update.message.reply_text(answer)


# ── Sub-routines for image & news ─────────────────────────────────────────────


async def _send_generated_image(update: Update, prompt: str) -> None:
    """Generate image with AI and send it."""

    try:
        image = await generate_image(prompt)

        if image:
            await update.message.reply_photo(
                photo=image, caption=f"🎨 Generated: {prompt[:200]}"
            )
            return

    except Exception as e:
        logger.error("Image generation send failed: %s", e)
        stats_db.increment("errors")

    await update.message.reply_text(
        "⚠️ نتوانستم تصویر را بسازم. لطفاً دوباره امتحان کنید."
    )


async def _send_image_search(update: Update, query: str) -> None:
    """Search for an image and send it."""
    image_url = await image_search(query)
    if image_url:
        try:
            await update.message.reply_photo(
                photo=image_url, caption=f"🖼 {query[:200]}"
            )
            return
        except Exception as e:
            logger.warning("Image search send failed: %s", e)
            stats_db.increment("errors")
    await update.message.reply_text(
        "Sorry, I couldn't find a relevant image. Try a different search term.\n"
        "متأسفم، تصویر مناسبی پیدا نکردم. عبارت دیگری امتحان کنید.\n"
        "عذراً، لم أجد صورة مناسبة. جرّب مصطلحاً مختلفاً."
    )


async def _send_news(update: Update, user_id: int, topic: str) -> None:
    """Search for news and summarise with AI."""
    language = get_language(user_id)
    notes = load_notes(user_id)

    search_results: str | None = None
    try:
        search_results = await web_search(topic)
    except Exception as e:
        logger.warning("News search failed: %s", e)

    if not search_results:
        await update.message.reply_text(
            "⚠️ Couldn't fetch news right now. Please try again later.\n"
            "اخبار را در این لحظه دریافت نکردم. لطفاً بعداً دوباره امتحان کنید."
        )
        return

    news_question = (
        f"The user wants the latest news about: {topic}\n\n"
        f"Here are the search results:\n{search_results}\n\n"
        "Please provide a clear news summary in the user's language. "
        "Include source links at the end if available."
    )

    answer = await ai_answer(
        user_message=news_question,
        history=[],
        language=language,
        notes=notes or None,
    )
    await update.message.reply_text(answer)


# ── Error handler ─────────────────────────────────────────────────────────────


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    print("========== ERROR ==========")
    print(context.error)


import traceback

traceback.print_exc()
print("===========================")


# ── Entry point ───────────────────────────────────────────────────────────────


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set.")
    if not os.environ.get("GROQ_API_KEY"):
        raise RuntimeError("GROQ_API_KEY is not set.")

    app = Application.builder().token(token).build()

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("clear", clear_command))
    app.add_handler(CommandHandler("remember", remember_command))
    app.add_handler(CommandHandler("language", language_command))
    app.add_handler(CommandHandler("voice", voice_toggle_command))
    app.add_handler(CommandHandler("imagine", imagine_command))
    app.add_handler(CommandHandler("news", news_command))
    app.add_handler(CommandHandler("setadmin", setadmin_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CallbackQueryHandler(language_callback, pattern=r"^lang_"))

    # Media
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))

    # Text (last)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    app.add_error_handler(error_handler)

    # ── Startup diagnostics ────────────────────────────────────────────────────
    logger.info("Bot starting — all features enabled.")

    if stats_db.admin_configured():
        logger.info("Admin configured: user_id=%d", stats_db.get_admin_id())
    else:
        logger.warning(
            "⚠️  No admin configured. Send /setadmin in Telegram to claim admin access, "
            "or set ADMIN_USER_ID in Replit Secrets."
        )

    if not os.environ.get("GROQ_API_KEY"):
        logger.warning("GROQ_API_KEY not set.")

    logger.info(
        "Health check URL: https://%s/api/healthz",
        os.environ.get("REPLIT_DEV_DOMAIN", "localhost"),
    )
    logger.info("Polling started — bot is online and ready.")

    app.run_polling(allowed_updates=Update.ALL_TYPES)


def _run_with_restart() -> None:
    """Run main() and auto-restart on crash with back-off."""
    import time

    attempt = 0
    while True:
        attempt += 1
        try:
            logger.info("=== Bot startup attempt #%d ===", attempt)
            main()
            # run_polling() only returns on clean shutdown
            logger.info("Bot shut down cleanly. Exiting.")
            break
        except RuntimeError as exc:
            logger.error("Runtime error: %s — restarting...", exc)
            time.sleep(5)

        except Exception as exc:
            wait = min(60, 5 * attempt)
            logger.error(
                "Bot crashed (attempt #%d): %s — restarting in %ds…", attempt, exc, wait
            )
            time.sleep(wait)


if __name__ == "__main__":
    _run_with_restart()
