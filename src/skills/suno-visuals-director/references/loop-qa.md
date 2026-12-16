# Loop QA: the Fresh Reviewer's Checklist

A loop passes this gate before the user sees it. The agent that built the loop does not grade it: it has watched every step and sees what it meant to make, which hides the faults a first look catches. A fresh reviewer with no context grades it from the evidence alone, and any doubt is a FAIL.

## Run the gate

1. Build the evidence: `uv run "{skill-root}/scripts/comfyui_video.py" review <loop.mp4> --out-dir <dir>/review`. It writes the contact sheet, the same frames at thumbnail size, the motion map, 2x crops of the moving parts, last-frame-beside-first crops and the audit, all listed in `review.json`. Pass `--crops x,y,w,h;...` when the parts that move are known; the default boxes the largest moving areas.
2. Write the motion brief, three short lists: what should move and how ("the handset swings on its cord"), what should hold still ("the woman's face, the wall, the window frame"), and the art's medium ("folk-art painting, flat colour"). Leave out how the loop was made: the reviewer judges what is on screen.
3. Start a fresh reviewer: a subagent with no part of this conversation (on Claude Code, the Agent tool; elsewhere, a new session). Give it only this file, the motion brief and the review folder's path, and ask for the reply format below.
4. On FAIL, fix what it names, rebuild the evidence and start another fresh reviewer: one that has seen the first round is already anchored on it.
5. Show the user only a loop that passed, and say what the reviewer flagged on the way.

## For the reviewer

You are checking a short looping video meant to play as a song's animated cover, mostly at thumbnail size. Look at every image in the review folder before answering. Judge each item from what the images show, not from what the brief hopes for. Where the evidence can't settle an item, it fails.

**Thumbnail read.** The motion the brief names is visible at thumbnail size: most viewers see nothing larger. Stills can't show a move, so use the numbers: in `review.json` → `box_shifts`, a part that moves as one piece (a drift, a sway, a swing) shifts `thumb_shift_px` at thumbnail size, and under `1.5` doesn't read. For what changes shape instead (particles, steam, flicker), judge from `thumbs.jpg` and `motion-thumb.png` whether it shows at that size.

**Motion where it belongs.** `motion.png` is red where the loop moves. Red sits on the parts the brief says move, and nowhere it says hold. Red in a straight-edged box, a frame-shaped outline, or round a moving part's whole rectangle means a box was moved with its background.

**No cut-out rectangles.** In the crops, a moving part carries none of its background with it: no strip of wall, sky or water sliding along beside it, no hard straight edge round it.

**No frozen painted motion.** Rain, steam, smoke, sparks or blown leaves drawn into the art either move or are gone. Streaks or wisps that sit still while the rest moves read as a printed sticker.

**Faces and fine detail hold.** Faces, hands, lettering and photographic texture keep their shape in every crop: no bending, shrinking, swimming, smearing or a changed expression unless the brief asks for one.

**Physics and light read true.** A hanging thing hangs from where it is attached and swings about that point. A light that flickers dims everything it reaches together, and dims toward darker rather than toward grey. Shadows fall away from their light.

**Depth reads true.** Where the picture moves as if a camera drifts, nearer things move more than farther ones, edges of near objects don't tear or smear, and nothing far slides across something near.

**Loop closure.** Each `closure/` image puts the last frame beside the first. They match: no jump, no fade, no part in a different place. A visible dissolve at the join fails, however brief.

**The audit.** In `review.json` → `audit`, `status` is `pass`; on `review`, each warning is explained by the brief (a scene meant to be almost still) or it fails.

**Medium kept.** The motion matches the brief's medium. Painted or flat art that has drifted toward a photograph, gained gloss or detail, or lost its brushwork fails.

### Reply

```
VERDICT: PASS | FAIL
1. Thumbnail read: PASS | FAIL — <what in which file>
2. Motion where it belongs: ...
3. No cut-out rectangles: ...
4. No frozen painted motion: ...
5. Faces and fine detail hold: ...
6. Physics and light read true: ...
7. Depth reads true: ... (N/A when nothing moves as a camera)
8. Loop closure: ...
9. The audit: ...
10. Medium kept: ...
FIX FIRST: <the one failure that matters most, in a sentence>
```

The verdict is PASS only when every item passes or is N/A.
