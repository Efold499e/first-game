extends Node2D
## Independent preview only. It does not exercise the production grid controller.
## The manifest references PNGs relative to its own directory.

const DIRECTIONS := ["down", "left", "right", "up"]
const MOTIONS := ["idle", "walk", "run"]
const VECTORS := {"down": Vector2.DOWN, "left": Vector2.LEFT, "right": Vector2.RIGHT, "up": Vector2.UP}
var manifest_path := "res://assets/sprite_3d_qa/manifest.json"
var output_path := "res://../tmp/sprite-3d-preview"
var entries: Dictionary = {}
var source_manifest_sha256 := ""
var canvas_size := Vector2.ZERO
var anchor := Vector2.ZERO
var sprite_scale := 1.0
var player: Node2D
var sprite: Sprite2D
var camera: Camera2D
var facing := "down"
var motion := "idle"
var elapsed := 0.0
var frame_index := 0
var current_frame: Dictionary = {}
var failed := false
var capture := false
var walk_speed := 100.0
var run_speed := 200.0

func _ready() -> void:
    for arg in OS.get_cmdline_user_args():
        if arg.begins_with("manifest="):
            manifest_path = arg.trim_prefix("manifest=")
        elif arg.begins_with("output="):
            output_path = arg.trim_prefix("output=")
        elif arg == "capture":
            capture = true
    if not _load_manifest():
        get_tree().quit(1)
        return
    if not InputMap.has_action("run"):
        InputMap.add_action("run")
        var key := InputEventKey.new()
        key.physical_keycode = KEY_SHIFT
        InputMap.action_add_event("run", key)
    player = Node2D.new()
    add_child(player)
    sprite = Sprite2D.new()
    sprite.centered = false
    sprite.scale = Vector2.ONE * sprite_scale
    sprite.position = -anchor * sprite_scale
    player.add_child(sprite)
    camera = Camera2D.new()
    player.add_child(camera)
    camera.make_current()
    _update_frame()
    if capture:
        _capture.call_deferred()

func _error(message: String) -> bool:
    push_error(message)
    failed = true
    return false

func _number(value: Variant) -> bool:
    return (typeof(value) == TYPE_INT or typeof(value) == TYPE_FLOAT) and is_finite(float(value))

func _pair(value: Variant) -> bool:
    return value is Array and value.size() == 2 and _number(value[0]) and _number(value[1])

func _load_manifest() -> bool:
    if not FileAccess.file_exists(manifest_path):
        return _error("Missing manifest: " + manifest_path)
    source_manifest_sha256 = FileAccess.get_sha256(manifest_path)
    var result: Variant = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
    if not result is Dictionary:
        return _error("Invalid manifest JSON")
    var data: Dictionary = result
    if not data.has_all(["canvas", "anchor", "display_height", "animations"]):
        return _error("Manifest missing canvas, anchor, display_height or animations")
    if not _pair(data.canvas) or not _pair(data.anchor):
        return _error("Canvas and anchor must each be two finite numbers")
    if not _number(data.display_height):
        return _error("display_height must be a finite number")
    canvas_size = Vector2(float(data.canvas[0]), float(data.canvas[1]))
    anchor = Vector2(float(data.anchor[0]), float(data.anchor[1]))
    if canvas_size.x <= 0.0 or canvas_size.y <= 0.0 or float(data.display_height) <= 0.0:
        return _error("Invalid canvas or display height")
    if canvas_size.x != floorf(canvas_size.x) or canvas_size.y != floorf(canvas_size.y):
        return _error("Canvas dimensions must be integer pixels")
    if anchor.x < 0.0 or anchor.y < 0.0 or anchor.x > canvas_size.x or anchor.y > canvas_size.y:
        return _error("Anchor lies outside the common canvas")
    sprite_scale = float(data.display_height) / canvas_size.y
    if not data.animations is Dictionary:
        return _error("animations must be an object")
    for action: String in MOTIONS:
        if not data.animations.has(action) or not data.animations[action] is Dictionary:
            return _error("Missing action " + action)
        entries[action] = {}
        for direction: String in DIRECTIONS:
            if not data.animations[action].has(direction) or not data.animations[action][direction] is Array or data.animations[action][direction].is_empty():
                return _error("Missing frames for %s/%s" % [action, direction])
            var frame_list: Array = []
            for raw: Variant in data.animations[action][direction]:
                if not raw is Dictionary or not raw.has_all(["file", "seconds"]):
                    return _error("Invalid frame for %s/%s" % [action, direction])
                if not raw.file is String or raw.file.is_empty() or raw.file.is_absolute_path() or ":" in raw.file:
                    return _error("Frame file must be a relative path for %s/%s" % [action, direction])
                if not _number(raw.seconds) or float(raw.seconds) <= 0.0:
                    return _error("Invalid frame duration for %s/%s" % [action, direction])
                if raw.has("contact") and (not _pair(raw.contact) or float(raw.contact[0]) < 0.0 or float(raw.contact[1]) < 0.0 or float(raw.contact[0]) > canvas_size.x or float(raw.contact[1]) > canvas_size.y):
                    return _error("Invalid support contact for %s/%s" % [action, direction])
                var file := manifest_path.get_base_dir().path_join(str(raw.file))
                var img := Image.new()
                if img.load(ProjectSettings.globalize_path(file)) != OK:
                    return _error("Cannot load image: " + file)
                if Vector2(img.get_size()) != canvas_size:
                    return _error("Incorrect canvas: " + file)
                if img.detect_alpha() == Image.ALPHA_NONE or not img.get_used_rect().has_area():
                    return _error("Frame must contain a visible figure and actual transparency: " + file)
                var item: Dictionary = raw.duplicate()
                item.texture = ImageTexture.create_from_image(img)
                item.source_path = ProjectSettings.globalize_path(file)
                item.source_sha256 = FileAccess.get_sha256(file)
                frame_list.append(item)
            entries[action][direction] = frame_list
    return true

