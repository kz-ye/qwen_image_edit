# Project Architecture And Deployment Summary

## Purpose

This document summarizes the architecture, startup flow, verification method, deployment findings, and practical lessons learned from attempting to deploy a Dockerized LAN-accessible Python service for `Qwen Image Edit` in this repository.

The goal of the original project was:

- Deploy a quantized `Qwen Image Edit` service in the current directory
- Use Docker for packaging and runtime
- Expose a Python HTTP service for LAN access
- Allow later integration through HTTP requests from another local-network service such as OpenClaw

## Current Repository Structure

The repository was organized into the following components:

- `docker-compose.yml`
  Defines the containerized service, runtime environment, GPU exposure, network mode, and volume mapping.
- `Dockerfile`
  Builds the runtime image with CUDA, Python, PyTorch, diffusers, bitsandbytes, and FastAPI service code.
- `requirements.txt`
  Python dependency manifest for the inference service.
- `.env.example`
  Runtime defaults for service port, model selection, proxy, and inference options.
- `app/main.py`
  FastAPI application, model loading logic, inference entrypoint, static file exposure, and request serialization.
- `README.md`
  Usage notes, hardware guidance, HTTP contract, and deployment instructions.
- `.gitignore`
  Excludes local virtual environment, Hugging Face cache, outputs, inputs, and secrets.
- `data/hf-cache/`
  Hugging Face model cache directory mounted into the container.
- `data/inputs/`
  Uploaded input images stored on disk.
- `data/outputs/`
  Generated output images stored on disk.

## Service Architecture

The service architecture is:

- Docker container with NVIDIA CUDA runtime
- Python FastAPI application
- Diffusers-based Qwen image editing pipeline
- GPU-backed inference on a single RTX 4070 Ti SUPER 16GB
- Local persistent Hugging Face cache and output directories
- HTTP API exposed for LAN use

### Request Flow

1. Container starts and launches Uvicorn.
2. FastAPI application enters startup lifecycle.
3. Model preload is attempted if `PRELOAD_MODEL=true`.
4. Once model load completes, the service exposes:
   - `GET /health`
   - `POST /v1/image/edit`
5. Requests are serialized with an internal async lock to avoid concurrent GPU contention.

### Runtime Data Layout

- Input images are saved under `data/inputs/`
- Generated images are saved under `data/outputs/`
- Model files are cached under `data/hf-cache/`

## Startup Procedure

### Standard Startup

```bash
cp .env.example .env
docker compose build
docker compose up -d
```

### Recommended Startup On This Host

Because this host requires a local proxy for some external services, the effective startup command is:

```bash
HTTP_PROXY=http://127.0.0.1:7890 \
HTTPS_PROXY=http://127.0.0.1:7890 \
ALL_PROXY=http://127.0.0.1:7890 \
NO_PROXY=localhost,127.0.0.1 \
docker compose up -d --build
```

### Recreate Without Rebuild

```bash
HTTP_PROXY=http://127.0.0.1:7890 \
HTTPS_PROXY=http://127.0.0.1:7890 \
ALL_PROXY=http://127.0.0.1:7890 \
NO_PROXY=localhost,127.0.0.1 \
docker compose up -d --no-build --force-recreate
```

## Verification Procedure

The correct verification sequence for this class of service is:

1. Confirm host GPU availability
2. Confirm container state
3. Inspect service logs
4. Check model cache growth
5. Probe HTTP health endpoint

### Recommended Commands

Verify GPU:

```bash
nvidia-smi
```

Verify container status:

```bash
docker ps --format '{{.Names}} {{.Status}} {{.Image}}'
```

Inspect service logs:

```bash
docker logs --tail 200 qwen-image-edit
```

Check model cache usage:

```bash
du -sh data/hf-cache
```

Probe health endpoint:

```bash
curl http://127.0.0.1:8000/health
```

## Actual Deployment Outcome

### Hardware Confirmation

The host GPU was verified as:

- `NVIDIA GeForce RTX 4070 Ti SUPER`
- `16376 MiB` VRAM
- Driver `590.48.01`

### Build Status

The service image was successfully built after resolving network, compiler, and runtime dependency issues.

### Download Status

The Hugging Face model files were successfully downloaded into `data/hf-cache/`.

### Final Runtime Status

The service did not become operational.

The blocking issue is not networking, Docker, CUDA exposure, or Python packaging. The final blocker is GPU memory exhaustion during model materialization at startup.

The tested deployment path reached the point where:

- pipeline components began loading
- checkpoint shards loaded
- quantized weights were processed
- model materialization entered the final GPU allocation stage

At that point the process failed repeatedly with `torch.OutOfMemoryError`.

### Final Technical Conclusion

The specific deployment route:

