import os
from io import BytesIO
from typing import Optional

import gradio as gr
import httpx
from PIL import Image


BACKEND_BASE_URL = os.getenv("BACKEND_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
GRADIO_SERVER_NAME = os.getenv("GRADIO_SERVER_NAME", "0.0.0.0")
GRADIO_SERVER_PORT = int(os.getenv("GRADIO_SERVER_PORT", "7860"))


def _load_health():
    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.get(f"{BACKEND_BASE_URL}/health")
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:
        return {
            "status": "unavailable",
            "backend_base_url": BACKEND_BASE_URL,
            "error": str(exc),
        }

    payload["backend_base_url"] = BACKEND_BASE_URL
    return payload


def _edit_image(
    image: Optional[Image.Image],
    prompt: str,
    negative_prompt: str,
    steps: int,
    guidance_scale: float,
    true_cfg_scale: float,
    image_guidance_scale: float,
    seed_text: str,
):
    if image is None:
        raise gr.Error("Please upload an image.")
    if not prompt.strip():
        raise gr.Error("Prompt cannot be empty.")

    image = image.convert("RGB")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)

    seed = None
    if seed_text.strip():
        try:
            seed = int(seed_text.strip())
        except ValueError as exc:
            raise gr.Error("Seed must be an integer.") from exc

    files = {
        "images": ("input.png", buffer.getvalue(), "image/png"),
    }
    data = {
        "prompt": prompt.strip(),
        "negative_prompt": negative_prompt,
        "steps": str(steps),
        "guidance_scale": str(guidance_scale),
        "true_cfg_scale": str(true_cfg_scale),
        "image_guidance_scale": str(image_guidance_scale),
        "response_format": "base64",
    }
    if seed is not None:
        data["seed"] = str(seed)

    with httpx.Client(timeout=600.0) as client:
        response = client.post(f"{BACKEND_BASE_URL}/v1/image/edit", data=data, files=files)
        response.raise_for_status()
        payload = response.json()

    image_base64 = payload.get("image_base64")
    if not image_base64:
        raise gr.Error("Backend response did not include image_base64.")

    output = Image.open(BytesIO(__import__("base64").b64decode(image_base64))).convert("RGB")
    summary = {
        "id": payload.get("id"),
        "model_profile": payload.get("model_profile"),
        "model_id": payload.get("model_id"),
        "image_url": payload.get("image_url"),
        "output_filename": payload.get("output_filename"),
    }
    return output, summary


with gr.Blocks(title="Image Edit Demo") as demo:
    gr.Markdown(
        """
        # Qwen Image Edit GGUF Demo

        This UI sends requests to the local FastAPI service, which forwards them to ComfyUI.
        Backend:
        `"""
        + BACKEND_BASE_URL
        + """`
        """
    )

    health_meta = gr.JSON(label="Backend Health")
    refresh_health = gr.Button("Refresh Backend Status")

    with gr.Row():
        with gr.Column():
            input_image = gr.Image(type="pil", label="Input Image")
            prompt = gr.Textbox(label="Prompt", lines=3, placeholder="Describe the edit you want")
            negative_prompt = gr.Textbox(label="Negative Prompt", lines=2, value="")
            with gr.Row():
                steps = gr.Slider(1, 30, value=20, step=1, label="Steps")
                guidance_scale = gr.Slider(0.1, 15.0, value=4.0, step=0.1, label="Guidance Scale")
            with gr.Row():
                true_cfg_scale = gr.Slider(0.1, 10.0, value=4.0, step=0.1, label="True CFG Scale")
                image_guidance_scale = gr.Slider(0.1, 10.0, value=4.0, step=0.1, label="Image Guidance Scale")
            seed = gr.Textbox(label="Seed", value="", placeholder="Optional integer")
            submit = gr.Button("Edit", variant="primary")

        with gr.Column():
            output_image = gr.Image(type="pil", label="Output Image")
            output_meta = gr.JSON(label="Response Metadata")

    submit.click(
        fn=_edit_image,
        inputs=[
            input_image,
            prompt,
            negative_prompt,
            steps,
            guidance_scale,
            true_cfg_scale,
            image_guidance_scale,
            seed,
        ],
        outputs=[output_image, output_meta],
    )

    refresh_health.click(
        fn=_load_health,
        inputs=[],
        outputs=[health_meta],
    )

    demo.load(
        fn=_load_health,
        inputs=[],
        outputs=[health_meta],
    )


if __name__ == "__main__":
    demo.launch(server_name=GRADIO_SERVER_NAME, server_port=GRADIO_SERVER_PORT)
