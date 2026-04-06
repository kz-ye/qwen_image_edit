# Error Handling Log

## Scope

This document records the concrete failures encountered during deployment of the Dockerized `Qwen Image Edit` service in this repository, together with the corrective actions taken and their outcomes.

The purpose of this file is to serve as a reusable troubleshooting record for future local inference-service projects on this machine.

## Host Environment Notes

- Host OS: Ubuntu
- Host GPU: `NVIDIA GeForce RTX 4070 Ti SUPER`
- Verified VRAM: `16376 MiB`
- Driver: `590.48.01`
- Local proxy available on host: `127.0.0.1:7890`
- Host Python environment must not be modified

## Error Log

### Error 1: Host Virtual Environment Creation Failed

Context:

- A local `.venv` was considered for host-side Python safety.

Observed error:

- `python3 -m venv .venv` failed because `ensurepip` was unavailable.
- The host was missing `python3-venv`.

Action taken:

- Did not install system packages.
- Preserved the host Python environment unchanged.
- Kept the deployment entirely Docker-based.

Outcome:

- Constraint preserved successfully.
- Host-side Python verification remained intentionally minimal.

### Error 2: Diffusers GitHub Dependency Timed Out

Context:

- Initial dependency list pulled `diffusers` from GitHub.

Observed error:

- Git clone timed out and failed during Docker build.

Action taken:

- Replaced the GitHub dependency with `diffusers>=0.35.1` from PyPI.

Outcome:

- Build no longer depended on GitHub source retrieval.
- Python dependency installation became more reliable.

### Error 3: Docker Compose Build Hung During Image Export

Context:

- `docker compose build` completed dependency installation but failed late in the build pipeline.

Observed error:

- containerd/buildx export lock behavior prevented final image creation.

Action taken:

- Switched from `docker compose build` to classic `docker build`.

Outcome:

- Final images were built successfully.
- Build stability improved materially.

### Error 4: Proxy Address Was Not Reachable From Container

Context:

- The deployment required proxy access for Docker build, PyPI, and Hugging Face.

Observed error:

- Attempting to use a Docker bridge address for the proxy failed because the proxy only listened on host loopback.

Action taken:

- Switched build and runtime to `host` networking.
- Used `127.0.0.1:7890` as the effective proxy endpoint.

Outcome:

- Containerized network clients could reach the proxy.
- Build-time and run-time outbound access became functional.

### Error 5: SOCKS Proxy Configuration Broke HTTPX

Context:

- `ALL_PROXY` was initially configured with a `socks5://` URL.

Observed error:

- HTTPX raised an import error because `socksio` was not installed.

Action taken:

- Changed `ALL_PROXY` to an HTTP proxy URL.

Outcome:

- Hugging Face client initialization progressed successfully.

### Error 6: Missing C Compiler In Container

Context:

- Triton and bitsandbytes required local compilation steps during import.

Observed error:

- Runtime failed with an error indicating no C compiler was available.

Action taken:

- Added `build-essential` to the image.

Outcome:

- Compiler-related failure was resolved.

### Error 7: Missing Python Development Headers

Context:

- After adding the compiler, Triton still failed during native compilation.

Observed error:

- `Python.h: No such file or directory`

Action taken:

- Added `python3-dev` to the image.

Outcome:

- `bitsandbytes` import became successful in a one-off validation container.

### Error 8: Diffusers Allocator Warmup Caused Startup OOM

Context:

- The service reached pipeline load but failed during early memory preparation.

Observed error:

- Diffusers attempted a large GPU warmup allocation, causing `torch.OutOfMemoryError`.

Action taken:

- Patched the application to disable diffusers allocator warmup.

Outcome:

- The original diffusers warmup spike was eliminated.
- Startup progressed further than before.

### Error 9: Transformers Allocator Warmup Caused Additional OOM

Context:

- After diffusers warmup was disabled, startup still failed.

Observed error:

- Transformers performed its own allocator warmup, again exceeding available VRAM.

Action taken:

- Patched the application to disable transformers allocator warmup.

Outcome:

- Startup progressed further than before.
- The failure shifted from warmup to real tensor materialization.

### Error 10: Final Model Materialization Exceeded VRAM

Context:

- After all network, dependency, compiler, and warmup issues were addressed, the service still failed at final load.

Observed error:

- Real model tensor materialization consumed nearly all VRAM.
- The process failed while attempting to allocate an additional small amount of memory.

Representative behavior:

- GPU usage reached roughly the full usable envelope of the 16GB card.
- Remaining free VRAM dropped to tens of MiB.
- Startup entered a restart loop.

Action taken:

- Repeated verification via logs, cache growth, and container lifecycle checks.
- Confirmed this was not a transient download or import failure.

Outcome:

- Final root cause identified as insufficient VRAM for this specific model route.
- No reliable code-only or container-only workaround was found for this host GPU.

## Validation Actions Performed

The following targeted validation steps were used during troubleshooting:

- Verified GPU identity and VRAM using `nvidia-smi`
- Verified proxy reachability using `curl` through the local proxy
- Verified container runtime behavior through `docker ps`
- Verified startup failures through `docker logs`
- Verified active Hugging Face download progress through `du -sh data/hf-cache`
- Verified low-level quantization stack readiness through one-off `bitsandbytes` import tests in a GPU-enabled container

## Effective Remedies

The following remedies were effective and should be retained as standard patterns:

- Prefer PyPI-hosted dependencies over live Git source during Docker builds
- Use explicit host proxy configuration when outbound access is unstable
- Use `host` networking on Linux when a proxy only listens on `127.0.0.1`
- Switch to classic `docker build` if buildx export becomes unstable
- Include `build-essential` and `python3-dev` when Triton or bitsandbytes may compile native code
- Validate critical imports in a one-off container before debugging full service startup
- Differentiate warmup OOM from real steady-state model OOM

## Non-Effective Remedies For The Final Problem

The following actions improved earlier stages but did not solve the final runtime blocker:

- Quantized 4bit model selection by itself
- CPU offload enabled after pipeline creation
- Disabling diffusers warmup
- Disabling transformers warmup

These changes removed transient allocation spikes, but they did not reduce the final required memory footprint enough for this GPU.

## Final Root Cause

The deployment failed because the selected `Qwen Image Edit` quantized pipeline still requires more practical GPU memory at load time than is available on an RTX 4070 Ti SUPER 16GB in this runtime path.

This was confirmed only after:

- dependency issues were resolved
- proxy configuration was corrected
- compiler prerequisites were added
- bitsandbytes import was validated
- model files were fully downloaded
- transient warmup spikes were disabled

At that point, the remaining blocker was genuine model memory pressure rather than infrastructure misconfiguration.

## Recommended Handling For Future Similar Deployments

When deploying a new local GPU service of similar complexity, use the following order:

1. Verify GPU and driver state.
2. Verify outbound connectivity and proxy topology.
3. Build image with explicit compiler and Python development prerequisites.
4. Validate quantization/runtime imports in an isolated test container.
5. Download model artifacts and confirm cache growth.
6. Distinguish warmup OOM from real model-fit OOM.
7. Stop early if the model cannot materialize within the target GPU envelope.

This order minimizes wasted time and avoids conflating infrastructure faults with model-fit faults.
