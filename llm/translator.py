import json
import logging
import os
import urllib.request

from api.schemas import TranslationResponse
from cv.ocr import ParsedScreenText
from llm.prompts import SYSTEM_PROMPT

logger = logging.getLogger(__name__)

SLM_BASE_URL = os.getenv("SLM_BASE_URL", "http://slm:11434")
SLM_MODEL = os.getenv("SLM_MODEL", "qwen3.5:4b")
SLM_TIMEOUT_SEC = float(os.getenv("SLM_TIMEOUT_SEC", "120.0"))


def translate_text(parsed: ParsedScreenText, previous_context: list[str] | None = None,) -> TranslationResponse:
    """
    Translate text based on the preference set-up following the system prompt via the local Ollama SLM.
    """
    user_payload: dict[str, object] = {}
    if previous_context:
        user_payload["previous_context"] = previous_context[-2:]
    user_payload["full_text"] = parsed.full_text
    user_payload["lines"] = parsed.lines

    print(f"[slm] user_payload={user_payload}")

    payload = {
        "model": SLM_MODEL,
        "temperature": 0.0,
        "reasoning_effort": "none",
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "translation_response",
                "schema": TranslationResponse.model_json_schema(),
            }
        },
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps(
                    user_payload,
                    ensure_ascii=False
                ),
            },
        ],
        "keep_alive": "30m",
    }

    req = urllib.request.Request(
        f"{SLM_BASE_URL}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=SLM_TIMEOUT_SEC) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        raw_content = body["choices"][0]["message"]["content"]
        return TranslationResponse.model_validate_json(raw_content)
    except Exception as exc:
        logger.warning("SLM translation failed: %s", exc)
        raise
