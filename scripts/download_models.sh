#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODEL_DIR="$ROOT_DIR/data/comfy/models"
UNET_DIR="$MODEL_DIR/unet"
TEXT_ENCODER_DIR="$MODEL_DIR/text_encoders"
VAE_DIR="$MODEL_DIR/vae"

mkdir -p "$UNET_DIR" "$TEXT_ENCODER_DIR" "$VAE_DIR"

download() {
  local output_path="$1"
  local url="$2"

  echo "Downloading $(basename "$output_path")"
  curl -L -C - -o "$output_path" "$url"
}

download \
  "$UNET_DIR/qwen-image-edit-2511-Q4_K_S.gguf" \
  "https://huggingface.co/unsloth/Qwen-Image-Edit-2511-GGUF/resolve/main/qwen-image-edit-2511-Q4_K_S.gguf"

download \
  "$TEXT_ENCODER_DIR/qwen_2.5_vl_7b_fp8_scaled.safetensors" \
  "https://huggingface.co/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors"

download \
  "$VAE_DIR/qwen_image_vae.safetensors" \
  "https://huggingface.co/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/vae/qwen_image_vae.safetensors"

echo
echo "Model download completed."
echo "Files saved under $MODEL_DIR"
