from fastapi import FastAPI, HTTPException, File, UploadFile, Request
from contextlib import asynccontextmanager
import time
import asyncio


from cv import pipeline


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting up...")
    t_init = time.perf_counter()
    app.state.text_parser = pipeline.ScreenTextParser()
    print(f"Initialization time: {time.perf_counter() - t_init:.2f} seconds")

    yield
    print("Shutting down..,")
    del app.state.text_parser


# TODO: add lifespan later for enabling GPU standby
app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health_check(request: Request):
    if not hasattr(request.app.state, "receipt_parser"):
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
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"status": "ok", "parsed_text": parsed_text}
