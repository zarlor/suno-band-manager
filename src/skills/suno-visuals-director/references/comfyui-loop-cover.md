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

## Before anything moves

Each of these came from a loop the owner sent back.

- **Isolate the part before moving it.** Turning, warping or sliding a box of the still drags its background along and reads as a cut-out rectangle. Before moving a thing (a handset, a boat, a bulb), make a `clean_plate` with the image provider (the cover with that thing painted out) and move only the keyed part over it (`turns`, `spins`, `sprites` take one). A crop handed to Wan is the other way to keep the background still.
- **Paint out whatever the still has drawn of the motion.** Painted rain stays frozen, and painted steam slid sideways reads as a graphic sliding. Remove it from frame 0, then draw the real thing (`rain`, `steam`) or let Wan make it.
- **Follow the scene's physics and its story.** Light comes from somewhere: a sun shadow comes in along the window's rays onto the sunlit patches only; a flicker dims everything its light reaches, spares what another light covers, and dims rather than greys. Motion also carries the song's meaning: when the owner says what a moving thing stands for, its direction follows that, not the wind. Check that what will move makes physical sense in the still: an error the still hid, such as a handset hanging from a loop of cord, shows the moment it moves; repaint it first.
- **Warps stay small, and off faces and photographic detail.** A warp bends the picture: on photoreal foliage it reads as a funhouse lens, and a breathing warp over a face shrinks it. Keep `sync_warp` targets below the head and on painted or flat art.
- **Pick Wan or a drawn effect by the art.** Wan barely moves watercolour or folk-art paintings at crop size and pushes them toward a photograph; the frame-exact effects below move them reliably. Wan also reshapes roots and banks and pulls subjects at a crop's edge into frame: mask those out of its region.
- **Feed the image provider the whole square cover,** never a crop: it returns a square, and fitting that back into the crop squeezes the subject. Then check its copy against the still where nothing should have changed.
- **Mask by colour where a polygon can't follow,** such as open water between boats, stilts and lily pads (`mask` areas), and keep ripples off trunks and roots.
- **Judge at the size it plays.** A cover loop is mostly seen as a thumbnail; motion that only shows full size is not there.

## When Wan moves too gently

Wan's motion is mild, and a stronger prompt goes only part of the way. Try these in order:

1. **A stronger render:** quality mode at `cfg` `6.0–6.5`, the force in the verbs (`"blown almost horizontal, whipping and flailing"`) and the calm in the negative (`"gentle breeze, slow motion, swaying gently"`). About half again the motion of a storm prompt at `cfg 5`.
2. **Speed:** give the region `"speed": 2`; it plays every second frame and repeats the clip to fill the loop's `frames`, so the same motion comes twice as hard.
3. **Paint the extreme pose.** Wan will not invent a storm's violence or a deliberate gesture (a nod) from a calm still; three plain nod renders gave a laugh, a changed smile and a talking mouth. Have the image provider repaint the cover at the pose (moss blown sideways; the head tipped), render still-to-pose and pose-to-still with `animate --end-image`, `41` frames each, and list both as the region's `video`: they run end to end and the repeated join frame drops. Check each half alone; when one comes back broken (Wan swings the head away mid-move) and the other is clean, list the clean one twice, the first as `{"file": …, "reverse": true}`.
4. **Timing for a gesture:** at full length a nod reads as a slow bow. Give the region `"once": true` with `start` and a `speed` (`4` for a sly nod): it plays once and rests on its first frame for the rest of the loop.

## Several figures doing different things

Wan 2.2's spatial self-attention bleeds poses between similar figures in one frame (mirror reflections, split panels, a moving figure beside a still one), even when the prompt names only one. Isolate them:

