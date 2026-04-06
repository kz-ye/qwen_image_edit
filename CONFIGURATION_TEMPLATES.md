# Configuration Templates

This project now supports one execution architecture only:

- `FastAPI` entrypoint
- `ComfyUI + GGUF` runtime
- `Qwen Image Edit 2511 GGUF` model profiles

## Default Recommended Template

Use this on `RTX 4070 Ti SUPER 16GB` or similar hosts:

```env
SERVICE_PORT=8000
GRADIO_PORT=7860
MODEL_PROFILE=qwen_edit_2511_gguf_q4
MODEL_ID=unsloth/Qwen-Image-Edit-2511-GGUF
TORCH_DTYPE=float16
USE_CPU_OFFLOAD=true
USE_SEQUENTIAL_CPU_OFFLOAD=true
MAX_INPUT_IMAGES=4
IMAGE_DEFAULT_STEPS=20
IMAGE_MAX_STEPS=30
PRELOAD_MODEL=false
GPU_MAX_MEMORY=10GiB
CPU_MAX_MEMORY=26GiB
COMFYUI_PORT=8188
COMFYUI_ARGS=--listen 0.0.0.0 --port 8188
COMFYUI_BASE_URL=http://127.0.0.1:8188
COMFYUI_WORKFLOW_PATH=/app/config/comfy/workflows/qwen_image_edit_2511_gguf.json
COMFYUI_POLL_INTERVAL_SECONDS=2.0
COMFYUI_TIMEOUT_SECONDS=1800
GGUF_MODEL_FILE=qwen-image-edit-2511-Q4_K_S.gguf
GGUF_CLIP_FILE=qwen_2.5_vl_7b_fp8_scaled.safetensors
GGUF_VAE_FILE=qwen_image_vae.safetensors
BUILD_HTTP_PROXY=
BUILD_HTTPS_PROXY=
BUILD_ALL_PROXY=
BUILD_NO_PROXY=localhost,127.0.0.1
RUNTIME_HTTP_PROXY=
RUNTIME_HTTPS_PROXY=
RUNTIME_ALL_PROXY=
RUNTIME_NO_PROXY=localhost,127.0.0.1
```

## Higher-Quality Template

Use this only after confirming the target machine can tolerate the extra VRAM pressure:

```env
MODEL_PROFILE=qwen_edit_2511_gguf_q5
MODEL_ID=unsloth/Qwen-Image-Edit-2511-GGUF
TORCH_DTYPE=float16
USE_CPU_OFFLOAD=true
USE_SEQUENTIAL_CPU_OFFLOAD=true
PRELOAD_MODEL=false
GGUF_MODEL_FILE=qwen-image-edit-2511-Q5_K_M.gguf
GGUF_CLIP_FILE=qwen_2.5_vl_7b_fp8_scaled.safetensors
GGUF_VAE_FILE=qwen_image_vae.safetensors
```

## Launch Commands

Build:

```bash
docker compose build
```

Start:

```bash
docker compose up -d
```

Recreate after config changes:

```bash
docker compose up -d --force-recreate
```

Download validated default models:

```bash
bash scripts/download_models.sh
```

## Configuration Notes

- `MODEL_PROFILE` controls the logical service profile returned by `/health` and API responses.
- `MODEL_ID` is metadata only for the current ComfyUI route; the real runtime is determined by the workflow plus local model files.
- `GGUF_MODEL_FILE`, `GGUF_CLIP_FILE`, and `GGUF_VAE_FILE` must match actual filenames inside `data/comfy/models`.
- Proxy variables are optional and should be left empty unless the host actually requires them.
- `PRELOAD_MODEL=false` is recommended because the real model loading happens inside ComfyUI during the first execution.
- `USE_CPU_OFFLOAD` and `USE_SEQUENTIAL_CPU_OFFLOAD` are kept for compatibility in API metadata and deployment notes, but the primary offload behavior is determined by ComfyUI and the GGUF runtime.
