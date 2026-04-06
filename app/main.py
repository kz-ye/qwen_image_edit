import asyncio
import base64
import copy
import io
import json
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps


HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
BACKEND_TYPE = "comfyui_gguf"
MODEL_PROFILE = os.getenv("MODEL_PROFILE", "qwen_edit_2511_gguf_q4")
MODEL_ID_OVERRIDE = os.getenv("MODEL_ID", "").strip()
TORCH_DTYPE = os.getenv("TORCH_DTYPE", "float16").lower()
USE_CPU_OFFLOAD = os.getenv("USE_CPU_OFFLOAD", "true").lower() == "true"
USE_SEQUENTIAL_CPU_OFFLOAD = os.getenv("USE_SEQUENTIAL_CPU_OFFLOAD", "true").lower() == "true"
PRELOAD_MODEL = os.getenv("PRELOAD_MODEL", "false").lower() == "true"
MAX_INPUT_IMAGES = int(os.getenv("MAX_INPUT_IMAGES", "4"))
IMAGE_DEFAULT_STEPS = int(os.getenv("IMAGE_DEFAULT_STEPS", "20"))
IMAGE_MAX_STEPS = int(os.getenv("IMAGE_MAX_STEPS", "30"))
INPUT_DIR = Path(os.getenv("INPUT_DIR", "/data/inputs"))
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "/data/outputs"))
GPU_MAX_MEMORY = os.getenv("GPU_MAX_MEMORY", "10GiB")
CPU_MAX_MEMORY = os.getenv("CPU_MAX_MEMORY", "26GiB")
COMFYUI_BASE_URL = os.getenv("COMFYUI_BASE_URL", "http://127.0.0.1:8188").rstrip("/")
COMFYUI_WORKFLOW_PATH = Path(
    os.getenv(
        "COMFYUI_WORKFLOW_PATH",
        "/app/config/comfy/workflows/qwen_image_edit_2511_gguf.json",
    )
)
COMFYUI_POLL_INTERVAL_SECONDS = float(os.getenv("COMFYUI_POLL_INTERVAL_SECONDS", "2.0"))
COMFYUI_TIMEOUT_SECONDS = float(os.getenv("COMFYUI_TIMEOUT_SECONDS", "1800"))
GGUF_MODEL_FILE = os.getenv("GGUF_MODEL_FILE", "qwen-image-edit-2511-Q4_K_S.gguf").strip()
GGUF_CLIP_FILE = os.getenv("GGUF_CLIP_FILE", "qwen_2.5_vl_7b_fp8_scaled.safetensors").strip()
GGUF_VAE_FILE = os.getenv("GGUF_VAE_FILE", "qwen_image_vae.safetensors").strip()

INPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


MODEL_PROFILES: Dict[str, Dict[str, Any]] = {
    "qwen_edit_2511_gguf_q4": {
        "label": "Qwen Image Edit 2511 GGUF Q4",
        "model_id": "unsloth/Qwen-Image-Edit-2511-GGUF",
        "pipeline": "qwen_edit_gguf",
        "supports_multi_image": True,
        "recommended_dtype": "float16",
        "notes": "Recommended default for RTX 4070 Ti SUPER 16GB and similar hosts.",
    },
    "qwen_edit_2511_gguf_q5": {
        "label": "Qwen Image Edit 2511 GGUF Q5",
        "model_id": "unsloth/Qwen-Image-Edit-2511-GGUF",
        "pipeline": "qwen_edit_gguf",
        "supports_multi_image": True,
        "recommended_dtype": "float16",
        "notes": "Higher quality profile with increased VRAM pressure.",
    },
}

if MODEL_PROFILE not in MODEL_PROFILES:
    raise RuntimeError(
        f"Unsupported MODEL_PROFILE={MODEL_PROFILE}. "
        f"Supported profiles: {', '.join(sorted(MODEL_PROFILES))}"
    )

ACTIVE_PROFILE = MODEL_PROFILES[MODEL_PROFILE]
ACTIVE_MODEL_ID = MODEL_ID_OVERRIDE or ACTIVE_PROFILE["model_id"]


@dataclass
class LoadedInputImage:
    image: Image.Image
    filename: str
    input_path: Path


@dataclass
class EditResult:
    image: Image.Image
    metadata: Dict[str, Any]


