#!/usr/bin/env bash
set -euo pipefail

mkdir -p /opt/ComfyUI/models /opt/ComfyUI/input /opt/ComfyUI/output /opt/ComfyUI/user

cd /opt/ComfyUI
exec python3 main.py ${COMFYUI_ARGS:---listen 0.0.0.0 --port 8188}
