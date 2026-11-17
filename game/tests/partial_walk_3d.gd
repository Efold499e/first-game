extends Node2D
## Partial sample only: one direction and one action. There is no invented idle,
## run, or other direction. The last walk frame freezes after finishing a grid.
const GRID_SIZE := 80.0
const GRID_SECONDS := 0.52
const TARGET_VISIBLE_HEIGHT := 133.0
const CAPTURE_SAMPLES := 420
var report_path := "res://../output/protagonist-3d/walk9-board-test-v2-frames/split_report.json"
var output_path := "res://../tmp/partial-walk-3d"
var do_capture := false
var frames: Array = []
var canvas := Vector2.ZERO
var anchor := Vector2.ZERO
var render_scale := 1.0
var cycle_duration := 0.0
var cycle_seconds_override := 0.0
var grid_seconds := GRID_SECONDS
var playback_factor := 1.0
var clock := 0.0
var frame_index := 0
var frame_progress := 0.0
var player: Node2D
var sprite: Sprite2D
var status: Label
var grid_x := 0
var target_x := 0
var moving := false
var step_elapsed := 0.0
var step_start := 0.0
var source_sha := ""

func _ready() -> void:
    for arg: String in OS.get_cmdline_user_args():
        if arg == "capture":
            do_capture = true
        elif arg.begins_with("report="):
            report_path = arg.trim_prefix("report=")
        elif arg.begins_with("output="):
            output_path = arg.trim_prefix("output=")
        elif arg.begins_with("speed="):
            var speed := float(arg.trim_prefix("speed="))
            if not is_finite(speed) or speed <= 0.0:
                _fail("speed must be positive and finite")
                get_tree().quit(1)
                return
            grid_seconds = GRID_SIZE / speed
        elif arg.begins_with("cycle="):
            cycle_seconds_override = float(arg.trim_prefix("cycle="))
            if not is_finite(cycle_seconds_override) or cycle_seconds_override <= 0.0:
                _fail("cycle must be positive and finite")
                get_tree().quit(1)
                return
    if not _load_sample():
        get_tree().quit(1)
        return
    if cycle_seconds_override > 0.0:
        playback_factor = cycle_duration / cycle_seconds_override
    player = Node2D.new()
    add_child(player)
    sprite = Sprite2D.new()
    sprite.centered = false
    sprite.scale = Vector2.ONE * render_scale
    sprite.position = -anchor * render_scale
    player.add_child(sprite)
    var camera := Camera2D.new()
    camera.position_smoothing_enabled = false
    player.add_child(camera)
    camera.make_current()
    var layer := CanvasLayer.new()
    add_child(layer)
    status = Label.new()
    status.position = Vector2(40, 30)
    status.add_theme_font_size_override("font_size", 30)
    layer.add_child(status)
    _update_visual()
    if do_capture:
        _capture.call_deferred()

func _fail(message: String) -> bool:
    push_error(message)
    return false

func _load_sample() -> bool:
    if not FileAccess.file_exists(report_path):
        return _fail("Missing partial-sample split report: " + report_path)
    source_sha = FileAccess.get_sha256(report_path)
    var raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(report_path))
    if not raw is Dictionary or not raw.has_all(["frame_canvas", "cells"]):
        return _fail("Invalid split report")
    if not raw.frame_canvas is Array or raw.frame_canvas.size() != 2 or not raw.cells is Array or raw.cells.size() != 9:
        return _fail("Expected exactly nine frames and one common canvas")
    canvas = Vector2(float(raw.frame_canvas[0]), float(raw.frame_canvas[1]))
    if canvas.x <= 0 or canvas.y <= 0:
        return _fail("Invalid frame canvas")
    var heights: Array[float] = []
    var bottoms: Array[float] = []
    for i in range(9):
        var item: Variant = raw.cells[i]
        if not item is Dictionary or not item.has_all(["action", "direction", "index", "seconds", "output_file", "visible_bbox"]):
            return _fail("Missing sample frame metadata")
        if item.action != "walk" or item.direction != "left" or int(item.index) != i or float(item.seconds) <= 0:
            return _fail("Sample must contain ordered left-walk frames 0–8 only")
        if not item.visible_bbox is Array or item.visible_bbox.size() != 4:
            return _fail("Invalid foreground bounds")
        var height := float(item.visible_bbox[3]) - float(item.visible_bbox[1])
        if height <= 0:
            return _fail("Invalid visible height")
        heights.append(height)
        bottoms.append(float(item.visible_bbox[3]))
        var path := report_path.get_base_dir().path_join(str(item.output_file))
        var image := Image.new()
        if image.load(ProjectSettings.globalize_path(path)) != OK or Vector2(image.get_size()) != canvas:
            return _fail("Cannot load exact common-canvas image " + path)
        if image.detect_alpha() == Image.ALPHA_NONE or not image.get_used_rect().has_area():
            return _fail("Frame is empty or has no actual transparency: " + path)
        var duration := float(item.seconds)
        cycle_duration += duration
        frames.append({"texture": ImageTexture.create_from_image(image), "seconds": duration,
                       "path": ProjectSettings.globalize_path(path), "sha256": FileAccess.get_sha256(path),
                       "bottom": float(item.visible_bbox[3]), "visible_height": height})
    heights.sort()
    bottoms.sort()
    render_scale = TARGET_VISIBLE_HEIGHT / heights[4]
    # Explicit provisional common origin: center of canvas, median lowest alpha.
    # It is not a measured supporting-shoe contact point.
    anchor = Vector2(canvas.x * 0.5, bottoms[4])
    return true

