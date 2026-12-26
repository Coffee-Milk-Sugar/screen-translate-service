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
  # gen-api)
  #   echo "Ensuring api and frontend containers are running..."
  #   docker compose up -d api frontend
  #   echo "Generating TypeScript OpenAPI schema (frontend/src/shared/api/schema.d.ts)..."
  #   docker compose exec -u "$(id -u):$(id -g)" frontend npm run gen-api
  #   echo "Done! Updated frontend/src/shared/api/schema.d.ts"
  #   ;;
  shell)
    docker compose run --rm api bash "$@"
    ;;
  *)
    cat <<EOF
Usage: ./dev.sh <command> [args...]

Commands:
  up          Start db and api containers in background
  down        Stop all compose services (preserves pg_data volume)
  build       Rebuild compose images
  logs [svc]  Tail logs (defaults to api)
  shell       Open bash shell inside api container with DATABASE_URL wired in
EOF
    ;;
esac