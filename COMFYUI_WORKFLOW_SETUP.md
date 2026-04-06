# ComfyUI Workflow Setup

This project assumes `ComfyUI` is the only execution backend.

## Expected Workflow File

The API layer reads:

- [config/comfy/workflows/qwen_image_edit_2511_gguf.json](config/comfy/workflows/qwen_image_edit_2511_gguf.json)

That manifest must contain:

- `prompt`
- `api.output_node_id`
- `api.patches`
- `api.required_patches`

## Expected Model Files

Default validated filenames:

- `data/comfy/models/unet/qwen-image-edit-2511-Q4_K_S.gguf`
- `data/comfy/models/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors`
- `data/comfy/models/vae/qwen_image_vae.safetensors`

## Required Patch Keys

The current API workflow expects mappings for:

- `prompt`
- `negative_prompt`
- `steps`
- `guidance_scale`
- `input_image_1`
- `gguf_model_file`
- `clip_file`
- `vae_file`

Optional image inputs:

- `input_image_2`
- `input_image_3`

The FastAPI layer now auto-generates valid placeholder uploads for optional image slots when fewer images are provided.

## Recommended Validation

After changing the workflow, verify:

```bash
curl -sS http://127.0.0.1:8000/health
```

Expected fields:

- `"workflow_ready": true`
- `"upstream_status": "ok"`

Then run the end-to-end case in [TEST_CASE.md](TEST_CASE.md).
