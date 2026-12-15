# Seamless-Loop Animated Covers (Local ComfyUI + Wan 2.2)

Turns an approved still cover into a short `1:1` loop (`~3.5–5.0 s` at `16 fps`) for a Suno song cover, an album visualizer or a social clip, rendered locally for `0` Visuals credits. Every command below is `uv run "{skill-root}/scripts/comfyui_video.py" <subcommand>`; `--help` on each lists its flags.

Run `preflight --server {workflow.comfyui_server}` first. If it does not report `ready`, load `references/comfyui-setup.md`. Save renders under `{workflow.local_video_output_path}`.

## Draft vs. quality mode

| Mode | Flag | Sampler | Speed | Use for |
|---|---|---|---|---|
| Draft (4-step LightX2V LoRA) | `--mode draft` | `steps=4, split_step=2, cfg=1.0`, LoRA on | Fastest | Camera-lock checks, ambient glow, weather and water motion, quick motion previews |
| Quality (full native CFG) | `--mode quality` | `steps=20, split_step=10, cfg=4.0`, LoRA off | Several times slower than draft | Any expressive human action, aggressive motion, strict orientation locking, or whenever the negative prompt must bite |

At `cfg=1.0` classifier-free guidance is off, so draft ignores the negative prompt, and 4-step distillation smooths intense verbs into polite gestures (wild rock dancing becomes bouncing and waving; frantic hair-pulling becomes running hands through hair). Use quality (`cfg=4.0–4.5`) whenever a specific physical action or an exclusion matters.

## Pick the loop method by the scene's physics

Treat frame 0 and the last frame as the same frame, and choose the method that fits the motion rather than forcing `WanFirstLastFrameToVideo` onto every image.

| Scene | Method | Why |
|---|---|---|
| Organic or atmospheric motion: flames, rising smoke, storm clouds, waves, foliage or coats in wind | One unconstrained `97`-frame render (`cfg=4.0`), then `loop-cut` | Preferred. `--loop` (start = end) often cheats on organic shapes by barely moving (`adj_median < 0.5`), and a two-stage bridge (`A → B → A`) splits the speed between halves. One continuous pass keeps one real-time speed; `loop-cut` searches the `56..78`-frame windows for the least pose and velocity mismatch across a `16`-frame cosine dissolve (`H2/H1 ≈ 0.9–1.1`, seam `~1.5–2.0`). |
| Bold rigid or mechanical cycles: pendulums, turntables, dioramas, a train leaving right as an identical one crests left | `animate --loop --drop-last-frame`, `cfg=4.5` | Works when the prompt choreographs two-phase motion back to frame 0 (or object 2 landing on object 1's frame-0 spot). Vague ambient prompts freeze under `--loop`. |
| Continuous stochastic texture around locked solid subjects: rain, rippling puddles, surf, a spinning record | Unconstrained `81` frames (`cfg=4.5`) plus a `10–14`-frame cosine tail-wrap | Lock solid silhouettes (swords, umbrellas, figures) so nothing ghosts in the crossfade, and ban `slow motion` so splashes both rise and collapse inside the clip. |

## Start-frame hygiene, prompt physics and flashes

- **Clean frame 0 first.** Wan 2.2 treats high-contrast details in the start frame as permanent scenery: a frozen splash crown, a painted lightning bolt or static rain streaks never leave. Remove them from a working copy of the cover so transient events can fire mid-loop and vanish back to frame 0.
- **Fine rain is lost at low resolution.** Wan 2.2 rain rendered at `640×640` read as compression artifacts; a straight-down procedural rain layer composited over the loop at the cover's native resolution showed (`composite`'s `rain`). A Veo web render from the same still ignored a `1:1` framing request and did no better (LOCAL, n=1, 2026-12-12).
- **Add flashes after rendering, not in the prompt.** Video diffusion stretches a prompted lightning strike, muzzle flash or strobe into a 2–3 s slow-motion ribbon that bends with the clouds. Instead:
  - render the scene with no flash in the prompt (`97` frames, then `loop-cut`);
  - lift the painted flash from the original cover: `flash-extract --original <cover> --clean <cleaned-cover> --box x,y,w,h -o flash.png` (the strike zone; or author a clean RGB flash PNG);
  - composite a 5-frame (`0.31 s`) double-flicker strike: `loop-cut raw-97f.mp4 --output final-loop.mp4 --flash-layer flash.png --contact-sheet review/`.
- **Calm cloth verbs.** On small silhouetted coats, `"whips briskly"` or `"gale"` turns into jitter; write `"heavy wool overcoat swaying gently and steadily in a measured breeze"`.
- **Slow partial pans on dioramas.** Full 360° orbits blur mid-swing; prefer a subtle partial sweep unless a turntable spin is the point.

## Several figures doing different things

Wan 2.2's spatial self-attention bleeds poses between similar figures in one frame (mirror reflections, split panels, a moving figure beside a still one), even when the prompt names only one. Isolate them:

