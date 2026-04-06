# Qwen Image Edit GGUF Service

[中文说明](README.zh-CN.md)

Dockerized LAN image-editing service for `Qwen Image Edit 2511 GGUF`.

It exposes a stable `FastAPI` HTTP API, executes requests through `ComfyUI + ComfyUI-GGUF`, and includes a lightweight `Gradio` UI for local testing. The repository is designed for self-hosted use on NVIDIA GPUs and has been validated on `RTX 4070 Ti SUPER 16GB`.

## Features

- `FastAPI` endpoint for image editing over HTTP
- `ComfyUI + GGUF` execution path only
- Docker Compose deployment
- local Gradio testing UI
- single-image and multi-image request support
- validated Q4 profile for 16GB VRAM class hardware

## Requirements

- Ubuntu or another Linux host with Docker support
- NVIDIA GPU with working `nvidia-smi`
- NVIDIA Container Toolkit configured for Docker
- Docker Compose
- network access to Hugging Face, or manual model file placement

Recommended baseline:

- GPU: `16GB VRAM` or higher
- system RAM: `32GB` or higher
- disk: at least `30GB` free for images, models, and Docker layers

## Architecture

- `qwen-image-edit`
  FastAPI service exposing `POST /v1/image/edit` and `GET /health`
- `qwen-image-edit-comfy`
  ComfyUI runtime with GGUF workflow execution
- `qwen-image-edit-ui`
  Gradio UI for local manual testing

Entrypoints:

- `FastAPI API`: `http://127.0.0.1:8000`
- `ComfyUI Web UI`: `http://127.0.0.1:8188`
- `Gradio UI`: `http://127.0.0.1:7860`

Request flow:

1. client uploads one or more images to `FastAPI`
2. `FastAPI` stores request files under `data/inputs`
3. `FastAPI` uploads the images to `ComfyUI`
4. `FastAPI` patches the workflow with prompt, model files, and runtime parameters
5. `ComfyUI` executes the Qwen GGUF workflow
6. `FastAPI` downloads the result and writes the final artifact to `data/outputs`

## Workflow Extensibility

This project already supports the standard `ComfyUI` visual workflow model:

- you can open the `ComfyUI` web UI and edit nodes visually
- you can drag nodes, reconnect edges, and tune parameters like the workflows often shown in videos
- you can build a different workflow for another image-editing task

The important distinction is:

- `ComfyUI` visual workflows are for human editing and experimentation
- the current `FastAPI` service calls one fixed exported API workflow:
  [config/comfy/workflows/qwen_image_edit_2511_gguf.json](config/comfy/workflows/qwen_image_edit_2511_gguf.json)

That means:

- editing a workflow in `ComfyUI` does not automatically make the HTTP backend use it
- if you create a new workflow in `ComfyUI`, the backend can be extended to support it
- the usual pattern is:
  1. build and validate the workflow visually in `ComfyUI`
  2. export an API-compatible workflow JSON
  3. update the backend mapping or add a new endpoint/profile so `FastAPI` can submit that workflow as a service

So the repository is already compatible with drag-and-drop `ComfyUI` workflows, but the current HTTP service is intentionally bound to one stable API workflow for reliability.

## Quickstart

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd <repo-dir>
```

### 2. Create local config

```bash
cp .env.example .env
```

If your host needs a proxy, edit `.env` and set:

- `BUILD_HTTP_PROXY`
- `BUILD_HTTPS_PROXY`
- `BUILD_ALL_PROXY`
- `RUNTIME_HTTP_PROXY`
- `RUNTIME_HTTPS_PROXY`
- `RUNTIME_ALL_PROXY`

If not, leave them empty.

### 3. Download validated model files

```bash
bash scripts/download_models.sh
```

This downloads:

- `data/comfy/models/unet/qwen-image-edit-2511-Q4_K_S.gguf`
- `data/comfy/models/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors`
- `data/comfy/models/vae/qwen_image_vae.safetensors`

### 4. Build and start

```bash
docker compose build
docker compose up -d
```

### 5. Verify health

```bash
curl -sS http://127.0.0.1:8000/health
```

Expected key fields:

- `"status": "ok"`
- `"backend_type": "comfyui_gguf"`
- `"workflow_ready": true`
- `"gguf_model_file": "qwen-image-edit-2511-Q4_K_S.gguf"`

### 6. Open the local UI

```text
http://127.0.0.1:7860
```

### 7. Open ComfyUI

If you want to inspect or edit the visual node workflow directly, open:

```text
http://127.0.0.1:8188
```

Use this page for drag-and-drop workflow editing. The HTTP service itself still uses the exported API workflow configured in this repository.

## Supported Profiles

- `qwen_edit_2511_gguf_q4`
  Recommended default. Validated on `RTX 4070 Ti SUPER 16GB`.
- `qwen_edit_2511_gguf_q5`
  Higher quality option with higher memory pressure.

## API

### Health

```bash
curl -sS http://127.0.0.1:8000/health
```

### Minimal edit request

```bash
curl -sS -X POST http://127.0.0.1:8000/v1/image/edit \
  -F 'prompt=Turn this image into a polished cinematic scene with better contrast and cleaner details' \
  -F 'images=@./example.png' \
  -F 'response_format=url'
