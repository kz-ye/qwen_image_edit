# Git Submission Notes

## Suggested Commit Title

```text
feat: consolidate qwen image edit service onto comfyui gguf backend
```

## Suggested Commit Message

```text
feat: consolidate qwen image edit service onto comfyui gguf backend

- remove the deprecated diffusers execution path
- simplify the FastAPI backend to a ComfyUI-only proxy model
- make docker compose default to the Qwen GGUF runtime
- trim Python dependencies to the API and UI surface only
- update environment templates and deployment documentation
- document the validated end-to-end GGUF test case
```

## Review Summary

This change turns the repository from a mixed experimental setup into a single production-oriented deployment path:

- `FastAPI` remains the stable HTTP interface
- `ComfyUI + ComfyUI-GGUF` becomes the only inference runtime
- `Qwen Image Edit 2511 GGUF` becomes the only maintained model family

## Recommended Files To Review In PR

- [app/main.py](app/main.py)
- [docker-compose.yml](docker-compose.yml)
- [requirements.txt](requirements.txt)
- [README.md](README.md)
- [TEST_CASE.md](TEST_CASE.md)

## Recommended Verification Checklist

- `docker compose config`
- `python3 -m py_compile app/main.py app/gradio_app.py`
- `curl http://127.0.0.1:8000/health`
- run the curl example in [TEST_CASE.md](TEST_CASE.md)
