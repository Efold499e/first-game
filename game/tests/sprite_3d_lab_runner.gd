extends SceneTree
## Inject an isolated manifest into the existing lab scene and grid controller.
## Run with -- capture to save scripted input/frames, otherwise interactively.
const Preview = preload("res://tests/sprite_3d_preview.gd")
const Adapter = preload("res://tests/sprite_3d_lab_motion.gd")
const PlaytestDebug = preload("res://tests/sprite_3d_playtest_debug.gd")
const DIRS := ["down", "left", "right", "up"]
const ACTIONS := ["idle", "walk", "run"]
var source: Node2D
var lab: Node2D
var do_capture := false
var manifest := "res://assets/sprite_3d_qa/manifest.json"
var output_path := "res://../tmp/sprite-3d-lab"
var hold_samples := 0
var walk_speed_override := 0.0
var run_speed_override := 0.0
var playtest := false
var playtest_smoke := false

func _finalize() -> void:
    if is_instance_valid(source):
        source.free()

func _initialize() -> void:
    for arg: String in OS.get_cmdline_user_args():
        if arg == "capture":
            do_capture = true
        elif arg == "playtest":
            playtest = true
        elif arg == "playtest-smoke":
            playtest = true
            playtest_smoke = true
        elif arg.begins_with("manifest="):
            manifest = arg.trim_prefix("manifest=")
        elif arg.begins_with("output="):
            output_path = arg.trim_prefix("output=")
        elif arg.begins_with("hold_samples="):
            var raw_samples := arg.trim_prefix("hold_samples=")
            if not raw_samples.is_valid_int() or int(raw_samples) <= 0:
                push_error("hold_samples must be a positive integer")
                quit(1)
                return
            hold_samples = int(raw_samples)
        elif arg.begins_with("walk_speed="):
            walk_speed_override = float(arg.trim_prefix("walk_speed="))
            if not is_finite(walk_speed_override) or walk_speed_override <= 0:
                push_error("walk_speed must be positive and finite")
                quit(1)
                return
        elif arg.begins_with("run_speed="):
            run_speed_override = float(arg.trim_prefix("run_speed="))
            if not is_finite(run_speed_override) or run_speed_override <= 0:
                push_error("run_speed must be positive and finite")
                quit(1)
                return
    _run.call_deferred()

