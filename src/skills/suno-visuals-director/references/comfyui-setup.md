# Local ComfyUI + Wan 2.2: Install and Bootstrap

Load this when `uv run "{skill-root}/scripts/comfyui_video.py" preflight --server {workflow.comfyui_server}` does not report `ready`. The pipeline is local and headless: ComfyUI's REST + WebSocket API on `127.0.0.1:8188`, no GUI, `0` Visuals credits.

## Hardware and OS

- **Windows + WSL2 (NVIDIA GPU):** WSL2 passes NVIDIA GPUs through via CUDA, so no Windows-side ComfyUI install is needed when WSL2 has free disk space (`>= 50 GB` for weights and cache). Check `nvidia-smi` inside WSL2 before installing.
- **Native Linux or Windows (NVIDIA):** same steps; point `--server` at the local daemon.
- **16–24 GB VRAM (RTX 3090 / 4080 / 4090 / 5090):** runs the official dual-14B FP8 Wan 2.2 I2V models (`wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors` and `wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors`, ~14.3 GB each) with ComfyUI's default `NORMAL_VRAM` offloading. Leave out `--highvram`: on a 24 GB card it keeps both 14B models resident and runs out of memory.
- **8–12 GB VRAM:** use `Wan 2.2 TI2V-5B` (one 5B model) or GGUF Q4/Q8 14B builds (`ComfyUI-GGUF`), with their model names passed to `comfyui_video.py`.

## Install requirements

- **PyTorch `>= 2.8` (`cu128` or newer, matching `nvidia-smi`):** current ComfyUI's bundled `comfy_kitchen` uses `list[int]` annotations in `@torch.library.custom_op`, and PyTorch 2.6 crashes at import with `ValueError: infer_schema(func): Parameter stride has unsupported type list[int]`.
- **Stock nodes only:** ComfyUI ships `CLIPLoader`, `VAELoader`, `UNETLoader`, `LoraLoaderModelOnly`, `ModelSamplingSD3`, `LoadImage`, `CLIPTextEncode`, `WanImageToVideo`, `WanFirstLastFrameToVideo`, `KSamplerAdvanced`, `VAEDecode`, `CreateVideo` and `SaveVideo`. Third-party video node packs are fragile and not needed.
- **No system `ffmpeg`:** `av` (PyAV) and `imageio-ffmpeg` in the ComfyUI venv cover H.264/AAC encoding, frame extraction, compositing and audio muxing.
- **Weights:** download the six `Comfy-Org/Wan_2.2_ComfyUI_Repackaged` files with `huggingface_hub` (`hf-xet` installed for fast chunked transfer) and symlink them from the Hugging Face cache into `~/ComfyUI/models/`, so they are stored once:
  - `text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors`
  - `vae/wan_2.1_vae.safetensors`
  - `loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors`
  - `loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors`
  - `diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors`
  - `diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors`

## Bootstrap

ComfyUI is a separate long-running app, not a skill script: it has no PEP 723 header, so its packages go into its own venv through `uv pip`.

```bash
git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git ~/ComfyUI
uv venv --python 3.12 ~/ComfyUI/.venv
uv pip install --python ~/ComfyUI/.venv/bin/python torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
uv pip install --python ~/ComfyUI/.venv/bin/python -r ~/ComfyUI/requirements.txt av imageio-ffmpeg requests websocket-client scipy pillow huggingface-hub hf-xet
# Headless API daemon (default NORMAL_VRAM offloading):
cd ~/ComfyUI && .venv/bin/python main.py --listen 127.0.0.1 --port 8188
```

Done when `uv run "{skill-root}/scripts/comfyui_video.py" preflight --server {workflow.comfyui_server}` reports `ready` (no `missing_nodes`, no `missing_models`).

## Optional models

Two still-image tools in `comfyui_video.py` run on the same server and need one model each. `preflight` reports them under `optional`; neither is needed for Wan renders, and the loop-cover effects run without them (a depth map can be painted instead, a key taken from a clean plate). Download them only with the user's yes, into the folders named, and restart ComfyUI so it lists them:

- **`depth`** (Depth Anything 3, Apache-2.0): `models/geometry_estimation/depth_anything_3_mono_large.safetensors` (1.3 GB) from `https://huggingface.co/Comfy-Org/Depth-Anything-3/resolve/main/geometry_estimation/depth_anything_3_mono_large.safetensors`. The `small` and `base` builds in the same repo fit a smaller card; pass their names with `--model`.
- **`matte`** (BiRefNet, MIT): `models/background_removal/birefnet.safetensors` (444 MB) from `https://huggingface.co/Comfy-Org/BiRefNet/resolve/main/background_removal/birefnet.safetensors`.

Both nodes (`LoadDA3Model`, `LoadBackgroundRemovalModel`) are stock in ComfyUI from December 2026; an older install reports them as missing nodes, which a `git pull` fixes.
