# Local Headless ComfyUI + Wan 2.2 Video Playbook

Zero-credit, 100% local CLI/API video production for **short seamless-loop animated song/album/playlist covers** and **full-song audio-synced music videos**, driven through ComfyUI's REST + WebSocket API (`127.0.0.1:8188`) with **no GUI required**.

Every setup requirement, kinetic-quality rule, and compositing workaround below was verified live on local consumer GPU hardware (RTX 4090, 24 GB VRAM) and generalized so any agent can stand up and operate the pipeline cleanly on a user's machine.

---

## 1. Hardware, OS & Environment Setup

### GPU & OS Compatibility
- **Windows + WSL2 (NVIDIA GPU):** WSL2 passes through NVIDIA GPUs natively via CUDA — you do **not** need a Windows-side ComfyUI install when WSL2 has free disk space (`>= 50 GB` recommended for weights + cache). Verify with `nvidia-smi` inside WSL2 before installing.
- **Native Linux / Native Windows (NVIDIA):** Same workflow; point `comfyui_video.py --server 127.0.0.1:8188` at the local daemon.
- **VRAM tiers:**
  - **16–24 GB VRAM (RTX 3090 / 4080 / 4090 / 5090):** Runs the official dual-14B FP8 Wan 2.2 I2V models (`wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors` + `wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors`, ~14.3 GB each) cleanly using ComfyUI's default `NORMAL_VRAM` async 2-stream weight offloading. **Never pass `--highvram`** on 24 GB cards when loading dual 14B models.
  - **8–12 GB VRAM:** Use `Wan 2.2 TI2V-5B` (single 5B model) or GGUF Q4/Q8 quantized 14B builds (`ComfyUI-GGUF`), passing custom model names to `comfyui_video.py`.

### Critical Install Gotchas (Prevent First-Run Failures)
1. **PyTorch `>= 2.8` (`cu128`+) is required on current ComfyUI (`v0.48+`):** ComfyUI's bundled `comfy_kitchen` uses Python 3.12 `list[int]` type annotations in `@torch.library.custom_op`. PyTorch `2.6.0` crashes at import with `ValueError: infer_schema(func): Parameter stride has unsupported type list[int]`. Install current PyTorch (`--index-url https://download.pytorch.org/whl/cu128` or newer matching `nvidia-smi`).
2. **100% stock ComfyUI nodes — zero custom node repos required:** ComfyUI ships built-in `CLIPLoader`, `VAELoader`, `UNETLoader`, `LoraLoaderModelOnly`, `ModelSamplingSD3`, `LoadImage`, `CLIPTextEncode`, `WanImageToVideo`, `WanFirstLastFrameToVideo`, `KSamplerAdvanced`, `VAEDecode`, `CreateVideo`, and `SaveVideo`. Avoid fragile third-party video node packs unless a specialized workflow requires them.
3. **No system `ffmpeg` install required:** Installing `av` (PyAV) and `imageio-ffmpeg` into the ComfyUI venv provides H.264/AAC encoding, frame extraction, compositing, and audio muxing without needing `sudo apt install ffmpeg`.
4. **Symlink Hugging Face cache to avoid double storage:** Download the 6 official `Comfy-Org/Wan_2.2_ComfyUI_Repackaged` files via `huggingface_hub` (with `hf-xet` installed for fast chunked transfer) and symlink them into `~/ComfyUI/models/`:
   - `text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors`
   - `vae/wan_2.1_vae.safetensors`
   - `loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors`
   - `loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors`
   - `diffusion_models/wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors`
   - `diffusion_models/wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors`

### Quick Headless Bootstrap
```bash
git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git ~/ComfyUI
uv venv --python 3.12 ~/ComfyUI/.venv
uv pip install --python ~/ComfyUI/.venv/bin/python torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
uv pip install --python ~/ComfyUI/.venv/bin/python -r ~/ComfyUI/requirements.txt av imageio-ffmpeg requests websocket-client scipy pillow huggingface-hub hf-xet
# Start headless API daemon (default NORMAL_VRAM offloading):
cd ~/ComfyUI && .venv/bin/python main.py --listen 127.0.0.1 --port 8188
```
Verify readiness anytime with:
```bash
uv run "{skill-root}/scripts/comfyui_video.py" preflight --server 127.0.0.1:8188
```

---

## 2. Draft Mode vs. Production Kinetic Mode (Critical Discovery)