func _run() -> void:
    source = Preview.new()
    source.manifest_path = manifest
    if not source._load_manifest():
        source.free()
        source = null
        quit(1)
        return
    lab = load("res://scenes/explore/lab_prototype.tscn").instantiate()
    root.add_child(lab)
    await process_frame
    if walk_speed_override > 0:
        lab.walk_speed = walk_speed_override
    if run_speed_override > 0:
        lab.run_speed = run_speed_override
    print("SPRITE_3D_LAB_SPEEDS: walk=", lab.walk_speed, " run=", lab.run_speed,
        " (test-only overrides; not game defaults)")
    var animated: AnimatedSprite2D = lab.player
    var align := Callable(lab, "_align_player_frame")
    if animated.frame_changed.is_connected(align):
        animated.frame_changed.disconnect(align)
    if animated.animation_changed.is_connected(align):
        animated.animation_changed.disconnect(align)
    lab.character_motion._clear_motion()
    var on_finish := Callable(lab.character_motion, "_on_animation_finished")
    if animated.animation_finished.is_connected(on_finish):
        animated.animation_finished.disconnect(on_finish)
    lab.character_motion.queue_free()
    var frames := SpriteFrames.new()
    frames.remove_animation("default")
    for action: String in ACTIONS:
        for direction: String in DIRS:
            var name := action + "_" + direction
            frames.add_animation(name)
            frames.set_animation_speed(name, 1.0)
            frames.set_animation_loop(name, true)
            for item: Dictionary in source.entries[action][direction]:
                frames.add_frame(name, item.texture, float(item.seconds))
    animated.sprite_frames = frames
    animated.material = null
    animated.offset = source.canvas_size * 0.5 - source.anchor
    var motion := Adapter.new()
    lab.add_child(motion)
    lab.character_motion = motion
    motion.base_scale = Vector2.ONE * source.sprite_scale
    motion.walk_scale = source.sprite_scale
    motion.run_scale = source.sprite_scale
    motion.run_scales = {}
    motion.setup(animated)
    motion.idle(lab.facing if playtest else "down")
    if playtest:
        # Keep the real laboratory, collisions, camera and interaction UI.
        lab.player_grid = Vector2i(20, 21)
        lab.player.position = lab._cell_pos(lab.player_grid)
        lab._set_closeup(true)
        lab.camera.position_smoothing_enabled = false
        lab.camera.reset_smoothing()
        var debug := PlaytestDebug.new()
        root.add_child(debug)
        debug.setup(lab)
        print("SPRITE_3D_PLAYTEST_READY: laboratory map, movement debug, close-up")
        if playtest_smoke:
            assert(not lab.audit_blank and not lab.blocked.is_empty())
            assert(is_equal_approx(lab.walk_speed, 100.0) and is_equal_approx(lab.run_speed, 200.0))
            debug._set_value("walk_speed", 110.0)
            assert(is_equal_approx(lab.walk_speed, 110.0))
            debug._set_value("walk_speed", 100.0)
            debug._set_value("walk_cycle", 0.75)
            assert(is_equal_approx(animated.sprite_frames.get_animation_speed("walk_left"), 0.8))
            debug._set_value("walk_step", 42.9)
            assert(is_equal_approx(float(debug.values.walk_cycle), 0.858))
            debug._set_value("walk_cycle", 0.6)
            await RenderingServer.frame_post_draw
            await RenderingServer.frame_post_draw
            var screenshot := ProjectSettings.globalize_path("res://../tmp/sprite-3d-playtest-smoke.png")
            var err := root.get_texture().get_image().save_png(screenshot)
            print("SPRITE_3D_PLAYTEST_SCREENSHOT=", err, " ", screenshot)
            var start_pos: Vector2 = lab.player.position
            Input.action_press("ui_left")
            await create_timer(0.3).timeout
            assert(lab.player.position.x < start_pos.x and String(lab.player.animation) == "walk_left")
            Input.action_press("run")
            await create_timer(0.3).timeout
            assert(String(lab.player.animation) == "run_left")
            Input.action_release("run")
            Input.action_release("ui_left")
            print("SPRITE_3D_PLAYTEST_INPUT_OK: walk, run, controls and laboratory collision map")
            source.free()
            source = null
            quit(0 if err == OK else 1)
        return
    # Keep the real controller/camera, but remove obstructions and visual noise.
    lab.audit_blank = true
    lab.audit_grid = true
    lab.blocked.clear()
    lab.queue_redraw()
    for child in lab.world.get_children():
        if child != lab.player and child is CanvasItem:
            child.hide()
    for child in lab.get_children():
        if child is CanvasLayer:
            child.hide()
    lab.camera.position_smoothing_enabled = false
    lab.camera.zoom = Vector2.ONE
    if hold_samples > 70:
        # Extended captures can travel beyond the prototype map. Keep the
        # unobstructed test camera centered without changing grid motion.
        lab.camera.limit_left = -100000
        lab.camera.limit_top = -100000
        lab.camera.limit_right = 100000
        lab.camera.limit_bottom = 100000
    lab.player_grid = Vector2i(20, 14)
    lab.player.position = lab._cell_pos(lab.player_grid)
    lab.camera.reset_smoothing()
    print("SPRITE_3D_LAB_READY: real grid controller; test-only animation adapter")
    if do_capture:
        var ok := await _capture()
        source.free()
        source = null
        quit(0 if ok else 1)

