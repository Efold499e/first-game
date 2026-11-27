extends SceneTree
## Drive the optional painted preview through the same inputs as the demo.

var world: Node3D
var preview: Node3D
var report: Dictionary = {}
var capture_root: String = ""
var images: int = 0


func _initialize() -> void:
	for option: String in OS.get_cmdline_user_args():
		if option.begins_with("--capture-painted="):
			capture_root = option.trim_prefix("--capture-painted=")
			DirAccess.make_dir_recursive_absolute(capture_root)
		if option.begins_with("--physics-hz="):
			Engine.physics_ticks_per_second = option.get_slice("=", 1).to_int()
	call_deferred("_run")


func _check(label: String, passed: bool, details: String = "") -> void:
	report[label] = passed
	print(("PASS " if passed else "FAIL ") + label + " " + details)


func _key(code: int, pressed: bool) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.physical_keycode = code
	event.pressed = pressed
	Input.parse_input_event(event)


func _tick() -> void:
	await physics_frame
	await process_frame


func _capture(filename: String) -> void:
	if capture_root.is_empty() or DisplayServer.get_name() == "headless":
		return
	await RenderingServer.frame_post_draw
	var path: String = capture_root.path_join(filename + ".png")
	if root.get_texture().get_image().save_png(path) == OK:
		images += 1


func _probe_stop_entries() -> void:
	var exercised: Dictionary = {}
	for phase: int in range(12):
		world.player.reset_at(world.p(9.25, 5.6, .15))
		world.player.facing = Vector2.RIGHT
		for index: int in range(8):
			await _tick()
		_key(KEY_D, true)
		var release_at: float = maxf(0., (phase-.5)*preview.distance_per_frame)
		for tick: int in range(Engine.physics_ticks_per_second * 2):
			await _tick()
			if preview.clip == preview.Clip.WALK and preview.clip_travel >= release_at:
				break
		_key(KEY_D, false)
		for tick: int in range(ceili(Engine.physics_ticks_per_second/preview.fps)+3):
			await _tick()
			if preview.clip == preview.Clip.STOP:
				var file: String = preview.walk_frames[phase]["file"]
				if (preview.active_stop_index == phase and preview.frame_index == 0
					and preview.sprite_material.albedo_texture == preview.textures[file]):
					exercised[phase] = true
				break
	_check("all twelve stop entries share their contact frame with the walk", exercised.size() == 12,
		"%d/12 %s" % [exercised.size(), exercised.keys()])


func _probe_short_release() -> void:
	var flashes: Array[String] = []
	for hold: float in [.05, .14, .23, .34, .40, .49, .58, .66, .75, .84]:
		world.player.reset_at(world.p(9.25, 5.6, .15))
		world.player.facing = Vector2.RIGHT
		for index: int in range(8):
			await _tick()
		_key(KEY_D, true)
		for index: int in range(roundi(Engine.physics_ticks_per_second * hold)):
			await _tick()
		_key(KEY_D, false)
		for index: int in range(ceili(Engine.physics_ticks_per_second * .84)):
			await _tick()
			if not preview.sprite.visible or world.player.avatar.visible or preview.art.visible:
				flashes.append("hold=%.2f tick=%d clip=%d speed=%.4f" %
					[hold, index, preview.clip, world.player.actual_speed])
	_check("short presses stay on the painted character through release",
		flashes.is_empty(), str(flashes))


func _probe_appearance_switch() -> void:
	var prior_x: float = world.player.position.x
	var prior_progress: float = preview.clip_travel
	_key(KEY_F11, true)
	await _tick()
	_key(KEY_F11, false)
	await _tick()
	await _tick()
	var file: String = preview.walk_frames[preview.frame_index]["file"]
	_check("F11 switches to A while the walk continues",
		not preview.showing_refined and preview.clip == preview.Clip.WALK
		and world.player.position.x > prior_x and preview.clip_travel > prior_progress
		and preview.sprite_material.albedo_texture == preview.baseline_textures[file])
	_key(KEY_F11, true)
	await _tick()
	_key(KEY_F11, false)
	await _tick()
	await _tick()
	file = preview.walk_frames[preview.frame_index]["file"]
	_check("F11 restores the C animation",
		preview.showing_refined and preview.clip == preview.Clip.WALK
		and preview.sprite_material.albedo_texture == preview.refined_textures[file])