- **Crop each moving region:** `crop --cover <full-res cover> --box x,y,w,h --name <region> --out-dir <dir>` cuts the region at a multiple-of-16 size holding only that subject and adds it to a `composite` spec. A tighter crop also doubles per-subject pixel density and renders faster.
- **Render each crop** with `animate --mode quality` at the size `crop` reported (`--loop` where it fits), saving to the region's `video` path in the spec.
- **Composite** with `composite --spec <spec> --output <mp4>`: feathered polygon masks (`feather` 5–8 px; add a `polygon` to a region in the spec for a non-rectangular mask) and automatic frame-0 colour matching hide the seams.
- **Lock head and neck separately from the body.** Locking the body alone still lets the neck twist into a side profile. At `cfg >= 4.0`, lock both in the positive prompt (`"ONLY the solid back of the head and hair visible at every moment — chin pointed straight forward away from the camera, neck never twists left or right, move from the shoulders down"`) and block head anatomy in the negative (`"turning head, head turn, looking sideways, looking left, looking right, looking over shoulder, side profile, three-quarter view, face, cheek, jaw, nose, eye, spinning around, turning body sideways"`).
- **Keep the region clips and spec until sign-off.** Fixing one detail then means re-rendering one crop and re-running `composite`, far cheaper than a full re-render.
- **Drive mirrors and reflections from one displacement field.** Two diffusion renders always drift out of sync. For subtle living motion (breathing, weight shift, head sway, moss swaying), use `composite` with a `sync_warp` block in the spec (a target's `sway_scale` and `breath_scale` set its two axes apart, so a chest breathes without swaying; `cycles` sets whole sways per loop): one periodic field `sin(2π·i/N)` applied as `(+dx, +dy)` on the figure and `(+dx·scale, -dy·scale)` on an upside-down reflection (`(-dx·scale, +dy·scale)` for a left-right mirror). The loop is then frame-exact and periodic.

## Frame-exact effects, no render

Some motion needs no Wan render at all. `composite` draws it from the still, periodic over the loop's `frames`, so the last frame runs straight into frame 0. Add these blocks to a spec, alone or beside `regions`. Areas are `{"polygon": [[x, y], ...]}` or `{"ellipse": [cx, cy, rx, ry]}` with a `feather` in px.

- **`turns`:** an area of the still turning about `center`. `"motion": "turn"` (default) turns `degrees` per loop and dissolves back to its start angle, so it keeps turning one way. A turn by the subject's own symmetry (180 for a two-armed spiral) takes `"dissolve": false`, and only closes cleanly if the image really matches itself turned: a provider's galaxy rarely does, so average the `source` with its own half-turn first, or the loop point shows the dissolve. `"motion": "sway"` swings `±degrees` instead, whole `cycles` per loop (a hanging thing on a pendulum’s beat). A turn alone rotates everything in its area, background too, which reads as a cut-out rectangle: for anything that moves against a background (a swinging handset, a rocking boat), give a `clean_plate` with the part painted out, and only the part, keyed as in spins, turns over it; `"motion": "flick"` tips out and back `flicks` times inside a `window` (an ear twitch) and rests outside it. When the area is a window onto something bigger (a galaxy seen through cracks), turning the still drags the frame's edges into it: give a `source` image showing the whole thing, and the turn takes its pixels from there.
- **`spins`:** a part of the still turning about the vertical line `axis_x`, seen side-on, such as a weathervane on its pole. It narrows toward the axis and opens out mirrored, which Wan rarely manages on flat art (it tilts the part instead). It needs a `clean_plate`: the cover with that part painted out, made with the image provider, which shows where the turning part no longer covers. The part is keyed as what the still has and the plate lacks inside the `areas`, so a loose box around it is enough (`key`: `threshold`, `softness`, `grow`). `"motion": "swing"` (default) goes out to `degrees` and back (`180` faces the other way at mid-loop); `"motion": "spin"` makes whole `turns` per loop. `shade` darkens it edge-on.
- **`reveals`:** a drawn part (a sketch, a line, a signature) that fades out during `erase` and draws itself back in during `draw`, wiping along `direction` with a soft `edge`, and is whole again from there to frame 0. It takes a `clean_plate` and keys the part the same way `spins` does.
- **`ripples`:** water in an area wobbling like broken reflections: sideways waves `wavelength` px apart, `amplitude` px, moving whole `cycles` per loop, with finer `detail` on top. Use it where Wan leaves painted or flat water almost still.
- **`sprites`:** a cut-out crossing the frame along `path` during `window`, such as a tumbleweed or a leaf: it rolls by the distance it travels (`roll`), adds `spin` degrees, and hops `bounces` times up to `bounce` px. The `image` is a PNG with alpha, or one drawn on a flat colour named in `key_color` (pure magenta keys cleanly). Both path ends must leave it wholly off frame. Draw it in the cover's own style with the image provider, using the cover as the reference.
- **`lights`:** one level curve over every area a light reaches: the bulb or tube, its glow, its pool on the ground, its reflections in glass. They then flicker as one; a light that flickers alone looks pasted on. `hum` wobbles the level between `base` and `base - depth` (`0.10–0.15` for a neon hum), using whole `cycles` per loop. `events` and `random_events` set the level outright for a few frames (a dip, a sputter). Without `lit_image` the areas are multiplied by the level. With `lit_image` (the same cover with that light on) they blend toward it, which lights a dark tube: set `base: 0` and let the events sputter it. Where a second, steady light reaches (a booth's own lamp), list it under `exclude` so that light holds while the other flickers. Keep the dips at 0.6 or above for a light that browns out: lower turns its surfaces grey or black instead of dimmer.
- **`shadows`:** a soft ellipse (`size`, `softness`, `strength`) crossing along `path` during `window`, such as a cloud passing the sun. Both path ends must leave it wholly off frame; the script refuses one that would pop in. Indoors, a cloud reads only where the sun lands: give `areas` (the sunlit patches) and the shadow darkens them alone, needing only to clear their bounds; `angle` turns the ellipse so it lies along the window's rays and sweeps across them, not over the room.
- **`steam`:** wisps rising from a cup's rim (`source`, `width`, `height`), curling sideways (`sway`) as they climb and fading out, whole `cycles` per loop (`opacity`, `color`, `blur`, `seed`). Paint the still's own steam out first (a clean plate): moving painted steam reads as a graphic sliding, not steam.
- **`rain`:** straight streaks drawn at the cover's resolution, falling whole `cycles` per loop at `angle` degrees from vertical (`count`, `length`, `opacity`, `seed`). Use it instead of prompting Wan for rain, which smears at render size, and paint frozen streaks out of frame 0 first.
- **`hold`:** each frame shows `hold` times (`2` is stop-motion "on twos"). `frames` must be a multiple of it.

Any `areas` entry may be a `polygon`, an `ellipse`, or a `mask` image the cover's size (white where the effect goes, beside the spec), with `feather`. A mask picks out what a polygon can't follow: open water between boats, stilts and lily pads, keyed by its colour.

Order: turns, spins and reveals, then video regions, then ripples, then sprites, then lights (so a flicker also dims animated regions in its areas), then shadows, then steam, then rain, then hold. The `audit` and contact-sheet gates below still apply.

## Three review gates before the user sees it

Stage renders locally and copy one to the user's preview folder only after all three gates pass:

```bash
uv run "{skill-root}/scripts/comfyui_video.py" audit <video.mp4> [--regions-json regions.json]
uv run "{skill-root}/scripts/comfyui_video.py" frames <video.mp4> --out-dir <dir> --count 12
uv run "{skill-root}/scripts/comfyui_video.py" motion <video.mp4> --output <dir>/motion.png
```

- `audit` catches what stills hide: a frozen background behind one bright flash (`adj_median` near `0` while `peak` is high), a two-speed split (`half2_to_half1_ratio` outside `0.70–1.40`), and a region that freezes mid-clip (`per_second_chunks` collapsing).
- The 12-frame contact sheet catches what numbers hide: pose bleed, brief head turns, camera drift, crossfade ghosting, mask seams, and loop closure (frame 0 against the last frame).
- The motion map paints in red where the loop moves. Red must sit on the parts meant to move and nowhere else: red around a swinging handset or a rocking boat, a red box edge, or red across a face that should hold still is a rectangle moved with its background or a warp bending the picture. Read it at thumbnail size too: motion meant to show must show there.

## Attach

Attach the approved loop as `references/cover-art.md` ("Attach") describes: an animated cover goes on a song through Suno's web cover picker, and playlists take static images only.

Done when the loop has passed all three gates, the user has approved it, and its local MP4 path is in their hands.