| Mode | CLI Flag | Sampler Settings | RTX 4090 Speed (5s, 81f) | When to Use |
|---|---|---|---|---|
| **Draft (4-step LightX2V LoRA)** | `--mode draft` | `steps=4, split_step=2, cfg=1.0`, LoRA ON | `~75–90 s` (640×640) | Camera lock checks, ambient glow/weather/water motion, fast animatic motion previews |
| **Quality (Full Native CFG)** | `--mode quality` | `steps=20, split_step=10, cfg=4.0`, LoRA OFF | `~2.5–3 min` (cropped region) / `~4.5–5 min` (full frame) | **Any expressive human action, aggressive/frantic motion, strict orientation locking, or whenever negative prompts must bite** |

**Why `--mode draft` fails on complex human choreography:** At `cfg=1.0`, classifier-free guidance is inactive — the negative prompt is completely ignored and distilled 4-step sampling smooths intense physical verbs into generic polite gestures (e.g., wild rock dancing flattens into bouncing and waving arms; frantic hair-pulling softens into gently running hands through hair). Switch to `--mode quality` (`cfg=4.0–4.5`) whenever specific physical action or negative exclusions matter.

---

## 3. Short Seamless-Loop Animated Cover Videos

Animated `1:1` covers (`5.00 s` @ `16 fps` = `80` loop frames, derived from an `81`-frame render) work well for Suno song covers, album/playlist visualizers, and social loops.

### Seamless Looping Methods
1. **Native First-Last-Frame Loop (Preferred):** Pass `--loop` to `comfyui_video.py animate`. This swaps `WanImageToVideo` for stock **`WanFirstLastFrameToVideo`** with `start_image = end_image = <cover>`, forcing Wan 2.2 to return cleanly to Frame 0 on Frame 80. Drop the duplicate last frame (`80` frames = `5.00 s` exact) so Frame 79 wraps invisibly into Frame 0 with zero ping-pong reversal.
2. **Tail-Wrap Crossfade Fallback:** When a non-looped `--mode quality` pass already nailed the action and ends close to its starting pose, crossfade the final `6–8` frames smoothly back into Frame 0 (`comfyui_video.py composite --tail-wrap 8`).

### Multi-Subject Isolation & Selective-Motion VFX Playbook
When a still cover has **multiple similar figures doing different actions** (e.g., separate mirror reflections, split panels, or a moving subject beside a still subject):
1. **Never rely on a single full-frame prompt for conflicting actions:** Wan 2.2's spatial self-attention bleeds poses across visually similar figures in the same frame even when only one figure is mentioned in the prompt.
2. **Crop → Render Isolated → Composite at Full Native HD:**
   - Crop each independently moving region out of the full-res (`1024×1024`+) cover into its own **multiple-of-16** bounding box containing **only that subject** (e.g., `256×736`). This eliminates cross-subject self-attention bleed, doubles per-subject pixel density, and cuts render time in half.
   - Render each region with `--mode quality` (`--loop` where appropriate).
   - Composite all rendered regions back onto the native full-res cover using `comfyui_video.py composite` with **feathered polygon masks** (`feather: 5–8 px`) and **automatic Frame-0 per-channel mean/std color-matching** (removes the subtle VAE gamma shift along mask borders so seams are invisible).
3. **Strict Back-Only / Orientation Locking (Lock Head & Neck Separately from Body):** Diffusion models love turning figures toward the camera during energetic motion, and **locking the body alone does NOT stop head turns** — Wan 2.2 will keep shoulders facing away while twisting the neck into a brief side profile. At `cfg >= 4.0`, explicitly lock **both** body and head/neck in the positive prompt (`"ONLY the solid back of the head and hair visible at every moment — chin pointed straight forward away from the camera, neck never twists left or right, move from the shoulders down"`) and explicitly block head anatomy in the negative prompt (`"turning head, head turn, looking sideways, looking left, looking right, looking over shoulder, side profile, three-quarter view, face, cheek, jaw, nose, eye, spinning around, turning body sideways"`).
4. **Keep Regional Clips & Composite Spec Until Sign-Off (Fast Single-Region Re-Rolls):** Because regional isolation separates moving zones into independent clips, fixing one detail (such as a head turn or hand gesture) only requires re-rendering that single crop (`~2–2.5 min`) and re-running `comfyui_video.py composite` (`~2 s`) instead of re-rendering the entire scene — saving `65–75%` of iteration time. Keep the individual region MP4s and composite JSON spec until the user approves the final cut.
5. **Mathematical Mirror / Reflection Synchrony:** Never ask a video diffusion model to keep an upside-down or mirrored reflection in exact frame-for-frame sync with a foreground figure — independent latent drift always desyncs them. Instead, drive subtle living motion (breathing, weight shift, gentle head sway) from **one shared periodic displacement field** (`sin(2π·i/N)`) applied with `(+dx, +dy)` on the foreground figure and `(+dx·scale, -dy·scale)` (vertically inverted for upside-down reflections, or `(-dx·scale, +dy·scale)` for left-right mirrors) via `comfyui_video.py composite --sync-warp`. This guarantees **100% frame-exact synchrony and an exact periodic loop**.

