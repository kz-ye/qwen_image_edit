# GGUF Backend Architecture

## Final Direction

This repository has been consolidated onto a single execution path:

- HTTP layer: `FastAPI`
- workflow engine: `ComfyUI`
- quantized runtime: `ComfyUI-GGUF`
- model family: `Qwen Image Edit 2511 GGUF`

The earlier `diffusers` route was intentionally removed. It introduced high maintenance cost, large dependency weight, and unstable runtime behavior on the target `16GB VRAM` class machine.

## Why The Project Was Simplified

The repository originally explored two directions:

1. direct Python inference through `diffusers`
2. external workflow execution through `ComfyUI + GGUF`

On the target host, the `diffusers` route repeatedly ran into one of two failure classes:

- real VRAM exhaustion during model materialization
- quantized runtime compatibility issues when stronger offload strategies were forced

By contrast, the `ComfyUI + GGUF` route achieved a complete validated run on the same host.

## Runtime Topology

### Service 1: FastAPI

- container: `qwen-image-edit`
- port: `8000`
- responsibility:
  - receive HTTP requests
  - persist input images
  - upload request images to `ComfyUI`
  - patch workflow parameters
  - submit prompt execution
  - poll workflow status
  - download output image
  - persist final output under `data/outputs`

### Service 2: ComfyUI

- container: `qwen-image-edit-comfy`
- port: `8188`
- responsibility:
  - load GGUF workflow nodes
  - load Qwen GGUF UNet, text encoder, and VAE
  - execute image editing workflow
  - produce raw workflow output

### Service 3: Gradio

- container: `qwen-image-edit-ui`
- port: `7860`
- responsibility:
  - local manual testing
  - backend health visibility
  - browser-based image upload and edit flow

## Data Flow

1. client sends `POST /v1/image/edit` to `FastAPI`
2. `FastAPI` writes request files to `data/inputs`
3. `FastAPI` uploads the images to `ComfyUI /upload/image`
4. `FastAPI` loads [qwen_image_edit_2511_gguf.json](/home/ae/Documents/ProjectAndRepo/Vibe/config/comfy/workflows/qwen_image_edit_2511_gguf.json)
5. `FastAPI` patches prompt text, step count, model filenames, and input image references
6. `FastAPI` submits the prompt to `ComfyUI /prompt`
7. `ComfyUI` executes the workflow and writes its native output to `data/comfy/output`
8. `FastAPI` downloads the selected image from `ComfyUI /view`
9. `FastAPI` writes the public result to `data/outputs`

## Model Configuration

Supported profiles:

- `qwen_edit_2511_gguf_q4`
- `qwen_edit_2511_gguf_q5`

Current validated file set:

- UNet: `qwen-image-edit-2511-Q4_K_S.gguf`
- text encoder: `qwen_2.5_vl_7b_fp8_scaled.safetensors`
- VAE: `qwen_image_vae.safetensors`

## Operational Characteristics

- first real run on the validated host completed successfully
- `12` steps took about `173 seconds`
- peak VRAM during the run reached about `14.7 GiB`
- `FastAPI` remains lightweight because it no longer embeds the model runtime

## Design Benefits

- one production path instead of parallel experimental paths
- lower Python dependency surface in the API image
- clearer fault isolation between API layer and inference layer
- easier Docker deployment and troubleshooting
- easier long-term maintenance for future contributors
