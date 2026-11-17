# P0 verification — 2026-11-17

> Current revision, 2026-11-18: interaction samples are implemented and independently tested (77 checks × four frequency cases; 24-check scene regressions at120/60Hz; 9 scripts compile). Current actor is an articulated diagnostic mesh, not a capsule or approved painted asset. See ../docs/workbench/功能小样验收-v4.md and 本轮交互独立测试.md. Below is the retained initial P0 record, not the latest scope or acceptance.

Engine actually used: Godot 4.7.2.stable.official.ed1daf0bf. Renderer for graphical capture: OpenGL compatibility, NVIDIA RTX 4060 Laptop GPU.

## Completed checks

- Fresh project import and compile check: 4 scripts, 0 broken.
- `tests/test_lab.gd`: 24 checks per normal run, all pass for the settings below.
- Test-runner negative control: `--prove-failure` deliberately adds a 25th failing check and exits **1**; normal runs exit **0**.
- Actual graphical engine run with injected keys: inspected overview, left-entry/right-turn, lift-cabin, and stair-route screenshots. These are engine captures, not a fabricated mockup or human playtest.
- Inline plan JavaScript syntax checked. Browser preview was denied for the local preview origin, so no claim of browser layout/theme verification is made for that diagram.

| Physics ticks/s | CLI fixed render-step rate | Result | Report under ../output/workbench/ |
| --- | --- | --- | --- |
| 120 | 30 | 24/24 | tests-120hz-render-30.json |
| 120 | 60 | 24/24 | tests-120hz-render-60.json |
| 120 | 120 | 24/24 | tests-120hz-render-120.json |
| 60 | 60 | 24/24 | tests-60hz-render-60.json |

These fixed-step simulations check frame-rate independence; they do **not** measure real rendering throughput, latency on a monitor, or imply 120fps performance. Older unlabelled report files record earlier runs; the named matrix reports above are the final headless runs for this revision.

24 checks cover: scene readiness; walk distance; release stop; diagonal normalization; run distance; opposing inputs; reversal; UI input capture; simulated focus-out; station bench collision; blocked idle; road-to-sidewalk ramp; closed entry collision; left door E; left passage; right turn; lift E; cabin entry; hinge sweep close guard; disconnected interior wings; right door E; reaching the first stair landing; descent; stair side blocking.

Not accepted or not yet verified: human play feel, full wall/corner matrix, native window focus/re-entry behavior, F1 runtime collision display, contact shadows/art quality, detailed bicycle geometry, soft painted alpha edges/depth sorting, final sprites/animation/foot slip, upper floor/elevator travel. The current actor is a capsule; phase/distance tracking does not demonstrate finished locomotion animation.

Visual issue found and addressed: the near-side lift panels hid the corridor actor. Their display fades near that actor while retaining collision; the final lift-corridor screenshot is inspected separately from the numeric movement report.

For reproduction, use `README.md`. Source attribution and the retained controller reference are in `THIRD_PARTY.md`.