### Mandatory Visual Frame Inspection
Never hand a rendered video to the user blindly. After every render or composite pass, extract a labeled contact sheet and inspect it visually — use **`--count 12` (`~0.44 s` spacing on a 5 s clip)** on quality hero/cover passes because a 6-frame strip (`~1.0 s` gaps) can miss brief `0.4–0.6 s` head turns or limb glitches between samples:
```bash
uv run "{skill-root}/scripts/comfyui_video.py" frames <video.mp4> --out-dir <dir> --count 12
```
Check specifically for: (a) whether the requested physical action actually happened (not softened to waving/stroking), (b) unwanted pose bleed or brief head/profile turns, (c) camera lock / background stability, (d) mask seams, and (e) loop closure (`f0` vs `f79`).

### Attaching an Animated Cover on Suno (Live-Verified 2026-12-11 / 2026-12-12)
- **Song covers (video loops):** You can upload the finished `.mp4` into the user's Suno Visuals library for `0` Visuals credits via `visuals-upload-create` (`content_type: "video/mp4"`) → S3 POST → `visuals-upload-complete` → `visuals-wait`, **but Suno MCP's `audio-edit` (`cover_image_id`) only accepts `media_type: "image"` assets** (passing a ready video `ast_...` ID returns `404 not_found`). After user approval, hand over the local `.mp4` path (and optional uploaded Visuals asset ID) so the user attaches it **`(manual in Suno web UI)`** on `suno.com/song/<song_id>`.
- **Playlist covers (static images ONLY):** Suno's web playlist cover picker **only accepts static images** (not `.mp4` video loops), and Suno MCP has no playlist-cover-edit endpoint — always build a static `1:1` image for playlist covers and hand it over for **`(manual in Suno web UI)`** upload. (Animated `.mp4` loops are still great for individual song covers or external promo/socials, not playlist covers.)

---

## 4. Full-Song Audio-Synced Music Videos

The same local ComfyUI stack drives complete multi-minute music videos anchored to the song's real DSP structure (`plan.json` from `visuals_plan.py scaffold` + external/local keyframes from `external_frames.py`).

### Pipeline Stages
1. **Timed Storyboard (`plan.json`):** Run `visuals_plan.py scaffold` against the song's `section_map` / `beat_grid` so every shot aligns to real Verse, Chorus, Solo, and Bridge timestamps (`4–5 s` clips @ `16 fps` = `65` or `81` frames each; multiple of `4 + 1`).
2. **Keyframe Continuity Pass:** Generate `16:9` (e.g., `832×480` or `960×544`, multiples of 16) or `1:1` (`640×640`) still keyframes locally (`external_frames.py generate` or host image tool) and review all stills before burning GPU render hours.
3. **Continuous Shot-to-Shot Bridging (`--end-image`):** For consecutive shots inside the same scene or smooth narrative transitions, pass Shot `N`'s keyframe as `--image` and Shot `N+1`'s keyframe as `--end-image` (`WanFirstLastFrameToVideo`). For hard beat-cuts between distinct scenes, use standard single-start `WanImageToVideo`.
4. **Render Budgeting & Batch Strategy:**
   - **Draft animatic pass (`--mode draft`):** A 3:30 song (~42 five-second clips) renders in ~45–60 min unattended on an RTX 4090. Use this to review full-song pacing before committing to quality passes.
   - **Hybrid production pass (Recommended):** Upgrade hero moments (Chorus peaks, Solo centerpiece, emotional climax) to `--mode quality` (`cfg=4.0`, 20 steps) while keeping atmospheric/transition shots on `--mode draft` or subtle Ken Burns / held stills.
   - **Unattended long runs:** For full-song batches, recommend the user run an unattended goal loop or background batch script saving each clip sequentially to `<storyboard_output_path>/clips/shot_XX.mp4` (resumable: skip existing non-empty MP4s).
5. **Beat-Synced Assembly & Audio Mux (`comfyui_video.py assemble`):**
   ```bash
   uv run "{skill-root}/scripts/comfyui_video.py" assemble \
     --plan <plan.json> \
     --clips-dir <storyboard_output_path>/clips \
     --audio <song.mp3> \
     --output <final-music-video.mp4> \
     --crossfade 0.25
   ```
   Trims/loops each clip cleanly to its exact shot duration in `plan.json`, applies optional crossfades (`0.0` for hard beat-cuts, `0.2–0.4 s` for smooth lyrical dissolves), and muxes the master `.mp3`/`.wav` audio cleanly into a single H.264 + AAC `.mp4` with zero system `ffmpeg` dependency.