class ComfyUIGGUFBackendManager:
    def __init__(self) -> None:
        self._manifest: Optional[Dict[str, Any]] = None
        self._manifest_lock = asyncio.Lock()
        self._infer_lock = asyncio.Lock()

    async def prepare(self) -> None:
        await self._load_manifest()
        if PRELOAD_MODEL:
            await self.health_details()

    async def _load_manifest(self) -> Dict[str, Any]:
        if self._manifest is not None:
            return self._manifest

        async with self._manifest_lock:
            if self._manifest is not None:
                return self._manifest

            manifest = await asyncio.to_thread(self._read_manifest)
            self._manifest = manifest
            return manifest

    def _read_manifest(self) -> Dict[str, Any]:
        if not COMFYUI_WORKFLOW_PATH.exists():
            raise RuntimeError(f"ComfyUI workflow file does not exist: {COMFYUI_WORKFLOW_PATH}")

        manifest = json.loads(COMFYUI_WORKFLOW_PATH.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise RuntimeError("ComfyUI workflow manifest must be a JSON object.")

        prompt_graph = manifest.get("prompt")
        api_config = manifest.get("api", {})
        if not isinstance(prompt_graph, dict):
            raise RuntimeError("ComfyUI workflow manifest must contain a 'prompt' object.")
        if not isinstance(api_config, dict):
            raise RuntimeError("ComfyUI workflow manifest 'api' must be a JSON object.")

        patches = api_config.get("patches", {})
        if not isinstance(patches, dict):
            raise RuntimeError("ComfyUI workflow manifest 'api.patches' must be a JSON object.")

        manifest.setdefault("name", COMFYUI_WORKFLOW_PATH.stem)
        manifest.setdefault("api", {})
        manifest["api"].setdefault("patches", patches)
        manifest["api"].setdefault("poll_interval_seconds", COMFYUI_POLL_INTERVAL_SECONDS)
        manifest["api"].setdefault("timeout_seconds", COMFYUI_TIMEOUT_SECONDS)
        manifest["api"].setdefault("required_patches", [])
        return manifest

    async def health_details(self) -> Dict[str, Any]:
        manifest = await self._load_manifest()
        details: Dict[str, Any] = {
            "preloaded": False,
            "comfyui_base_url": COMFYUI_BASE_URL,
            "comfyui_workflow_path": str(COMFYUI_WORKFLOW_PATH),
            "workflow_name": manifest.get("name"),
            "workflow_ready": self._workflow_ready(manifest),
            "gguf_model_file": GGUF_MODEL_FILE,
            "gguf_clip_file": GGUF_CLIP_FILE or None,
            "gguf_vae_file": GGUF_VAE_FILE or None,
        }

        try:
            upstream = await asyncio.to_thread(self._fetch_comfy_health)
        except Exception as exc:
            details["upstream_status"] = "unavailable"
            details["upstream_error"] = str(exc)
            return details

        details["upstream_status"] = "ok"
        details["upstream"] = upstream
        return details

    def _fetch_comfy_health(self) -> Dict[str, Any]:
        with httpx.Client(timeout=10.0) as client:
            features_resp = client.get(f"{COMFYUI_BASE_URL}/features")
            features_resp.raise_for_status()
            features = features_resp.json()

            system_resp = client.get(f"{COMFYUI_BASE_URL}/system_stats")
            system_resp.raise_for_status()
            system_stats = system_resp.json()

        return {
            "features": features,
            "system_stats": system_stats,
        }

    async def run_edit(
        self,
        images: List[LoadedInputImage],
        prompt: str,
        negative_prompt: str,
        steps: int,
        guidance_scale: float,
        true_cfg_scale: float,
        image_guidance_scale: float,
        seed: Optional[int],
    ) -> EditResult:
        manifest = await self._load_manifest()
        if not self._workflow_ready(manifest):
            raise HTTPException(
                status_code=503,
                detail=(
                    "The ComfyUI workflow manifest is incomplete. "
                    "Populate config/comfy/workflows/qwen_image_edit_2511_gguf.json with "
                    "an exported API workflow and patch mappings."
                ),
            )

        async with self._infer_lock:
            return await asyncio.to_thread(
                self._run_comfy_inference,
                manifest,
                images,
                prompt,
                negative_prompt,
                steps,
                guidance_scale,
                true_cfg_scale,
                image_guidance_scale,
                seed,
            )

    def _run_comfy_inference(
        self,
        manifest: Dict[str, Any],
        images: List[LoadedInputImage],
        prompt: str,
        negative_prompt: str,
        steps: int,
        guidance_scale: float,
        true_cfg_scale: float,
        image_guidance_scale: float,
        seed: Optional[int],
    ) -> EditResult:
        api = manifest["api"]
        prompt_graph = copy.deepcopy(manifest["prompt"])
        uploads = self._upload_images(images)
        placeholder_uploads = self._ensure_optional_input_uploads(api.get("patches", {}), uploads)

        patch_values: Dict[str, Any] = {
            "prompt": prompt,
            "negative_prompt": negative_prompt or "",
            "steps": steps,
            "guidance_scale": guidance_scale,
            "true_cfg_scale": true_cfg_scale,
            "image_guidance_scale": image_guidance_scale,
            "seed": seed if seed is not None else 0,
            "input_image_1": uploads[0]["name"] if uploads else "",
            "gguf_model_file": GGUF_MODEL_FILE,
            "clip_file": GGUF_CLIP_FILE,
            "vae_file": GGUF_VAE_FILE,
        }
        for index in range(1, len(uploads)):
            patch_values[f"input_image_{index + 1}"] = uploads[index]["name"]
        for patch_key, upload_name in placeholder_uploads.items():
            patch_values[patch_key] = upload_name

        self._apply_patches(prompt_graph, api.get("patches", {}), patch_values)
        self._validate_required_patches(api.get("required_patches", []), api.get("patches", {}))

        prompt_id = self._submit_prompt(prompt_graph)
        history = self._wait_for_completion(prompt_id, api)
        image_payload = self._extract_output_image(history, api)
        output_image = self._download_output_image(image_payload)

        metadata = {
            "prompt_id": prompt_id,
            "workflow_name": manifest.get("name"),
            "workflow_path": str(COMFYUI_WORKFLOW_PATH),
            "comfyui_base_url": COMFYUI_BASE_URL,
            "comfyui_output": image_payload,
        }
        return EditResult(image=output_image, metadata=metadata)

    def _upload_images(self, images: List[LoadedInputImage]) -> List[Dict[str, Any]]:
        uploaded: List[Dict[str, Any]] = []
        with httpx.Client(timeout=120.0) as client:
            for image in images:
                files = {
                    "image": (image.filename, image.input_path.read_bytes(), "image/png"),
                }
                data = {"type": "input", "overwrite": "true"}
                response = client.post(f"{COMFYUI_BASE_URL}/upload/image", data=data, files=files)
                response.raise_for_status()
                payload = response.json()
                if "name" not in payload:
                    raise RuntimeError("ComfyUI upload response did not include an image name.")
                uploaded.append(payload)
        return uploaded

    def _ensure_optional_input_uploads(
        self,
        patches: Dict[str, Any],
        uploads: List[Dict[str, Any]],
    ) -> Dict[str, str]:
        placeholder_uploads: Dict[str, str] = {}
        image_patch_keys = sorted(
            (
                patch_key
                for patch_key in patches
                if patch_key.startswith("input_image_") and patch_key[len("input_image_") :].isdigit()
            ),
            key=lambda value: int(value[len("input_image_") :]),
        )

        for patch_key in image_patch_keys:
            image_index = int(patch_key[len("input_image_") :])
            if image_index <= len(uploads):
                continue
            if image_index == 1:
                continue

            payload = self._upload_placeholder_image(image_index)
            placeholder_uploads[patch_key] = payload["name"]

        return placeholder_uploads

    def _upload_placeholder_image(self, image_index: int) -> Dict[str, Any]:
        image = Image.new("RGB", (64, 64), color=(255, 255, 255))
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        buffer.seek(0)

        filename = f"placeholder_input_{image_index}.png"
        with httpx.Client(timeout=120.0) as client:
            files = {"image": (filename, buffer.getvalue(), "image/png")}
            data = {"type": "input", "overwrite": "true"}
            response = client.post(f"{COMFYUI_BASE_URL}/upload/image", data=data, files=files)
            response.raise_for_status()
            payload = response.json()
        if "name" not in payload:
            raise RuntimeError("ComfyUI placeholder upload response did not include an image name.")
        return payload

    @staticmethod
    def _apply_patches(prompt_graph: Dict[str, Any], patches: Dict[str, Any], values: Dict[str, Any]) -> None:
        for patch_key, patch_targets in patches.items():
            if patch_key not in values or values[patch_key] in {None, ""}:
                continue
            if not isinstance(patch_targets, list):
                raise RuntimeError(f"Workflow patch target for '{patch_key}' must be a list.")
            for target in patch_targets:
                if not isinstance(target, dict):
                    raise RuntimeError(f"Workflow patch target for '{patch_key}' must be an object.")
                node_id = str(target.get("node_id", "")).strip()
                input_name = str(target.get("input", "")).strip()
                if not node_id or not input_name:
                    raise RuntimeError(f"Workflow patch target for '{patch_key}' must include node_id and input.")
                if node_id not in prompt_graph:
                    raise RuntimeError(f"Workflow patch references missing node_id={node_id}.")
                prompt_graph[node_id].setdefault("inputs", {})
                prompt_graph[node_id]["inputs"][input_name] = values[patch_key]

    @staticmethod
    def _validate_required_patches(required_patches: List[Any], patches: Dict[str, Any]) -> None:
        for patch_name in required_patches:
            if patch_name not in patches or not patches[patch_name]:
                raise RuntimeError(
                    f"Workflow manifest is missing required patch mapping for '{patch_name}'."
                )

    def _submit_prompt(self, prompt_graph: Dict[str, Any]) -> str:
        payload = {"prompt": prompt_graph}
        with httpx.Client(timeout=60.0) as client:
            response = client.post(f"{COMFYUI_BASE_URL}/prompt", json=payload)
            if response.status_code >= 400:
                raise RuntimeError(
                    f"ComfyUI rejected the prompt with status={response.status_code}: {response.text}"
                )
            body = response.json()
        prompt_id = body.get("prompt_id")
        if not prompt_id:
            raise RuntimeError(f"ComfyUI did not return a prompt_id. Response: {body}")
        return prompt_id

    def _wait_for_completion(self, prompt_id: str, api: Dict[str, Any]) -> Dict[str, Any]:
        timeout_seconds = float(api.get("timeout_seconds", COMFYUI_TIMEOUT_SECONDS))
        poll_interval = float(api.get("poll_interval_seconds", COMFYUI_POLL_INTERVAL_SECONDS))
        deadline = time.monotonic() + timeout_seconds

        with httpx.Client(timeout=30.0) as client:
            while True:
                response = client.get(f"{COMFYUI_BASE_URL}/history/{prompt_id}")
                response.raise_for_status()
                history = response.json()
                if prompt_id in history:
                    prompt_history = history[prompt_id]
                    status = prompt_history.get("status", {})
                    if status.get("completed"):
                        return prompt_history
                    if status.get("status_str") == "error":
                        raise RuntimeError(f"ComfyUI workflow failed: {prompt_history}")

                if time.monotonic() >= deadline:
                    raise RuntimeError(f"Timed out waiting for ComfyUI prompt_id={prompt_id}")

                time.sleep(max(poll_interval, 0.2))

    @staticmethod
    def _extract_output_image(history: Dict[str, Any], api: Dict[str, Any]) -> Dict[str, Any]:
        outputs = history.get("outputs", {})
        output_node_id = str(api.get("output_node_id", "")).strip()

        if output_node_id:
            node_output = outputs.get(output_node_id, {})
            images = node_output.get("images", [])
            if images:
                return images[0]

        for node_output in outputs.values():
            images = node_output.get("images", [])
            if images:
                return images[0]

        raise RuntimeError(f"ComfyUI history did not contain any image outputs: {history}")

    def _download_output_image(self, image_payload: Dict[str, Any]) -> Image.Image:
        query = urlencode(
            {
                "filename": image_payload.get("filename", ""),
                "subfolder": image_payload.get("subfolder", ""),
                "type": image_payload.get("type", "output"),
            }
        )
        with httpx.Client(timeout=120.0) as client:
            response = client.get(f"{COMFYUI_BASE_URL}/view?{query}")
            response.raise_for_status()
        return _normalize_image(Image.open(io.BytesIO(response.content)))

    @staticmethod
    def _workflow_ready(manifest: Dict[str, Any]) -> bool:
        api = manifest.get("api", {})
        prompt_graph = manifest.get("prompt", {})
        patches = api.get("patches", {})
        output_node_id = str(api.get("output_node_id", "")).strip()
        required_patches = api.get("required_patches", [])

        if not prompt_graph or not output_node_id:
            return False
        for patch_name in required_patches:
            if patch_name not in patches or not patches[patch_name]:
                return False
        return True


app = FastAPI(title="Qwen Image Edit GGUF Service", version="4.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/outputs", StaticFiles(directory=str(OUTPUT_DIR)), name="outputs")

backend_manager = ComfyUIGGUFBackendManager()


@app.on_event("startup")
async def preload_model() -> None:
    await backend_manager.prepare()


@app.get("/health")
async def health() -> JSONResponse:
    backend_details = await backend_manager.health_details()
    status = "ok"
    if backend_details.get("upstream_status") != "ok" or not backend_details.get("workflow_ready", False):
        status = "degraded"

    return JSONResponse(
        {
            "status": status,
            "model_profile": MODEL_PROFILE,
            "model_label": ACTIVE_PROFILE["label"],
            "model_id": ACTIVE_MODEL_ID,
            "backend_type": BACKEND_TYPE,
            "backend_label": "ComfyUI GGUF Backend",
            "pipeline": ACTIVE_PROFILE["pipeline"],
            "dtype": TORCH_DTYPE,
            "cpu_offload": USE_CPU_OFFLOAD,
            "sequential_cpu_offload": USE_SEQUENTIAL_CPU_OFFLOAD,
            "max_input_images": MAX_INPUT_IMAGES,
            "gpu_max_memory": GPU_MAX_MEMORY,
            "cpu_max_memory": CPU_MAX_MEMORY,
            "supports_multi_image": ACTIVE_PROFILE["supports_multi_image"],
            "supported_profiles": {
                key: {
                    "label": value["label"],
                    "model_id": value["model_id"],
                    "pipeline": value["pipeline"],
                    "supports_multi_image": value["supports_multi_image"],
                }
                for key, value in MODEL_PROFILES.items()
            },
            **backend_details,
        }
    )


def _normalize_image(image: Image.Image) -> Image.Image:
    image = ImageOps.exif_transpose(image)
    if image.mode != "RGB":
        image = image.convert("RGB")
    return image


async def _load_uploads(files: List[UploadFile]) -> List[LoadedInputImage]:
    if not files:
        raise HTTPException(status_code=400, detail="At least one image is required.")
    if len(files) > MAX_INPUT_IMAGES:
        raise HTTPException(
            status_code=400,
            detail=f"Too many images. Max allowed: {MAX_INPUT_IMAGES}.",
        )

    images: List[LoadedInputImage] = []
    for file in files:
        if not file.content_type or not file.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail=f"Invalid file type: {file.filename}")
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail=f"Empty file: {file.filename}")

        filename = f"{uuid.uuid4().hex}_{Path(file.filename or 'input').name}"
        input_path = INPUT_DIR / filename
        input_path.write_bytes(content)

        image = Image.open(io.BytesIO(content))
        images.append(
            LoadedInputImage(
                image=_normalize_image(image),
                filename=filename,
                input_path=input_path,
            )
        )

    return images


