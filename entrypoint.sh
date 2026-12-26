#!/usr/bin/env bash
set -e

# On WSL 2 (/dev/dxg), bare-metal cuda-compat breaks cuInit(0).
# On native Linux, keep compat intact for older host driver compatibility.
if [ -e /dev/dxg ]; then
  export LD_LIBRARY_PATH="$(echo "$LD_LIBRARY_PATH" | sed -E 's|/usr/local/cuda[^:]*/compat:?||g')"
fi

exec "$@"
