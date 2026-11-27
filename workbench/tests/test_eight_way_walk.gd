extends "res://tests/test_painted_walk_preview.gd"
## Exercise the eight-way G01 preview using the same input events as the demo.

const KEYS := [
	[KEY_S], [KEY_S, KEY_D], [KEY_D], [KEY_D, KEY_W], [KEY_W],
	[KEY_W, KEY_A], [KEY_A], [KEY_A, KEY_S],
]
const VECTORS := [
	Vector3.BACK, Vector3(1., 0., 1.), Vector3.RIGHT,
	Vector3(1., 0., -1.), Vector3.FORWARD,
	Vector3(-1., 0., -1.), Vector3.LEFT, Vector3(-1., 0., 1.),
]


func _keys(index: int, pressed: bool) -> void:
	for code: int in KEYS[index]:
		_key(code, pressed)


func _wait_ticks(seconds: float) -> void:
	for tick: int in range(ceili(Engine.physics_ticks_per_second * seconds)):
		await _tick()


func _stand_at(x: float, depth: float) -> void:
	world.player.reset_at(world.p(x, depth, .15))
	await _wait_ticks(.13)


func _owns_visual() -> bool:
	return preview.sprite.visible and not world.player.avatar.visible and not preview.art.visible


func _probe_heading(index: int) -> void:
	var label: String = preview.HEADINGS[index]
	var direction: Vector3 = VECTORS[index].normalized()
	var x := 18.0 if label == "NE" else 19.2
	var depth := 8.05 if direction.z > .5 else (4.10 if direction.z < -.5 else 5.65)
	await _stand_at(x, depth)
	var start_point: Vector3 = world.player.position
	var expected: Dictionary = preview.directional_textures.get(index, preview.idle_textures)
	var starts: Dictionary = {}
	var walks: Dictionary = {}
	var stops: Dictionary = {}
	var last_frame := -1
	var seams := 0
	var last_anchor := Vector3.ZERO
	var speed_error := 0.
	var root_error := 0.
	var stayed_visible := true
	var matching_walk := true
	var first_stand_captured := false
	var walk_captured := false
	_keys(index, true)
	for tick: int in range(ceili(Engine.physics_ticks_per_second * 4.5)):
		await _tick()
		stayed_visible = stayed_visible and _owns_visual()
		if preview.clip == preview.Clip.START and preview.heading == index:
			starts[preview.frame_index] = true
			if not first_stand_captured and preview.frame_index == 0:
				await _capture("stand-" + label)
				first_stand_captured = true
		if preview.clip != preview.Clip.WALK or preview.heading != index:
			continue
		var frame: int = preview.frame_index
		var path: String = preview.walk_frames[frame]["file"]
		if preview.sprite_material.albedo_texture != expected[path]:
			# A physics transition can occur just before its corresponding drawing.
			continue
		var location: Vector3 = preview.sprite.global_position
		walks[frame] = true
		if last_frame > frame:
			seams += 1
		if last_frame == frame:
			root_error = maxf(root_error, absf((location-last_anchor).dot(direction)))
		last_frame = frame
		last_anchor = location
		speed_error = maxf(speed_error, absf(world.player.actual_speed - preview.speed*preview.playback_rate))
		matching_walk = matching_walk and preview.walk_direction.dot(direction) > .9999
		if frame == 4 and not walk_captured:
			await _capture("walk-" + label)
			walk_captured = true
		if seams >= 3:
			break
	_keys(index, false)
	for tick: int in range(ceili(Engine.physics_ticks_per_second * .55)):
		await _tick()
		stayed_visible = stayed_visible and _owns_visual()
		if preview.clip == preview.Clip.STOP:
			stops[preview.frame_index] = true
	var travel: Vector3 = world.player.position - start_point
	var cross := Vector3(-direction.z, 0., direction.x)
	matching_walk = matching_walk and travel.dot(direction) > 2.9 and absf(travel.dot(cross)) < .003
	_check(label + " renders all walk poses across three cycles at the set speed",
		walks.size() == 12 and seams >= 3 and matching_walk and speed_error < .003 and root_error < .002,
		"frames=%d seams=%d speed_error=%.5f root_error=%.5f cross_error=%.5f" %
		[walks.size(), seams, speed_error, root_error, absf(travel.dot(cross))])
	_check(label + " starts and stops with the same character, then faces its last heading",
		starts.size() == 4 and stops.size() == 4 and stayed_visible and preview.heading == index
		and preview.clip == preview.Clip.STAND and world.player.actual_speed < .001,
		"start=%s stop=%s visible=%s" % [starts.keys(), stops.keys(), stayed_visible])
	var stable := true
	for hold: float in [.14, .65]:
		await _stand_at(x, depth)
		_keys(index, true)
		await _wait_ticks(hold)
		var matched_stop := hold < .2
		_keys(index, false)
		for tick: int in range(ceili(Engine.physics_ticks_per_second * .66)):
			await _tick()
			stable = stable and _owns_visual()
			if preview.clip == preview.Clip.STOP and preview.active_stop_index in [5, 6, 7]:
				matched_stop = true
		stable = stable and matched_stop and preview.clip == preview.Clip.STAND and world.player.actual_speed < .001
	_check(label + " short tap and half-step release settle without a fallback frame", stable)
	if DisplayServer.get_name() == "headless":
		await _probe_idle(label, expected)


