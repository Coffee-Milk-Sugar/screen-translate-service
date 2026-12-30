from fastapi import FastAPI, HTTPException, File, UploadFile, Request, Form
from contextlib import asynccontextmanager
import time
import asyncio
import os
import httpx
import json
import threading

from cv import pipeline
from llm.translator import translate_text
from nlp.reading import to_reading
from api.schemas import EnrichedTranslationResponse, EnrichedTranslationUnit
from db.logger import log_translation, init_db


def _warmup_slm() -> None:
    base_url = os.getenv("SLM_BASE_URL", "http://slm:11434")
    model = os.getenv("SLM_MODEL", "qwen3.5:4b")
    try:
        httpx.post(
            f"{base_url}/api/generate",
            json={"model": model, "prompt": ""},
            timeout=120.0,
        )
        print(f"[warmup] {model} loaded into VRAM")
    except Exception as e:
        print(f"[warmup] skipped ({e})")


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting up...")
    t_init = time.perf_counter()
    app.state.text_parser = pipeline.ScreenTextParser()
    print(f"Initialization time: {time.perf_counter() - t_init:.2f} seconds")
    init_db()
    print(f"Logging database initialized")
    threading.Thread(target=_warmup_slm, daemon=True).start()

    yield
    print("Shutting down...")
    del app.state.text_parser

app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health_check(request: Request):
    if not hasattr(request.app.state, "text_parser"):
        raise HTTPException(
            status_code=503, detail="Text parser not initialized.")
    return {"status": "ok", "model_loaded": True}


@app.post("/translate")
async def translate(
        request: Request,
        file: UploadFile = File(...),
        previous_context: str = Form("[]")):

    if not hasattr(request.app.state, "text_parser"):
        raise HTTPException(
            status_code=503, detail="Text parser not initialized"
        )

    if file.content_type not in {"image/jpeg", "image/png"}:
        raise HTTPException(
            status_code=415,
            detail="Invalid file type. Only JPEG and PNG are supported.",
        )

    data = await file.read()

    try:
        context_list = json.loads(previous_context)
        if not isinstance(context_list, list):
            context_list = []
    except json.JSONDecodeError:
        context_list = []

    try:
        parsed_text = await asyncio.to_thread(
            request.app.state.text_parser.parse_bytes, data
        )
        if not parsed_text.full_text.strip():
            return {"status": "ok", "parsed_text": parsed_text, "translation": None}

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    t0 = time.perf_counter()
    try:
        translation = await asyncio.to_thread(translate_text, parsed_text, previous_context=context_list)

    except Exception as exc:
        raise HTTPException(
            status_code=502, detail=f"SLM translation failed: {exc}") from exc

    enriched_units = []
    for unit in translation.units:
        hiragana, romaji = to_reading(unit.reconstructed_jp)
        enriched_units.append(
            EnrichedTranslationUnit(
                **unit.model_dump(),
                hiragana=hiragana,
                romaji=romaji,
            )
        )

    response = EnrichedTranslationResponse(
        units=enriched_units,
    )
    latency_ms = (time.perf_counter() - t0) * 1000

    try:
        log_translation(response, latency_ms=latency_ms)
    except Exception as e:
        print(f"DB log failed {e}")

    return {
        "status": "ok",
        "parsed_text": parsed_text,
        "translation": response,
    }
