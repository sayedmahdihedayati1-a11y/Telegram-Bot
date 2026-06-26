import os
import logging
import base64
import requests
from io import BytesIO

logger = logging.getLogger(__name__)


async def generate_image(prompt: str):

    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    token = os.environ.get("CLOUDFLARE_API_TOKEN")

    if not account_id or not token:
        logger.error("Cloudflare keys missing")
        return None

    url = (
        f"https://api.cloudflare.com/client/v4/accounts/"
        f"{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    )

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    data = {
        "prompt": prompt
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=data,
            timeout=120
        )

        if response.status_code != 200:
            logger.error(
                "Cloudflare API error: %s",
                response.text
            )
            return None

        result = response.json()

        image_data = result["result"]["image"]

        # Cloudflare returns base64 image
        image_bytes = base64.b64decode(image_data)

        return BytesIO(image_bytes)

    except Exception as e:
        logger.exception(
            "Cloudflare image error: %s",
            e
        )
        return None