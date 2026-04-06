# Qwen Image Edit GGUF 服务

[English README](README.md)

这是一个面向局域网部署的 `Qwen Image Edit 2511 GGUF` 图像编辑服务，采用：

- `FastAPI` 提供稳定的 HTTP API
- `ComfyUI + ComfyUI-GGUF` 负责实际推理
- `Docker Compose` 负责整体编排
- `Gradio` 提供本地手工测试页面

当前仓库只保留 `ComfyUI GGUF` 这一条执行链路，旧的 `diffusers` 路线已经移除。

## 功能特性

- 提供 `POST /v1/image/edit` 图像编辑接口
- 支持 Docker Compose 一键部署
- 提供本地 Gradio 页面用于上传图片和测试
- 支持单图与多图请求
- 已验证 `qwen_edit_2511_gguf_q4` 可在 `RTX 4070 Ti SUPER 16GB` 上运行

## 环境要求

- Ubuntu 或其他支持 Docker 的 Linux 系统
- 可正常执行 `nvidia-smi` 的 NVIDIA GPU 环境
- 已安装并配置 `NVIDIA Container Toolkit`
- 已安装 Docker 与 Docker Compose
- 能访问 Hugging Face，或者自行准备模型文件

建议最低配置：

- GPU：`16GB VRAM` 或更高
- 内存：`32GB RAM` 或更高
- 磁盘：至少 `30GB` 可用空间

## 架构说明

- `qwen-image-edit`
  FastAPI 服务，对外提供 `POST /v1/image/edit` 与 `GET /health`
- `qwen-image-edit-comfy`
  ComfyUI 运行时，负责 GGUF 工作流执行
- `qwen-image-edit-ui`
  本地 Gradio 测试页面

入口地址：

- `FastAPI API`：`http://127.0.0.1:8000`
- `ComfyUI 网页界面`：`http://127.0.0.1:8188`
- `Gradio 测试页面`：`http://127.0.0.1:7860`

请求流程：

1. 客户端将图片上传到 `FastAPI`
2. `FastAPI` 将输入图片写入 `data/inputs`
3. `FastAPI` 把图片上传到 `ComfyUI`
4. `FastAPI` 按当前请求参数动态修改工作流
5. `ComfyUI` 执行 Qwen GGUF 工作流
6. `FastAPI` 拉回结果并写入 `data/outputs`

## 工作流扩展性

当前项目其实已经支持标准的 `ComfyUI` 可视化工作流模式：

- 你可以打开 `ComfyUI` 的网页界面进行节点拖拽编辑
- 可以增加节点、修改连线、调整参数
- 也可以按你在视频里常见的方式，搭建另一套新的图像工作流

需要区分的关键点是：

- `ComfyUI` 可视化工作流，主要是给人手工编辑和调试用
- 当前 `FastAPI` 服务端，实际调用的是一份固定的 API 工作流：
  [config/comfy/workflows/qwen_image_edit_2511_gguf.json](config/comfy/workflows/qwen_image_edit_2511_gguf.json)

这意味着：

- 你在 `ComfyUI` 里改了节点图，不会自动让当前 HTTP 服务直接识别并使用
- 如果你在 `ComfyUI` 里做出了一套新的工作流，这个项目是可以继续扩展去支持它的
- 常见做法是：
  1. 先在 `ComfyUI` 里可视化搭建和验证
  2. 再导出成可供程序调用的 API workflow JSON
  3. 最后修改后端映射，或者新增 endpoint / profile，让 `FastAPI` 也能把它作为服务提供出去

所以，这个仓库已经兼容“拖拽式 `ComfyUI` 工作流”的使用方式；只是为了服务稳定性，当前默认对外暴露的是一份固定、可控的 API 工作流。

## 快速开始

### 1. 克隆仓库

```bash
git clone <你的仓库地址>
cd <仓库目录>
```

### 2. 创建本地配置

```bash
cp .env.example .env
```

如果你的机器需要代理，请编辑 `.env`，填写：

- `BUILD_HTTP_PROXY`
- `BUILD_HTTPS_PROXY`
- `BUILD_ALL_PROXY`
- `RUNTIME_HTTP_PROXY`
- `RUNTIME_HTTPS_PROXY`
- `RUNTIME_ALL_PROXY`

如果不需要代理，保持为空即可。

### 3. 下载默认模型文件

```bash
bash scripts/download_models.sh
```

该脚本会下载以下 3 个已验证文件：

- `data/comfy/models/unet/qwen-image-edit-2511-Q4_K_S.gguf`
- `data/comfy/models/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors`
- `data/comfy/models/vae/qwen_image_vae.safetensors`

### 4. 构建并启动

```bash
docker compose build
docker compose up -d
```

### 5. 检查服务健康状态