- **Crop each moving region:** `crop --cover <full-res cover> --box x,y,w,h --name <region> --out-dir <dir>` cuts the region at a multiple-of-16 size holding only that subject and adds it to a `composite` spec. A tighter crop also doubles per-subject pixel density and renders faster.
- **Render each crop** with `animate --mode quality` at the size `crop` reported (`--loop` where it fits), saving to the region's `video` path in the spec.
- **Composite** with `composite --spec <spec> --output <mp4>`: feathered polygon masks (`feather` 5–8 px; add a `polygon` to a region in the spec for a non-rectangular mask) and automatic frame-0 colour matching hide the seams.
- **Lock head and neck separately from the body.** Locking the body alone still lets the neck twist into a side profile. At `cfg >= 4.0`, lock both in the positive prompt (`"ONLY the solid back of the head and hair visible at every moment — chin pointed straight forward away from the camera, neck never twists left or right, move from the shoulders down"`) and block head anatomy in the negative (`"turning head, head turn, looking sideways, looking left, looking right, looking over shoulder, side profile, three-quarter view, face, cheek, jaw, nose, eye, spinning around, turning body sideways"`).
- **Keep the region clips and spec until sign-off.** Fixing one detail then means re-rendering one crop and re-running `composite`, far cheaper than a full re-render.
- **Drive mirrors and reflections from one displacement field.** Two diffusion renders always drift out of sync. For subtle living motion (breathing, weight shift, head sway), use `composite` with a `sync_warp` block in the spec: one periodic field `sin(2π·i/N)` applied as `(+dx, +dy)` on the figure and `(+dx·scale, -dy·scale)` on an upside-down reflection (`(-dx·scale, +dy·scale)` for a left-right mirror). The loop is then frame-exact and periodic.

## Frame-exact effects, no render

Some motion needs no Wan render at all. `composite` draws it from the still, periodic over the loop's `frames`, so the last frame runs straight into frame 0. Add these blocks to a spec, alone or beside `regions`. Areas are `{"polygon": [[x, y], ...]}` or `{"ellipse": [cx, cy, rx, ry]}` with a `feather` in px.

- **`turns`:** an area of the still turning about `center`. `"motion": "turn"` (default) turns `degrees` per loop and dissolves back to its start angle, so it keeps turning one way. A turn by the subject's own symmetry (180 for a two-armed spiral) takes `"dissolve": false`. `"motion": "sway"` swings `±degrees` instead.
- **`spins`:** a part of the still turning about the vertical line `axis_x`, seen side-on, such as a weathervane on its pole. It narrows toward the axis and opens out mirrored, which Wan rarely manages on flat art (it tilts the part instead). It needs a `clean_plate`: the cover with that part painted out, made with the image provider, which shows where the turning part no longer covers. `"motion": "swing"` (default) goes out to `degrees` and back (`180` faces the other way at mid-loop); `"motion": "spin"` makes whole `turns` per loop. `shade` darkens it edge-on.
- **`lights`:** one level curve over every area a light reaches: the bulb or tube, its glow, its pool on the ground, its reflections in glass. They then flicker as one; a light that flickers alone looks pasted on. `hum` wobbles the level between `base` and `base - depth` (`0.10–0.15` for a neon hum), using whole `cycles` per loop. `events` and `random_events` set the level outright for a few frames (a dip, a sputter). Without `lit_image` the areas are multiplied by the level. With `lit_image` (the same cover with that light on) they blend toward it, which lights a dark tube: set `base: 0` and let the events sputter it.
- **`shadows`:** a soft ellipse (`size`, `softness`, `strength`) crossing along `path` during `window`, such as a cloud passing the sun. Both path ends must leave it wholly off frame; the script refuses one that would pop in.
- **`rain`:** straight streaks drawn at the cover's resolution, falling whole `cycles` per loop at `angle` degrees from vertical (`count`, `length`, `opacity`, `seed`). Use it instead of prompting Wan for rain, which smears at render size, and paint frozen streaks out of frame 0 first.
- **`hold`:** each frame shows `hold` times (`2` is stop-motion "on twos"). `frames` must be a multiple of it.

Order: turns and spins, then video regions, then lights (so a flicker also dims animated regions in its areas), then shadows, then rain, then hold. The `audit` and contact-sheet gates below still apply.

## Two review gates before the user sees it

Stage renders locally and copy one to the user's preview folder only after both gates pass:

```bash
uv run "{skill-root}/scripts/comfyui_video.py" audit <video.mp4> [--regions-json regions.json]
uv run "{skill-root}/scripts/comfyui_video.py" frames <video.mp4> --out-dir <dir> --count 12
```

- `audit` catches what stills hide: a frozen background behind one bright flash (`adj_median` near `0` while `peak` is high), a two-speed split (`half2_to_half1_ratio` outside `0.70–1.40`), and a region that freezes mid-clip (`per_second_chunks` collapsing).
- The 12-frame contact sheet catches what numbers hide: pose bleed, brief head turns, camera drift, crossfade ghosting, mask seams, and loop closure (frame 0 against the last frame).

## Attach

Attach the approved loop as `references/cover-art.md` ("Attach") describes: an animated cover goes on a song through Suno's web cover picker, and playlists take static images only.

Done when the loop has passed both gates, the user has approved it, and its local MP4 path is in their hands.
