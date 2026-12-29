#!/usr/bin/env bash
set -euo pipefail

CMD="${1:-help}"
shift || true

case "$CMD" in
  up)
    docker compose up -d "$@"
    ;;
  down)
    docker compose down "$@"
    ;;
  build)
    docker compose build "$@"
    ;;
  logs)
    docker compose logs -f "${@:-api}"
    ;;
  shell)
    docker compose run --rm api bash "$@"
    ;;
  *)
    cat <<EOF
Usage: ./dev.sh <command> [args...]

Commands:
  up          Start db and api containers in background
  down        Stop all compose services
  build       Rebuild compose images
  logs [svc]  Tail logs (defaults to api)
  shell       Open bash shell inside api container
EOF
    ;;
esac