import base64
import io
import logging
import os

from openai import OpenAI
from PIL import Image

log = logging.getLogger("uvicorn.error")

PROMPT = (
    "Is this a close-up photo of human skin or a skin spot (mole, rash, lesion)? "
    "Answer with one word: yes or no."
)


def to_small_jpeg_base64(image: Image.Image) -> str:
    small = image.convert("RGB")
    small.thumbnail((512, 512))
    buffer = io.BytesIO()
    small.save(buffer, "JPEG", quality=85)
    return base64.b64encode(buffer.getvalue()).decode()


def build_skin_check():
    api_key = os.getenv("KODEKEY_API_KEY")
    if not api_key:
        log.warning("KODEKEY_API_KEY is not set: uploads are not checked for being skin")
        return None

    client = OpenAI(
        api_key=api_key,
        base_url=os.getenv("KODEKEY_BASE_URL", "https://api.ai.kodekloud.com/v1"),
        timeout=15,
    )
    model = os.getenv("SKIN_CHECK_MODEL", "google/gemini-3.1-flash-lite")

    def looks_like_skin(image: Image.Image) -> bool:
        try:
            response = client.chat.completions.create(
                model=model,
                max_tokens=5,
                temperature=0,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": PROMPT},
                            {
                                "type": "image_url",
                                "image_url": {"url": "data:image/jpeg;base64," + to_small_jpeg_base64(image)},
                            },
                        ],
                    }
                ],
            )
            return response.choices[0].message.content.strip().lower().startswith("yes")
        except Exception as error:
            log.warning("Skin check failed, letting the photo through: %s", error)
            return True

    return looks_like_skin
