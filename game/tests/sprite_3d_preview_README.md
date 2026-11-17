# 3D-to-2D sprite preview

## Interactive laboratory playtest

Run `launch-protagonist-3d-playtest.cmd` from the project root. This opens the
actual laboratory map with its furniture and collisions, a 2× camera close-up,
and a movement-debug panel. Arrow keys move; Shift runs; F2 toggles camera
close-up and F3 toggles the panel. The panel adjusts walk/run speed, cycle time
and distance per half-cycle. After editing a number, use the button to release
input focus. Values are saved to `output/sprite-3d-playtest-values.json` and do
not alter the normal laboratory defaults.

This manifest deliberately has the experimental weight shift **only in left
run**; other run directions retain older candidates. Sprite style, foot sliding,
and motion continuity are not yet approved. Its adjustments to speed and
timing do not redraw the limbs. Close the window to end the test.

This independent, unobstructed test scene is for checking source frames and
timing. Its controller deliberately implements simple continuous movement;
it is **not** the prototype grid controller, so a pass here cannot establish
correct production-grid stops, collisions, phase transitions or foot contact.

Place `manifest.json` and PNG files in `game/assets/sprite_3d_qa/` (or pass an
alternate manifest path with `-- manifest=res://...`). Frame paths are relative
to the manifest directory. The manifest must contain every idle/walk/run and
down/left/right/up combination. Example (showing just one direction):

```json
{
  "canvas": [512, 512],
  "anchor": [256, 460],
  "display_height": 133,
  "animations": {
    "walk": {"down": [
      {"file": "walk_down_000.png", "seconds": 0.10, "contact": [210, 460]}
    ]}
  }
}
```

`display_height` is the height of the **entire transparent canvas** in scene
units, not the visible figure's height. `anchor` is a single common foot-origin
in unscaled image pixels. Optional `contact` is a manually tracked support
shoe pixel in the same canvas; omit it rather than guessing. The telemetry
records its transformed world position, but interpreting shoe contact and
switches still requires visual checking.

Loading validates required directions/actions, positive finite frame durations,
common integer canvas dimensions, in-canvas anchors and contacts, the image
files, and actual transparency with visible content. A bad manifest or image
causes a descriptive error and a nonzero exit. These checks do not judge the
artwork or prove that a marked support foot is correct.

With real frames and Godot available, start the interactive preview at the
top-left of screen 1 (arrow keys and Shift):

```powershell
& 'D:\Tools\Godot\godot_console.exe' --path game --windowed --resolution 640x360 --position 0,0 res://tests/sprite_3d_preview.tscn
```

Capture four deterministic 60 fps input sequences (idle, walk, run, walk,
stop) and their CSV files into the Git-ignored `tmp/sprite-3d-preview/`:

```powershell
& 'D:\Tools\Godot\godot_console.exe' --path game --windowed --resolution 640x360 --position 0,0 --fixed-fps 60 res://tests/sprite_3d_preview.tscn -- capture
```

Each capture directory must be new or empty; set a unique destination with
`output=res://../tmp/preview-run-001` after the `--` delimiter. The source
manifest and individual PNG hashes are saved at capture time. These runtime
PNG loads use `Image.load()` and do not require Godot `.import` files. Images
are read on startup; restart the preview after replacing them.

For normal- and quarter-speed videos with frame-count and provenance checks:

```powershell
python tools/encode_godot_locomotion.py --capture tmp/preview-run-001 --manifest game/assets/sprite_3d_qa/manifest.json --output output/protagonist-3d/preview-run-001-video
```

The command assumes the capture was run with `--fixed-fps 60` as shown above;
the intended FPS is supplied to the encoder and is not automatically recovered
from Godot. Slow playback uses the original samples at 15 FPS, without
interpolating. A complete encode is not a visual review or human playtest.

## Test with the actual lab grid controller

This runner loads the existing lab scene and swaps the sprite frames and a
test-only animation adapter at runtime; it does not change the default scene
or its existing assets. Movement, grid completion, Shift retiming and camera
come from the existing lab controller. It hides furniture and clears collision
obstacles for a repeatable unobstructed view. The adapter preserves the
existing walk/run phase-transfer code but uses the common scale and idle frames
of this manifest, so this is not a test of the old art-specific idle tween or
investigation action. The main game remains unchanged.

```powershell
& 'D:\Tools\Godot\godot_console.exe' --path game --windowed --resolution 640x360 --position 0,0 --fixed-fps 60 --script res://tests/sprite_3d_lab_runner.gd -- capture
```

The argument `capture` may be omitted to use arrow keys and Shift manually.
With capture, each of the four initial directions gets 360 numbered PNGs and
`telemetry.csv` under the Git-ignored `tmp/sprite-3d-lab/`: idle, walk, Shift-on, Shift-off,
release and settle, perpendicular turn, and another release/settle. The CSV
includes current/target grid cells, moving flag, position, animation and an
optional support point. It records scripted input, not human testing, and must
be visually reviewed. Existing capture directories are never overwritten.

For at least three full cycles per moving state, calculate the longest walk and
run cycle duration in seconds from the manifest, multiply by 3 and 60, round
up, and add a few samples for transitions. Supply this as `hold_samples=N`
after the `--` delimiter. This sets both walk and run holds to `N` fixed-FPS
samples. Long holds expand only the isolated test camera's bounds so the
character remains visible after walking beyond the lab map; they still use the
original lab grid movement. Confirm the actual animation-frame coverage and
loop count in the CSV rather than assuming the requested count happened.

For experiments, `walk_speed=100 run_speed=200` override movement speeds only
in the isolated test scene; they do not modify the game defaults. The actual
values and requested holds are saved in `test_parameters.json`.
