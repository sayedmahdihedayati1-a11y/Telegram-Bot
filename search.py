import logging
from ddgs import DDGS

logger = logging.getLogger(__name__)


async def web_search(query: str) -> str | None:
    """Return formatted search results as a string, or None if nothing found / error."""
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=3))

        if not results:
            return None

        lines = []
        for i, r in enumerate(results, 1):
            title = r.get("title", "").strip()
            body = r.get("body", "").strip()
            url = r.get("href", "").strip()
            parts = [f"{i}. {title}"] if title else [f"{i}."]
            if body:
                parts.append(body)
            if url:
                parts.append(f"Source: {url}")
            lines.append("\n".join(parts))

        return "\n\n".join(lines)

    except Exception as e:
        logger.error("Web search error for query '%s': %s", query, e)
        return None


async def image_search(query: str) -> str | None:
    """Return the URL of the first usable image result, or None."""
    try:
        with DDGS() as ddgs:
            results = list(ddgs.images(query, max_results=5))

        for r in results:
            url = r.get("image", "").strip()
            if url.startswith("https://") or url.startswith("http://"):
                return url
        return None

    except Exception as e:
        logger.error("Image search error for query '%s': %s", query, e)
        return None