```

More request examples are in [REQUEST_EXAMPLES.md](REQUEST_EXAMPLES.md).

## Verified Result

The repository has been validated with a real end-to-end GGUF inference run on the target host:

- profile: `qwen_edit_2511_gguf_q4`
- steps: `12`
- execution time: about `173 seconds`
- output file: `data/outputs/dab73f7a0b094217b9c6d2b4c1e7e0a9.png`

Example response:

```json
{
  "id": "dab73f7a0b094217b9c6d2b4c1e7e0a9",
  "backend_type": "comfyui_gguf",
  "model_profile": "qwen_edit_2511_gguf_q4",
  "model_id": "unsloth/Qwen-Image-Edit-2511-GGUF",
  "image_url": "/outputs/dab73f7a0b094217b9c6d2b4c1e7e0a9.png",
  "output_filename": "dab73f7a0b094217b9c6d2b4c1e7e0a9.png",
  "prompt_id": "954ca77d-0399-4233-a9f3-97ce96a57c17"
}
```

The full validated test case is documented in [TEST_CASE.md](TEST_CASE.md).

## Repository Layout

- [docker-compose.yml](docker-compose.yml)
- [Dockerfile](Dockerfile)
- [Dockerfile.comfyui](Dockerfile.comfyui)
- [app/main.py](app/main.py)
- [app/gradio_app.py](app/gradio_app.py)
- [config/comfy/workflows/qwen_image_edit_2511_gguf.json](config/comfy/workflows/qwen_image_edit_2511_gguf.json)
- [scripts/download_models.sh](scripts/download_models.sh)
- [CONFIGURATION_TEMPLATES.md](CONFIGURATION_TEMPLATES.md)
- [REQUEST_EXAMPLES.md](REQUEST_EXAMPLES.md)
- [TEST_CASE.md](TEST_CASE.md)
- [COMFYUI_WORKFLOW_SETUP.md](COMFYUI_WORKFLOW_SETUP.md)
- [GGUF_BACKEND_ARCHITECTURE.md](GGUF_BACKEND_ARCHITECTURE.md)

## Common Operations

Recreate after changing `.env`:

```bash
docker compose up -d --force-recreate
```

Check service state:

```bash
docker ps --format '{{.Names}} {{.Status}} {{.Image}}'
```

Inspect logs:

```bash
docker logs --tail 200 qwen-image-edit
docker logs --tail 200 qwen-image-edit-comfy
```

## Notes

- `backend_type` remains in API responses for compatibility, but it is fixed to `comfyui_gguf`.
- `ComfyUI` may print audio-node import warnings related to `torchaudio`. They do not affect the image editing workflow.
- Output artifacts written by containers may be owned by `root` unless you normalize permissions on the host.

## Additional Docs

- deployment values: [CONFIGURATION_TEMPLATES.md](CONFIGURATION_TEMPLATES.md)
- request samples: [REQUEST_EXAMPLES.md](REQUEST_EXAMPLES.md)
- workflow notes: [COMFYUI_WORKFLOW_SETUP.md](COMFYUI_WORKFLOW_SETUP.md)
- architecture summary: [GGUF_BACKEND_ARCHITECTURE.md](GGUF_BACKEND_ARCHITECTURE.md)
- submission notes: [GIT_SUBMISSION_NOTES.md](GIT_SUBMISSION_NOTES.md)