func _capture() -> bool:
    var output := ProjectSettings.globalize_path(output_path)
    var walk_hold := hold_samples if hold_samples > 0 else 60
    var run_hold := hold_samples if hold_samples > 0 else 70
    var shift_on := 20 + walk_hold
    var shift_off := shift_on + run_hold
    var release_direction := shift_off + 30
    var turn_on := release_direction + 60
    var turn_off := turn_on + 60
    var end_sample := turn_off + 60
    if not source.prepare_capture(output, "lab_grid", end_sample):
        return false
    var parameters := FileAccess.open(output.path_join("test_parameters.json"), FileAccess.WRITE)
    if parameters == null:
        push_error("Cannot save test parameters")
        return false
    parameters.store_string(JSON.stringify({"walk_speed": lab.walk_speed, "run_speed": lab.run_speed,
        "walk_speed_override": walk_speed_override, "run_speed_override": run_speed_override,
        "hold_samples": hold_samples, "note": "test-only; not production defaults"}, "  "))
    parameters.close()
    for direction: String in DIRS:
        # Isolate each replay. A previous grid tween may otherwise fire after
        # the player has been repositioned for the next direction.
        for action_name in ["ui_down", "ui_left", "ui_right", "ui_up", "run"]:
            Input.action_release(action_name)
        if lab.movement_tween and lab.movement_tween.is_valid():
            lab.movement_tween.kill()
        lab.movement_tween = null
        var folder := output.path_join(direction)
        DirAccess.make_dir_recursive_absolute(folder)
        var log := FileAccess.open(folder.path_join("telemetry.csv"), FileAccess.WRITE)
        if log == null:
            push_error("Cannot create " + folder)
            return false
        log.store_line("sample,input,animation,frame,grid_x,grid_y,moving,target_x,target_y,player_x,player_y,contact_world_x,contact_world_y,pressed_down,pressed_left,pressed_right,pressed_up,pressed_run")
        lab.player_grid = Vector2i(20, 14)
        lab.player.position = lab._cell_pos(lab.player_grid)
        lab.moving = false
        lab.facing = direction
        lab.movement_direction = ""
        lab.character_motion.idle(direction)
        lab.camera.reset_smoothing()
        var turn := "right" if direction in ["down", "up"] else "down"
        for i in range(end_sample):
            if i == 20:
                Input.action_press("ui_" + direction)
            if i == shift_on:
                Input.action_press("run")
            if i == shift_off:
                Input.action_release("run")
            if i == release_direction:
                Input.action_release("ui_" + direction)
            if i == turn_on:
                Input.action_press("ui_" + turn)
            if i == turn_off:
                Input.action_release("ui_" + turn)
            await process_frame
            await RenderingServer.frame_post_draw
            var anim := String(lab.player.animation)
            var parts := anim.split("_")
            var item: Dictionary = source.entries[parts[0]][parts[1]][lab.player.frame]
            var contact_x := ""
            var contact_y := ""
            if item.has("contact") and item.contact is Array and item.contact.size() == 2:
                var point: Vector2 = lab.player.position + (Vector2(float(item.contact[0]), float(item.contact[1])) - source.anchor) * source.sprite_scale
                contact_x = str(point.x)
                contact_y = str(point.y)
            var active_input := direction if i >= 20 and i < release_direction else (turn if i >= turn_on and i < turn_off else "")
            log.store_line("%d,%s,%s,%d,%d,%d,%s,%d,%d,%.6f,%.6f,%s,%s,%s,%s,%s,%s,%s" % [i, active_input, anim, lab.player.frame, lab.player_grid.x, lab.player_grid.y, str(lab.moving), lab.movement_target.x, lab.movement_target.y, lab.player.position.x, lab.player.position.y, contact_x, contact_y,
                str(Input.is_action_pressed("ui_down")), str(Input.is_action_pressed("ui_left")),
                str(Input.is_action_pressed("ui_right")), str(Input.is_action_pressed("ui_up")),
                str(Input.is_action_pressed("run"))])
            if root.get_texture().get_image().save_png(folder.path_join("frame-%03d.png" % i)) != OK:
                push_error("Failed to save image")
                return false
        log.close()
    print("SPRITE_3D_LAB_CAPTURE_OK: four directions; scripted input, not human play")
    return true
