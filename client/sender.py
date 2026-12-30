import httpx
import json


def send_image(
    png_bytes: bytes,
    previous_context: list[str] | None = None,
    url: str = "http://localhost:8000/translate"
) -> dict:
    """Receive png_bytes and send it across the HTTP layer"""
    files = {"file": ("capture.png", png_bytes, "image/png")}
    data = {"previous_context": json.dumps(
        previous_context, ensure_ascii=False)}
    # 120 seconds for timeout
    resp = httpx.post(
        url,
        files=files,
        data=data,
        timeout=120.0
    )
    resp.raise_for_status()
    return resp.json()
