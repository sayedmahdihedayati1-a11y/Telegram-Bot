import logging
from memory import load_history, save_history

logger = logging.getLogger(__name__)

SUMMARY_LIMIT = 100


async def smart_memory(user_id, ai_answer_function):
    print("SMART_MEMORY ACTIVE")

    history = load_history(user_id)

    if len(history) <= SUMMARY_LIMIT:
        return history

    old_messages = history[:-50]
    recent_messages = history[-50:]

    text = ""

    for msg in old_messages:
        text += f"{msg['role']}: {msg['content']}\n"

    prompt = f"""
Summarize this conversation memory.

Keep:
- user's important preferences
- facts about user
- previous topics
- useful context

Conversation:

{text}
"""

    try:
        summary = await ai_answer_function(
            user_message=prompt,
            history=[],
            search_results=None,
            language="fa",
            notes=None,
        )

        new_history = [
            {"role": "system", "content": "Conversation summary:\n" + summary}
        ] + recent_messages

        save_history(user_id, new_history)

        return new_history

    except Exception as e:
        logger.error("Memory compression failed: %s", e)

        return history