- `Qwen/Qwen-Image-Edit-2511`
- community 4bit quantized derivative
- diffusers + transformers + bitsandbytes
- Dockerized Python HTTP service

is not viable on this host GPU as a stable always-on inference service.

In practice, the 16GB card is insufficient for this model implementation, even after suppressing transient allocator warmup spikes.

## Problems Encountered And Resolutions

### 1. Host Python Environment Constraint

Constraint:

- The host system Python environment must not be modified.

Observed condition:

- `python3 -m venv .venv` failed because the host lacked `python3-venv`.

Resolution:

- Did not install host packages.
- Preserved the Docker-first deployment model.

### 2. GitHub Dependency Fetch Failure

Observed condition:

- `git+https://github.com/huggingface/diffusers.git` timed out during container build.

Resolution:

- Replaced GitHub source dependency with a PyPI-based `diffusers` package requirement.

### 3. Docker Buildx / Containerd Export Lock

Observed condition:

- `docker compose build` repeatedly stalled or failed while exporting the final image.

Resolution:

- Switched to classic `docker build` to avoid buildx/containerd export lock behavior.

### 4. Proxy Reachability From Container

Observed condition:

- Container could not reach a proxy exposed only on host loopback.

Resolution:

- Switched runtime and build networking to `host` mode.
- Standardized on `127.0.0.1:7890` from the container’s perspective.

### 5. SOCKS Proxy Compatibility

Observed condition:

- `httpx` failed because `ALL_PROXY=socks5://...` required `socksio`.

Resolution:

- Standardized proxy configuration to HTTP instead of SOCKS.

### 6. Missing Toolchain For Triton / Bitsandbytes

Observed conditions:

- Missing C compiler
- Missing Python development headers

Resolution:

- Added `build-essential`
- Added `python3-dev`

### 7. Diffusers Warmup Memory Spike

Observed condition:

- The pipeline startup performed a transient allocator warmup that caused a large VRAM spike.

Resolution:

- Disabled diffusers allocator warmup in the application layer.

### 8. Transformers Warmup Memory Spike

Observed condition:

- Transformers introduced an additional warmup allocation path.

Resolution:

- Disabled transformers allocator warmup in the application layer.

### 9. Final Materialization OOM

Observed condition:

- Even after disabling warmups, the model still failed during real GPU materialization.
- Remaining free VRAM was effectively exhausted.

Resolution:

- No viable fix within the current hardware envelope for this model route.

## Operational Lessons For Future Similar Projects

### Validate Real Loadability, Not Marketing Labels

Do not treat `4bit` or `quantized` as proof that a model fits into a given GPU.

For multimodal image editing pipelines, total runtime memory often includes:

- text encoder
- visual encoder
- VAE
- scheduler-related state
- quantization wrappers
- temporary materialization copies

The only reliable metric is successful end-to-end startup on the actual target GPU.

### Separate The Following Failure Classes

When debugging startup, distinguish between:

- dependency download failures
- runtime dependency failures
- allocator warmup spikes
- real steady-state model memory requirements

Each class has different remedies.

### Treat Proxy Topology As A First-Class Deployment Concern

For Linux hosts:

- host loopback and container loopback are different unless `host` networking is used
- HTTP and SOCKS support differ across libraries
- proxy assumptions must be validated with actual runtime tools

### Prefer Explicit Build Paths When Compose Build Is Unstable

If `docker compose build` behaves unpredictably due to buildx or containerd locking, use:

- `docker build` for image production
- `docker compose up --no-build` for service orchestration

This split is often more predictable in large GPU images.

### Validate Critical Runtime Imports Before Full Service Startup

Before attempting a full model-serving startup, validate these independently:

- `torch.cuda.is_available()`
- `import bitsandbytes`
- pipeline import
- lightweight `from_pretrained(...)` if feasible

This reduces debugging noise.

### Preload Improves First Request Latency But Delays Health Availability

If `PRELOAD_MODEL=true`, startup success depends on complete model load.

That means:

- HTTP health checks may fail until the model is fully loaded
- debugging becomes slower
- crash loops may prevent port binding entirely

For future projects, consider a lazy-load mode so infrastructure health and model readiness are reported separately.

### 16GB GPUs Require Conservative Model Selection

For large image-editing pipelines, a 16GB card may still be insufficient even with quantization.

For stable LAN services, prefer one of the following:

- smaller model families
- architectures with proven 16GB fit
- explicit CPU/disk offload strategies confirmed in practice
- 24GB+ GPUs for heavier multimodal pipelines

## Recommended Next Step

This repository’s infrastructure is reusable, but the selected model path is not suitable for the host GPU.

For future work on this machine, the recommended next step is:

- keep the existing Docker + FastAPI + LAN HTTP structure
- replace the model with a smaller image editing pipeline that is known to fit in 16GB VRAM

