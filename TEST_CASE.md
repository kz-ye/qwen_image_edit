# Test Case

This document records the validated local GGUF test case for this repository.

## Preconditions

- `docker compose up -d` has started all services
- `http://127.0.0.1:8000/health` returns `"status": "ok"`
- the Qwen GGUF model files are present under `data/comfy/models`

## Health Validation

```bash
curl -sS http://127.0.0.1:8000/health
```

Expected key values:

```json
{
  "status": "ok",
  "backend_type": "comfyui_gguf",
  "model_profile": "qwen_edit_2511_gguf_q4",
  "workflow_ready": true,
  "gguf_model_file": "qwen-image-edit-2511-Q4_K_S.gguf"
}
```

## End-to-End Edit Request

Validated input image:

- `data/inputs/7f4354756e2f45b3b11ed060e8f0b319_input.png`

Request:

```bash
curl -sS --max-time 1800 -X POST http://127.0.0.1:8000/v1/image/edit \
  -F 'prompt=Enhance this image into a clean cinematic product photo with balanced lighting and sharper details' \
  -F 'negative_prompt=blurry, distorted, low quality, artifacts' \
  -F 'steps=12' \
  -F 'guidance_scale=4.0' \
  -F 'response_format=url' \
  -F 'images=@data/inputs/7f4354756e2f45b3b11ed060e8f0b319_input.png'
```

Validated response shape:

```json
{
  "id": "dab73f7a0b094217b9c6d2b4c1e7e0a9",
  "backend_type": "comfyui_gguf",
  "model_profile": "qwen_edit_2511_gguf_q4",
  "model_id": "unsloth/Qwen-Image-Edit-2511-GGUF",
  "steps": 12,
  "guidance_scale": 4.0,
  "image_url": "/outputs/dab73f7a0b094217b9c6d2b4c1e7e0a9.png",
  "output_filename": "dab73f7a0b094217b9c6d2b4c1e7e0a9.png",
  "prompt_id": "954ca77d-0399-4233-a9f3-97ce96a57c17"
}
```

Validated output:

- `data/outputs/dab73f7a0b094217b9c6d2b4c1e7e0a9.png`

## Runtime Observation

- profile: `qwen_edit_2511_gguf_q4`
- GPU: `RTX 4070 Ti SUPER 16GB`
- approximate first-run duration for this test: `173 seconds`
- peak VRAM during active sampling: roughly `14.7 GiB`

## UI Validation

You can repeat the same test through Gradio:

1. open `http://127.0.0.1:7860`
2. upload the input image above
3. paste the same prompt and negative prompt
4. set `steps=12`
5. click `Edit`