```bash
curl -sS http://127.0.0.1:8000/health
```

预期关键字段：

- `"status": "ok"`
- `"backend_type": "comfyui_gguf"`
- `"workflow_ready": true`
- `"gguf_model_file": "qwen-image-edit-2511-Q4_K_S.gguf"`

### 6. 打开本地测试页面

```text
http://127.0.0.1:7860
```

### 7. 打开 ComfyUI

如果你希望直接查看或编辑可视化节点工作流，请打开：

```text
http://127.0.0.1:8188
```

这个页面就是 `ComfyUI` 的节点拖拽编辑界面。需要注意的是，当前 HTTP 服务仍然默认调用仓库中配置好的那份 API workflow。

## 支持的 Profile

- `qwen_edit_2511_gguf_q4`
  默认推荐配置，已在 `RTX 4070 Ti SUPER 16GB` 实机验证。
- `qwen_edit_2511_gguf_q5`
  更高质量，但显存压力也更高。

## API 示例

### 健康检查

```bash
curl -sS http://127.0.0.1:8000/health
```

### 最小编辑请求

```bash
curl -sS -X POST http://127.0.0.1:8000/v1/image/edit \
  -F 'prompt=Turn this image into a polished cinematic scene with better contrast and cleaner details' \
  -F 'images=@./example.png' \
  -F 'response_format=url'
```

更多请求方式见 [REQUEST_EXAMPLES.md](REQUEST_EXAMPLES.md)。

## 已验证结果

当前仓库已经完成过一次真实的端到端 GGUF 推理验证：

- profile：`qwen_edit_2511_gguf_q4`
- steps：`12`
- 单次耗时：约 `173 秒`
- 输出文件：`data/outputs/dab73f7a0b094217b9c6d2b4c1e7e0a9.png`

示例响应：

```json
{
  "id": "dab73f7a0b094217b9c6d2b4c1e7e0a9",
  "backend_type": "comfyui_gguf",
  "model_profile": "qwen_edit_2511_gguf_q4",
  "model_id": "unsloth/Qwen-Image-Edit-2511-GGUF",
  "image_url": "/outputs/dab73f7a0b094217b9c6d2b4c1e7e0a9.png",
  "output_filename": "dab73f7a0b094217b9c6d2b4c1e7e0a9.png",
  "prompt_id": "954ca77d-0399-4233-a9f3-97ce96a57c17"
}
```

完整测试过程见 [TEST_CASE.md](TEST_CASE.md)。

## 仓库结构

- [docker-compose.yml](docker-compose.yml)
- [Dockerfile](Dockerfile)
- [Dockerfile.comfyui](Dockerfile.comfyui)
- [app/main.py](app/main.py)
- [app/gradio_app.py](app/gradio_app.py)
- [config/comfy/workflows/qwen_image_edit_2511_gguf.json](config/comfy/workflows/qwen_image_edit_2511_gguf.json)
- [scripts/download_models.sh](scripts/download_models.sh)
- [CONFIGURATION_TEMPLATES.md](CONFIGURATION_TEMPLATES.md)
- [REQUEST_EXAMPLES.md](REQUEST_EXAMPLES.md)
- [TEST_CASE.md](TEST_CASE.md)
- [COMFYUI_WORKFLOW_SETUP.md](COMFYUI_WORKFLOW_SETUP.md)
- [GGUF_BACKEND_ARCHITECTURE.md](GGUF_BACKEND_ARCHITECTURE.md)

## 常用运维命令

修改 `.env` 后重建：

```bash
docker compose up -d --force-recreate
```

查看服务状态：

```bash
docker ps --format '{{.Names}} {{.Status}} {{.Image}}'
```

查看日志：

```bash
docker logs --tail 200 qwen-image-edit
docker logs --tail 200 qwen-image-edit-comfy
```

## 注意事项

- API 返回里保留了 `backend_type` 字段以保持兼容，但当前固定为 `comfyui_gguf`
- `ComfyUI` 启动时可能出现与 `torchaudio` 相关的音频节点告警，这不影响图像编辑主链路
- 容器输出的文件可能属主为 `root`，如果你有后续清理或同步需求，建议统一整理权限

## 相关文档

- 配置模板：[CONFIGURATION_TEMPLATES.md](CONFIGURATION_TEMPLATES.md)
- 请求示例：[REQUEST_EXAMPLES.md](REQUEST_EXAMPLES.md)
- 工作流说明：[COMFYUI_WORKFLOW_SETUP.md](COMFYUI_WORKFLOW_SETUP.md)
- 架构说明：[GGUF_BACKEND_ARCHITECTURE.md](GGUF_BACKEND_ARCHITECTURE.md)
- 提交说明：[GIT_SUBMISSION_NOTES.md](GIT_SUBMISSION_NOTES.md)