func write_capture_provenance(directory: String, kind: String, expected_samples: int) -> bool:
    var file := FileAccess.open(directory.path_join("capture_source.json"), FileAccess.WRITE)
    if file == null:
        return _error("Cannot create capture source record")
    var records: Array = []
    for action: String in MOTIONS:
        for direction: String in DIRECTIONS:
            for frame: int in range(entries[action][direction].size()):
                var item: Dictionary = entries[action][direction][frame]
                records.append({"action": action, "direction": direction, "index": frame,
                                "path": item.source_path, "sha256": item.source_sha256})
    file.store_string(JSON.stringify({"manifest_path": ProjectSettings.globalize_path(manifest_path),
                                      "manifest_sha256": source_manifest_sha256,
                                      "frames": records, "input": "scripted",
                                      "capture_kind": kind,
                                      "expected_samples_per_direction": expected_samples,
                                      "user_args": Array(OS.get_cmdline_user_args())}, "  "))
    file.close()
    return true

func prepare_capture(directory: String, kind: String, expected_samples: int) -> bool:
    if DirAccess.dir_exists_absolute(directory):
        if not DirAccess.get_files_at(directory).is_empty() or not DirAccess.get_directories_at(directory).is_empty():
            return _error("Capture directory must be new or empty: " + directory)
    elif DirAccess.make_dir_recursive_absolute(directory) != OK:
        return _error("Cannot create capture directory: " + directory)
    return write_capture_provenance(directory, kind, expected_samples)

func _process(delta: float) -> void:
    if failed or player == null:
        return
    var previous_facing := facing
    var direction := Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
    # Restrict to four directions as in the existing grid prototype.
    if direction != Vector2.ZERO:
        if absf(direction.x) >= absf(direction.y):
            direction = Vector2(signf(direction.x), 0)
            facing = "right" if direction.x > 0 else "left"
        else:
            direction = Vector2(0, signf(direction.y))
            facing = "down" if direction.y > 0 else "up"
    var next_motion := "idle" if direction == Vector2.ZERO else ("run" if Input.is_action_pressed("run") else "walk")
    if next_motion != motion:
        # Transfer the fractional cycle between moving states only.
        var phase := _phase() if motion != "idle" and next_motion != "idle" and facing == previous_facing else 0.0
        motion = next_motion
        elapsed = phase * _cycle_duration()
    elif facing != previous_facing:
        elapsed = 0.0
    player.position += direction * (run_speed if motion == "run" else walk_speed) * delta
    elapsed += delta
    _update_frame()

func _cycle_duration() -> float:
    var seconds := 0.0
    for item: Dictionary in entries[motion][facing]:
        seconds += float(item.seconds)
    return seconds

func _phase() -> float:
    var total := _cycle_duration()
    return fposmod(elapsed, total) / total if total > 0.0 else 0.0

func _update_frame() -> void:
    var time := fposmod(elapsed, _cycle_duration())
    var frames: Array = entries[motion][facing]
    frame_index = 0
    for i in range(frames.size()):
        if time < float(frames[i].seconds):
            frame_index = i
            break
        time -= float(frames[i].seconds)
    current_frame = frames[frame_index]
    sprite.texture = current_frame.texture

func _draw() -> void:
    draw_rect(Rect2(-5000, -5000, 10000, 10000), Color("d9ddde"))
    for n in range(-62, 63):
        draw_line(Vector2(n * 80, -5000), Vector2(n * 80, 5000), Color("bdc5c6"), 1.0)
        draw_line(Vector2(-5000, n * 80), Vector2(5000, n * 80), Color("bdc5c6"), 1.0)

func _capture() -> void:
    var output := ProjectSettings.globalize_path(output_path)
    if not prepare_capture(output, "independent_preview", 210):
        get_tree().quit(1)
        return
    for direction: String in DIRECTIONS:
        var folder := output.path_join(direction)
        DirAccess.make_dir_recursive_absolute(folder)
        var log := FileAccess.open(folder.path_join("telemetry.csv"), FileAccess.WRITE)
        if log == null:
            _error("Cannot create telemetry")
            get_tree().quit(1)
            return
        log.store_line("sample,motion,direction,frame,player_x,player_y,contact_world_x,contact_world_y")
        player.position = Vector2.ZERO
        facing = direction
        motion = "idle"
        elapsed = 0.0
        for i in range(210):
            if i == 20:
                Input.action_press("ui_" + direction)
            if i == 80:
                Input.action_press("run")
            if i == 150:
                Input.action_release("run")
            if i == 180:
                Input.action_release("ui_" + direction)
            await get_tree().process_frame
            await RenderingServer.frame_post_draw
            var contact_x := ""
            var contact_y := ""
            if current_frame.has("contact") and current_frame.contact is Array and current_frame.contact.size() == 2:
                var p := player.position + (Vector2(float(current_frame.contact[0]), float(current_frame.contact[1])) - anchor) * sprite_scale
                contact_x = str(p.x)
                contact_y = str(p.y)
            log.store_line("%d,%s,%s,%d,%.6f,%.6f,%s,%s" % [i, motion, facing, frame_index, player.position.x, player.position.y, contact_x, contact_y])
            var image := get_viewport().get_texture().get_image()
            if image.save_png(folder.path_join("frame-%03d.png" % i)) != OK:
                _error("Cannot save capture frame")
                get_tree().quit(1)
                return
        Input.action_release("run")
        Input.action_release("ui_" + direction)
        log.close()
    print("SPRITE_3D_PREVIEW_CAPTURE_OK four directions, 840 frames; independent preview, not production controller")
    get_tree().quit(0)
