#!/usr/bin/env bash
set -euo pipefail

IMAGE="screen-translate-api:dev"

DOCKER_ARGS=(
  --rm
  --gpus all
  -v "$(pwd):/app"
  -v "paddle_cache:/root/.paddleocr"
  -v "paddlex_cache:/root/.paddlex"
)

# Attach -it only when running in an interactive terminal
if [ -t 0 ] && [ -t 1 ]; then
  DOCKER_ARGS+=(-it)
fi



build_image() {
  docker build -t "$IMAGE" .
}

gpu_check() {
  docker run "${DOCKER_ARGS[@]}" "$IMAGE" python3 -c "
import paddle
assert paddle.device.cuda.device_count() == 1, 'Expected 1 GPU'
print('OK:', paddle.device.cuda.get_device_name(0))
"
}

cmd="${1:-verify}"
shift || true

case "$cmd" in
  verify)
    build_image
    gpu_check
    ;;
  build)
    build_image
    ;;
  gpu-check)
    gpu_check
    ;;
  serve|api)
  RUN_ARGS=("${DOCKER_ARGS[@]}")

    if [[ "${1:-}" == "--detach" ]]; then
        RUN_ARGS=(-d --name screen-translate-api "${RUN_ARGS[@]}")
        shift
    fi
    
    echo "${RUN_ARGS[@]}"

    docker run "${RUN_ARGS[@]}" -p 8000:8000 "$IMAGE" \
      uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload "$@"
    ;;
  shell)
    docker run "${DOCKER_ARGS[@]}" "$IMAGE" bash
    ;;
  *)
    docker run "${DOCKER_ARGS[@]}" "$IMAGE" "$cmd" "$@"
    ;;
esac