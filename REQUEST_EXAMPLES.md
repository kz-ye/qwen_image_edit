# Request Examples

All examples below target the current production path:

- backend: `comfyui_gguf`
- model family: `Qwen Image Edit 2511 GGUF`

## Health

```bash
curl -sS http://127.0.0.1:8000/health
```

## Minimal Edit Request

```bash
curl -sS -X POST http://127.0.0.1:8000/v1/image/edit \
  -F 'prompt=Turn this image into a polished cinematic scene with better contrast and cleaner details' \
  -F 'images=@./example.png' \
  -F 'response_format=url'
```

## Edit Request With Explicit Parameters

```bash
curl -sS --max-time 1800 -X POST http://127.0.0.1:8000/v1/image/edit \
  -F 'prompt=Enhance this image into a clean cinematic product photo with balanced lighting and sharper details' \
  -F 'negative_prompt=blurry, distorted, low quality, artifacts' \
  -F 'steps=12' \
  -F 'guidance_scale=4.0' \
  -F 'true_cfg_scale=4.0' \
  -F 'image_guidance_scale=4.0' \
  -F 'response_format=url' \
  -F 'images=@./example.png'
```

## Base64 Response Mode

```bash
curl -sS --max-time 1800 -X POST http://127.0.0.1:8000/v1/image/edit \
  -F 'prompt=Make the subject look more premium and studio lit' \
  -F 'steps=12' \
  -F 'guidance_scale=4.0' \
  -F 'response_format=base64' \
  -F 'images=@./example.png'
```

## Multi-Image Request

The workflow and API support multiple input images. The current backend automatically creates valid placeholders for optional inputs, so one-image requests also work cleanly.

```bash
curl -sS --max-time 1800 -X POST http://127.0.0.1:8000/v1/image/edit \
  -F 'prompt=Use these references to create a unified cinematic edit' \
  -F 'steps=12' \
  -F 'guidance_scale=4.0' \
  -F 'images=@./image1.png' \
  -F 'images=@./image2.png' \
  -F 'images=@./image3.png'
```

## Response Shape

```json
{
  "id": "dab73f7a0b094217b9c6d2b4c1e7e0a9",
  "backend_type": "comfyui_gguf",
  "model_profile": "qwen_edit_2511_gguf_q4",
  "model_id": "unsloth/Qwen-Image-Edit-2511-GGUF",
  "prompt": "Enhance this image into a clean cinematic product photo with balanced lighting and sharper details",
  "negative_prompt": "blurry, distorted, low quality, artifacts",
  "steps": 12,
  "guidance_scale": 4.0,
  "true_cfg_scale": 4.0,
  "image_guidance_scale": 4.0,
  "seed": null,
  "response_format": "url",
  "image_url": "/outputs/dab73f7a0b094217b9c6d2b4c1e7e0a9.png",
  "output_filename": "dab73f7a0b094217b9c6d2b4c1e7e0a9.png",
  "prompt_id": "954ca77d-0399-4233-a9f3-97ce96a57c17",
  "workflow_name": "Qwen Image Edit 2511 GGUF API Workflow"
}
```

## OpenClaw Integration Shape

For LAN callers such as OpenClaw, the stable endpoint is:

```text
POST http://<host-ip>:8000/v1/image/edit
```

Recommended fields:

- `prompt`
- `images`
- `negative_prompt`
- `steps`
- `guidance_scale`
- `response_format=url`