func _process(delta: float) -> void:
    if player == null:
        return
    if not moving and Input.is_action_pressed("ui_left"):
        moving = true
        target_x = grid_x - 1
        step_elapsed = 0.0
        step_start = player.position.x
    if moving:
        clock += delta * playback_factor
        step_elapsed = minf(step_elapsed + delta, grid_seconds)
        player.position.x = lerpf(step_start, float(target_x) * GRID_SIZE, step_elapsed / grid_seconds)
        if step_elapsed >= grid_seconds:
            player.position.x = float(target_x) * GRID_SIZE
            grid_x = target_x
            moving = false
    _update_visual()

func _update_visual() -> void:
    var remaining := fposmod(clock, cycle_duration)
    frame_index = 0
    for i in range(frames.size()):
        if remaining < float(frames[i].seconds):
            frame_index = i
            break
        remaining -= float(frames[i].seconds)
    frame_progress = remaining / float(frames[frame_index].seconds)
    sprite.texture = frames[frame_index].texture
    status.text = "PARTIAL TEST: LEFT WALK ONLY  |  hold LEFT  |  " + ("WALK" if moving else "FROZEN WALK FRAME")

func _draw() -> void:
    draw_rect(Rect2(-10000, -10000, 20000, 20000), Color("d9ddde"))
    for n in range(-125, 126):
        draw_line(Vector2(n * GRID_SIZE, -10000), Vector2(n * GRID_SIZE, 10000), Color("bdc5c6"), 1.0)
        draw_line(Vector2(-10000, n * GRID_SIZE), Vector2(10000, n * GRID_SIZE), Color("bdc5c6"), 1.0)

func _capture() -> void:
    var output := ProjectSettings.globalize_path(output_path)
    if DirAccess.dir_exists_absolute(output):
        if not DirAccess.get_files_at(output).is_empty() or not DirAccess.get_directories_at(output).is_empty():
            _fail("Capture directory must be new or empty: " + output)
            get_tree().quit(1)
            return
    elif DirAccess.make_dir_recursive_absolute(output) != OK:
        _fail("Cannot create capture directory: " + output)
        get_tree().quit(1)
        return
    var source_file := FileAccess.open(output.path_join("capture_source.json"), FileAccess.WRITE)
    if source_file == null:
        _fail("Cannot create capture source record")
        get_tree().quit(1)
        return
    var frame_records: Array = []
    for i in range(frames.size()):
        frame_records.append({"action": "walk", "direction": "left", "index": i,
                              "path": frames[i].path, "sha256": frames[i].sha256})
    source_file.store_string(JSON.stringify({"manifest_path": ProjectSettings.globalize_path(report_path),
        "manifest_sha256": source_sha, "frames": frame_records, "input": "scripted",
        "capture_kind": "partial_left_walk_only", "expected_samples_per_direction": CAPTURE_SAMPLES,
        "assumptions": {"target_visible_height_scene_units": TARGET_VISIBLE_HEIGHT,
            "scale": render_scale, "canvas": [canvas.x, canvas.y], "anchor": [anchor.x, anchor.y],
            "anchor_method": "canvas horizontal center and median visible alpha bottom; not a support contact",
            "grid_scene_units": GRID_SIZE, "seconds_per_grid": grid_seconds,
            "speed_scene_units_per_second": GRID_SIZE / grid_seconds,
            "cycle_seconds": cycle_duration / playback_factor, "idle": "none; frozen last walk frame",
            "support_contacts": "not annotated; cannot infer slip from visible alpha bottom"}}, "  "))
    source_file.close()
    var folder := output.path_join("left")
    DirAccess.make_dir_recursive_absolute(folder)
    var log := FileAccess.open(folder.path_join("telemetry.csv"), FileAccess.WRITE)
    if log == null:
        _fail("Cannot create capture telemetry")
        get_tree().quit(1)
        return
    log.store_line("sample,input,display,frame,frame_progress,player_x,player_y,grid_x,target_x,moving,visible_alpha_bottom_world_y,support_contact")
    for i in range(CAPTURE_SAMPLES):
        if i == 20:
            Input.action_press("ui_left")
        if i == 320:
            Input.action_release("ui_left")
        await get_tree().process_frame
        await RenderingServer.frame_post_draw
        var bottom_y: float = player.position.y + (float(frames[frame_index].bottom) - anchor.y) * render_scale
        log.store_line("%d,%s,%s,%d,%.6f,%.6f,%.6f,%d,%d,%s,%.6f,unannotated" % [i,
            "left" if i >= 20 and i < 320 else "", "walk_left" if moving else "frozen_walk_left",
            frame_index, frame_progress, player.position.x, player.position.y, grid_x, target_x, str(moving), bottom_y])
        if get_viewport().get_texture().get_image().save_png(folder.path_join("frame-%03d.png" % i)) != OK:
            _fail("Cannot save capture PNG")
            get_tree().quit(1)
            return
    Input.action_release("ui_left")
    log.close()
    print("PARTIAL_LEFT_WALK_CAPTURE_OK: scripted input; no other actions or directions; not human play")
    get_tree().quit(0)
