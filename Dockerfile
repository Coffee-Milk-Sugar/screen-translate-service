FROM paddlepaddle/paddle:3.3.1-gpu-cuda13.0-cudnn9.13

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    libsm6 \
    libxext6 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN python3 -m pip install --no-cache-dir --default-timeout=180 -r requirements.txt

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

# Copy application packages
COPY api/ ./api/
COPY cv/ ./cv/
COPY llm/ ./llm/
COPY nlp/ ./nlp/
COPY db/ ./db/

EXPOSE 8000

ENTRYPOINT [ "/usr/local/bin/entrypoint.sh" ]
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