@app.post("/v1/image/edit")
async def edit_image(
    prompt: str = Form(...),
    images: List[UploadFile] = File(...),
    negative_prompt: str = Form(" "),
    steps: int = Form(IMAGE_DEFAULT_STEPS),
    guidance_scale: float = Form(4.0),
    true_cfg_scale: float = Form(4.0),
    image_guidance_scale: Optional[float] = Form(None),
    seed: Optional[int] = Form(None),
    response_format: str = Form("url"),
):
    prompt = prompt.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Prompt cannot be empty.")
    if steps < 1 or steps > IMAGE_MAX_STEPS:
        raise HTTPException(
            status_code=400,
            detail=f"steps must be between 1 and {IMAGE_MAX_STEPS}.",
        )
    if response_format not in {"url", "base64"}:
        raise HTTPException(status_code=400, detail="response_format must be 'url' or 'base64'.")

    input_images = await _load_uploads(images)
    result = await backend_manager.run_edit(
        images=input_images,
        prompt=prompt,
        negative_prompt=negative_prompt,
        steps=steps,
        guidance_scale=guidance_scale,
        true_cfg_scale=true_cfg_scale,
        image_guidance_scale=image_guidance_scale if image_guidance_scale is not None else true_cfg_scale,
        seed=seed,
    )

    output_id = uuid.uuid4().hex
    output_filename = f"{output_id}.png"
    output_path = OUTPUT_DIR / output_filename
    result.image.save(output_path, format="PNG")

    response = {
        "id": output_id,
        "backend_type": BACKEND_TYPE,
        "model_profile": MODEL_PROFILE,
        "model_id": ACTIVE_MODEL_ID,
        "prompt": prompt,
        "negative_prompt": negative_prompt,
        "steps": steps,
        "guidance_scale": guidance_scale,
        "true_cfg_scale": true_cfg_scale,
        "image_guidance_scale": image_guidance_scale if image_guidance_scale is not None else true_cfg_scale,
        "seed": seed,
        "response_format": response_format,
        "image_url": f"/outputs/{output_filename}",
        "output_filename": output_filename,
        **result.metadata,
    }

    if response_format == "base64":
        buffer = io.BytesIO()
        result.image.save(buffer, format="PNG")
        response["image_base64"] = base64.b64encode(buffer.getvalue()).decode("utf-8")

    return JSONResponse(response)
