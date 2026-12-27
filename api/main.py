from fastapi import FastAPI, HTTPException, File, UploadFile, Request
from contextlib import asynccontextmanager
import time
import asyncio

from cv import pipeline
from llm.translator import translate_text
from nlp.reading import to_reading
from api.schemas import EnrichedTranslationResponse, EnrichedTranslationUnit
from db.logger import log_translation, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting up...")
    t_init = time.perf_counter()
    app.state.text_parser = pipeline.ScreenTextParser()
    print(f"Initialization time: {time.perf_counter() - t_init:.2f} seconds")
    init_db()
    print(f"Logging database initialized")

    yield
    print("Shutting down...")
    del app.state.text_parser


# TODO: add lifespan later for enabling GPU standby
app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health_check(request: Request):
    if not hasattr(request.app.state, "text_parser"):
        raise HTTPException(
            status_code=503, detail="Text parser not initialized.")
    return {"status": "ok", "model_loaded": True}


@app.post("/translate")
async def translate(request: Request, file: UploadFile = File(...)):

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
        parsed_text = await asyncio.to_thread(
            request.app.state.text_parser.parse_bytes, data
        )
        if not parsed_text.full_text.strip():
            return {"status": "ok", "parsed_text": parsed_text, "translation": None}

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    t0 = time.perf_counter()
    try:
        translation = await asyncio.to_thread(translate_text, parsed_text)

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
        ocr_warning=translation.ocr_warning,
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
