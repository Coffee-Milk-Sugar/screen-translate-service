import httpx


def send_image(png_bytes: bytes, url: str = "http://localhost:8000/translate") -> dict:
    """Receive png_bytes and send it across the HTTP layer"""
    files = {"file": ("capture.png", png_bytes, "image/png")}
    # 120 seconds for timeout
    resp = httpx.post(url, files=files, timeout=120.0)
    resp.raise_for_status()
    return resp.json()