func _probe_idle_loop() -> void:
	var origin: Vector3 = world.player.global_position
	var seen: Dictionary = {}
	for tick: int in range(roundi(Engine.physics_ticks_per_second*2.6)):
		await _tick()
		seen[preview.idle_index] = true
	_check("C plays all 30 idle frames at a fixed ground position",
		seen.size() == 30 and world.player.global_position.distance_to(origin) < .001)


func _run() -> void:
	create_timer(60).timeout.connect(func() -> void: quit(2))
	root.content_scale_size = Vector2i(960, 600)
	world = load("res://main.tscn").instantiate()
	root.add_child(world)
	preview = world.get_node_or_null("G01Preview")
	_check("preview bundle loaded", is_instance_valid(preview) and preview.bundle_valid)
	if not report["preview bundle loaded"]:
		quit(1)
		return
	for index: int in range(12):
		await _tick()
	_check("painted standing pose owns the visual", preview.sprite.visible and not world.player.avatar.visible)
	var refined_mode := "--refined-walk" in OS.get_cmdline_user_args()
	if refined_mode:
		_check("C starts with a complete and distinct frame set", preview.showing_refined
			and preview.baseline_textures.size() == preview.refined_textures.size()
			and preview.baseline_textures["stand.png"] != preview.refined_textures["stand.png"])
		if not report["C starts with a complete and distinct frame set"]:
			quit(1)
			return
		_check("C loads the accepted idle and twelve exit overlays",
			not preview.idle_overlay.is_empty() and preview.idle_overlay["stops"].size() == 12)
		if not report["C loads the accepted idle and twelve exit overlays"]:
			quit(1)
			return
		_check("C uses the fitted arm motion on all twelve walk poses",
			preview.idle_overlay.get("walk", []).size() == 12
			and preview.walk_frames.all(func(frame: Dictionary) -> bool:
				var file: String = frame["file"]
				return preview.refined_textures[file] == preview.idle_textures.get(file)))
		await _probe_idle_loop()
	var baseline_basis: Basis = world.camera.global_basis
	var baseline_size: float = world.camera.size
	var anchor: Vector3 = world.player.position
	await _capture("normal-stand")

	var starts: Dictionary = {}
	var walking: Dictionary = {}
	var cycles: int = 0
	var last_index: int = -1
	var last_root: float = 0.
	var held_root_drift: float = 0.
	var speed_error: float = 0.
	var captured_step := false
	var matched_idle_entry := false
	_key(KEY_D, true)
	for index: int in range(roundi(Engine.physics_ticks_per_second * 3.3)):
		await _tick()
		if preview.clip == preview.Clip.START:
			starts[preview.frame_index] = true
			if refined_mode and preview.frame_index == 0:
				var entry: String = preview.idle_overlay["idle"][preview.start_idle_index]["file"]
				matched_idle_entry = matched_idle_entry or preview.sprite_material.albedo_texture == preview.idle_textures[entry]
		if preview.clip == preview.Clip.WALK:
			var frame: int = preview.frame_index
			var file: String = preview.walk_frames[frame]["file"]
			if preview.sprite_material.albedo_texture != preview.textures[file]:
				continue
			var root_x: float = preview.sprite.global_position.x
			walking[frame] = true
			if last_index == frame:
				held_root_drift = maxf(held_root_drift, absf(root_x-last_root))
			if last_index > frame:
				cycles += 1
			if last_index >= 0:
				speed_error = maxf(speed_error, absf(world.player.actual_speed-preview.speed))
			last_index = frame
			last_root = root_x
			if not captured_step and frame == 4:
				await _capture("normal-walk")
				captured_step = true
				if refined_mode:
					await _probe_appearance_switch()
	_check("all four start poses used", starts.size() == 4)
	if refined_mode:
		_check("start keeps the displayed idle frame before the new transition", matched_idle_entry)
	_check("all twelve walk poses and at least two seams used", walking.size() == 12 and cycles >= 2)
	_check("walk speed follows asset stride", speed_error < .002, "max_error=%.6f" % speed_error)
	_check("held pose keeps its visual root", held_root_drift < .001, "max_world=%.6f" % held_root_drift)
	_check("actual body moved at the normal camera", world.player.position.x-anchor.x > 2.6)

	_key(KEY_D, false)
	var stop_frames: Dictionary = {}
	var entered_stop_at: int = -1
	var final_tick: int = -1
	var matched_stop_overlay := false
	for index: int in range(roundi(Engine.physics_ticks_per_second * .65)):
		await _tick()
		if preview.clip == preview.Clip.STOP:
			if entered_stop_at < 0:
				entered_stop_at = index
			stop_frames[preview.frame_index] = true
			if refined_mode and preview.frame_index > 0:
				var ending: String = preview.idle_overlay["stops"][preview.active_stop_index][preview.frame_index]["file"]
				matched_stop_overlay = matched_stop_overlay or preview.sprite_material.albedo_texture == preview.idle_textures[ending]
		if preview.clip == preview.Clip.STAND:
			final_tick = index
			break
	_check("release starts a phase-matched stop within one sample", entered_stop_at >= 0
		and entered_stop_at <= ceili(Engine.physics_ticks_per_second/preview.fps)+2, "ticks=%d" % entered_stop_at)
	_check("all four stop poses used and ends standing", stop_frames.size() == 4 and final_tick >= 0)
	var stopped: Vector3 = world.player.position
	for index: int in range(8):
		await _tick()
	_check("movement settles at the new position", stopped.distance_to(world.player.position) < .001)
	if refined_mode:
		var restored: String = preview.idle_overlay["idle"][preview.idle_index]["file"]
		_check("phase-matched ending uses the new poses and returns to C idle",
			matched_stop_overlay and preview.sprite_material.albedo_texture == preview.idle_textures[restored])

	_key(KEY_F10, true)
	await _tick()
	_key(KEY_F10, false)
	await _tick()
	_check("close camera keeps the same projection direction", world.camera.size < baseline_size
		and world.camera.global_basis.is_equal_approx(baseline_basis))
	await _capture("close-stand")
	_key(KEY_D, true)
	var last_key := ""
	for index: int in range(roundi(Engine.physics_ticks_per_second * 1.64)):
		await _tick()
		var key: String = "%d-%d" % [preview.clip, preview.frame_index]
		if key != last_key:
			await _capture("play-%03d" % images)
			last_key = key
	_key(KEY_D, false)
	for index: int in range(roundi(Engine.physics_ticks_per_second * .55)):
		await _tick()
		var key: String = "%d-%d" % [preview.clip, preview.frame_index]
		if key != last_key:
			await _capture("play-%03d" % images)
			last_key = key
	_check("close camera follows without changing travel direction",
		world.camera.global_basis.is_equal_approx(baseline_basis) and world.player.position.x > stopped.x,
		"x=%.3f, close_start=%.3f, suspended=%s" % [world.player.position.x, stopped.x, world.player.input_suspended])
	_key(KEY_F5, true)
	await _tick()
	_key(KEY_F5, false)
	await _tick()
	_check("reset clears transition and restores overview", preview.clip == preview.Clip.STAND
		and is_equal_approx(world.camera.size, baseline_size))
	_key(KEY_A, true)
	for index: int in range(16):
		await _tick()
	_key(KEY_A, false)
	_check("unsupported direction restores the normal character", not preview.sprite.visible and world.player.avatar.visible,
		"facing=%s, suspended=%s" % [world.player.facing, world.player.input_suspended])
	await _probe_stop_entries()
	await _probe_short_release()

	if not capture_root.is_empty():
		var output := FileAccess.open(capture_root.path_join("engine-checks.json"), FileAccess.WRITE)
		output.store_string(JSON.stringify({"checks": report, "captured_images": images}, "\t"))
		output.close()
	var failed: int = report.values().count(false)
	print("PAINTED WALK: %d passed / %d failed" % [report.size()-failed, failed])
	quit(0 if failed == 0 else 1)
