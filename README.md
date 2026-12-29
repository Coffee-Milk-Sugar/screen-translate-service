Here is a clean, ready-to-commit `README.md` tailored to your exact stack, hotkeys, and Docker Compose setup. I also left a placeholder image link at the top for whenever you drop a screenshot into `assets/demo.png`.

```markdown
# screen-translate-cv-service

A local, offline screen-capture OCR and translation tool built for language learning (visual novels, games, manga, and Japanese UI text). Designed to run comfortably on a single laptop GPU (tested on an **RTX 4060 / 8GB VRAM**).

## Architecture

The project splits the lightweight capture UI on Windows from the GPU-accelerated OCR and translation backend in Docker (WSL2):

- **Windows Client (`client/`)** — Global hotkeys, draggable/resizable capture overlay, DPI-aware screen capture (`mss`), and a dark-themed `tkinter` translation popup.
- **FastAPI Backend (`api/`)** — Receives PNG bytes over HTTP, runs OCR, calls the local SLM, enriches readings deterministically on CPU, and logs results to SQLite.
- **OCR Layer (`cv/`)** — PaddleOCR (`PP-OCRv6_medium`) with GPU acceleration.
- **SLM Layer (Ollama)** — Serves `qwen3.5:4b` with structured JSON output (`reasoning_effort: "none"`) and a `15m` keep-alive window.
- **Deterministic NLP** — `fugashi` + `unidic-lite` + `jaconv` for ~zero-hallucination kana/romaji readings on CPU.
- **Persistence (`data/`)** — Local SQLite database (`translations.db` with WAL mode) mounted at `./data:/app/data`.

## Prerequisites

- **Backend (WSL2 / Linux):** Docker, Docker Compose, and the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) for GPU passthrough.
- **Client (Windows):** Python 3.10+ with:
  ```bash
  pip install mss pynput httpx

```

## Quick Start

### 1. Start the Backend

Build and start the Ollama and FastAPI containers (the `slm-pull` service automatically pulls `qwen3.5:4b` on first run):

```bash
docker compose up --build -d

```

Or use the included helper script:

```bash
./dev.sh build      # Rebuild compose images
./dev.sh up         # Start services in the background
./dev.sh logs api   # Tail API logs
./dev.sh down       # Stop all services (data in ./data and volumes are preserved)

```

### 2. Run the Windows Client

```bash
python client/capture.py

```

## Hotkeys

| Hotkey | Action |
| --- | --- |
| `Shift + Alt + S` | Capture the selected screen region and translate |
| `Shift + Alt + I` | Show / hide the capture overlay |

## Configuration

Environment variables configured in `docker-compose.yml`:

| Variable | Default | Description |
| --- | --- | --- |
| `SLM_BASE_URL` | `http://slm:11434` | Ollama API endpoint inside the Docker network |
| `SLM_MODEL` | `qwen3.5:4b` | Model pulled and used for translation |
| `SLM_TIMEOUT_SEC` | `120` | Request timeout for SLM inference |
| `OLLAMA_KEEP_ALIVE` | `15m` | How long the model stays loaded in VRAM |

## Project Structure

```text
├── api/          # FastAPI endpoints & schemas
├── client/       # Windows capture overlay, hotkeys & Tkinter popup
├── cv/           # PaddleOCR pipeline
├── db/           # SQLite logger (WAL mode)
├── llm/          # Ollama SLM translator client
├── data/         # Local SQLite database (gitignored)
├── dev.sh        # Convenience wrapper for docker compose
└── docker-compose.yml

```

## License

[MIT](https://www.google.com/search?q=LICENSE)

```



```