func _probe_idle(label: String, expected: Dictionary) -> void:
	var origin: Vector3 = world.player.position
	var frames: Dictionary = {}
	var last := -1
	var wraps := 0
	var visible := true
	for tick: int in range(ceili(Engine.physics_ticks_per_second * 10.)):
		await _tick()
		var index: int = preview.idle_index
		var file: String = preview.idle_overlay["idle"][index]["file"]
		if preview.sprite_material.albedo_texture == expected[file]:
			frames[index] = true
		visible = visible and _owns_visual() and preview.clip == preview.Clip.STAND
		if last > index:
			wraps += 1
		if wraps >= 4:
			break
		last = index
	_check(label + " plays all idle poses across three complete loops",
		frames.size() == 30 and wraps >= 3 and visible and world.player.position.distance_to(origin) < .001)


func _adjust(code: int, repetitions: int) -> void:
	for press: int in range(repetitions):
		_key(code, true)
		await _tick()
		_key(code, false)
		await _tick()


func _probe_speed() -> void:
	await _stand_at(19.2, 5.65)
	var rate_defaults := is_equal_approx(float(preview.playback_rate), 1.2)
	await _adjust(KEY_BRACKETLEFT, 9)
	var slow_rate: float = preview.playback_rate
	_keys(2, true)
	await _wait_ticks(.72)
	var slow_speed: float = world.player.actual_speed
	await _adjust(KEY_BRACKETRIGHT, 12)
	var fast_rate: float = preview.playback_rate
	await _wait_ticks(.12)
	var fast_speed: float = world.player.actual_speed
	var walk_progress: bool = preview.clip == preview.Clip.WALK and _owns_visual()
	_keys(2, false)
	await _wait_ticks(.58)
	_check("brackets clamp speed at 60–160 percent and keep the gait moving",
		rate_defaults and is_equal_approx(slow_rate, .6) and is_equal_approx(fast_rate, 1.6)
		and absf(slow_speed - preview.speed*.6) < .003
		and absf(fast_speed - preview.speed*1.6) < .003 and walk_progress
		and preview.clip == preview.Clip.STAND)
	await _adjust(KEY_BRACKETLEFT, 4)


func _probe_turns() -> void:
	await _stand_at(19.2, 5.65)
	_key(KEY_D, true)
	await _wait_ticks(.52)
	var prior: float = preview.clip_travel
	_key(KEY_W, true)
	await _wait_ticks(.04)
	var diagonal: bool = preview.heading == 3 and preview.clip == preview.Clip.WALK and _owns_visual()
	_key(KEY_D, false)
	await _wait_ticks(.04)
	var north: bool = preview.heading == 4 and preview.clip == preview.Clip.WALK and _owns_visual()
	_key(KEY_W, false)
	_key(KEY_S, true)
	await _wait_ticks(.04)
	var reversal: bool = preview.heading == 0 and preview.clip == preview.Clip.WALK and _owns_visual()
	_key(KEY_S, false)
	_check("cardinal turns, diagonal turns and reversal preserve walk phase",
		diagonal and north and reversal and preview.clip_travel > prior)
	await _wait_ticks(.55)


func _probe_collision() -> void:
	await _stand_at(19.2, 4.10)
	_keys(3, true)
	var stable := true
	var touched_wall := false
	for index: int in range(ceili(Engine.physics_ticks_per_second * 3.8)):
		await _tick()
		stable = stable and _owns_visual()
		touched_wall = touched_wall or world.player.is_on_wall()
	_keys(3, false)
	await _wait_ticks(.7)
	_check("diagonal collision against the planter keeps the same character",
		touched_wall and stable and _owns_visual() and preview.clip == preview.Clip.STAND)


func _run() -> void:
	create_timer(150).timeout.connect(func() -> void: quit(2))
	root.content_scale_size = Vector2i(960, 600)
	world = load("res://main.tscn").instantiate()
	root.add_child(world)
	preview = world.get_node_or_null("G01Preview")
	var loaded: bool = is_instance_valid(preview) and preview.bundle_valid
	var seven: bool = loaded and preview.directional_textures.size() == 7
	_check("loaded the seven added headings and the approved east assets", seven)
	if not seven:
		quit(1)
		return
	if DisplayServer.get_name() != "headless":
		root.grab_focus()
		await _wait_ticks(.12)
	await _probe_speed()
	await _probe_turns()
	await _probe_collision()
	preview._toggle_close()
	for index: int in range(KEYS.size()):
		await _probe_heading(index)
	if not capture_root.is_empty():
		var output := FileAccess.open(capture_root.path_join("engine-checks.json"), FileAccess.WRITE)
		output.store_string(JSON.stringify({"checks": report, "captured_images": images}, "\t"))
	var failed: int = report.values().count(false)
	print("G01 EIGHT WAY: %d passed / %d failed" % [report.size()-failed, failed])
	quit(0 if failed == 0 else 1)
