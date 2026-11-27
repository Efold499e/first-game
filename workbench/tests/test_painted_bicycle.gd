extends "res://tests/test_eight_way_walk.gd"

var interaction: Node3D
var bike: CharacterBody3D


func _pulse(code: int) -> void:
	_key(code, true)
	await _wait_ticks(.034)
	_key(code, false)


func _wait_for(state: String, duration: float) -> bool:
	for tick: int in range(ceili(Engine.physics_ticks_per_second * duration)):
		await _tick()
		if interaction.state == state:
			return true
	return false


func _combined(index: int) -> bool:
	return _owns_visual() and preview.bicycle_heading == index and not interaction.bike_data["root"].visible


func _transit(state: String, index: int, side: String, photo: String) -> bool:
	var visited: Dictionary = {}
	var previous: int = -1 if state == "mount" else preview.bicycle_mount_steps+1
	var complete := true
	var captured := false
	while interaction.state == state:
		await _tick()
		if interaction.state != state:
			break
		var file: String = preview.bicycle_frame_file
		if file.begins_with(side + "/"):
			var frame: int = file.get_file().get_basename().to_int()
			complete = complete and (frame >= previous if state == "mount" else frame <= previous)
			previous = frame
			visited[frame] = true
			if frame == 4 and not photo.is_empty() and not captured:
				await _capture(photo)
				captured = true
		complete = complete and _combined(index)
		if not complete:
			break
	return complete and visited.size() == preview.bicycle_mount_steps


func _rest() -> void:
	_key(KEY_S, true)
	await _wait_ticks(.7)
	_key(KEY_S, false)
	await _wait_ticks(.24)


func _park_fixture(index: int, side: String) -> void:
	interaction.reset_sample(true)
	bike.position = world.p(58, 24, .135)
	bike.rotation.y = index * PI/4.
	bike.reset_physics_interpolation()
	await _wait_ticks(.12)
	var approach: Vector3 = interaction.bike_data["anchors"]["mount_" + side].global_position
	var toward: Vector3 = bike.global_position-approach
	world.player.reset_at(approach-toward.normalized()*.12)
	world.player.facing = Vector2(toward.x, toward.z).normalized()
	await _wait_ticks(.14)


func _sample_heading(index: int, side: String) -> void:
	var label: String = preview.HEADINGS[index]
	await _park_fixture(index, side)
	if index == 0 and side == "right":
		preview._toggle_close()
	await _pulse(KEY_E)
	var mounted := await _wait_for("mount", 1.1)
	if mounted:
		mounted = await _transit("mount", index, side, "mount-" + label if side == "right" else "")
	_check(label + " " + side + " mount uses every frame in sequence", mounted and interaction.state == "riding")
	if not mounted or interaction.state != "riding":
		return
	await _wait_ticks(.06)

	if side == "right":
		var start: Vector3 = bike.global_position
		var phases: Dictionary = {}
		var attached := true
		var captured := false
		_key(KEY_W, true)
		for interval: int in range(ceili(Engine.physics_ticks_per_second*1.65)):
			await _tick()
			attached = attached and _combined(index) and world.player.position.distance_to(bike.position) < .02
			var file: String = preview.bicycle_frame_file
			phases[file] = true
			if file == "ride/04.png" and not captured:
				await _capture("ride-" + label)
				captured = true
		_key(KEY_W, false)
		_check(label + " ride advances through all pedal phases at the vehicle position",
			attached and phases.size() == preview.bicycle_frames
			and (bike.global_position-start).dot(VECTORS[index].normalized()) > 2.5)
		await _rest()

	var blocker: Node3D
	if side == "left":
		var right: Vector3 = interaction.bike_data["anchors"]["exit_right"].global_position
		blocker = world.block("RightExitTestObstruction", right+Vector3.UP*.48, Vector3(.23,.96,.23), "8f8a83")
		await _wait_ticks(.06)
	await _pulse(KEY_E)
	var left_bike := await _wait_for("dismount", 1.)
	if left_bike:
		left_bike = await _transit("dismount", index, side, "dismount-" + label if side == "right" else "")
	await _wait_ticks(.10)
	var exit: Vector3 = interaction.bike_data["anchors"]["exit_" + side].global_position
	_check(label + " " + side + " dismount returns to painted idle at the exit marker",
		left_bike and interaction.state == "walking" and world.player.position.distance_to(exit) < .06
		and _owns_visual() and preview.heading == index and interaction.bike_data["root"].visible)
	if is_instance_valid(blocker):
		world.get_node("RightExitTestObstructionCollision").queue_free()
		blocker.queue_free()
		await _wait_ticks(.05)


func _probe_live_sample() -> void:
	await _pulse(KEY_F7)
	await _wait_ticks(.14)
	await _pulse(KEY_E)
	var riding := await _wait_for("riding", 2.2)
	await _wait_ticks(.09)
	_check("F7 and E show the painted bicycle at the actual scene entrance",
		riding and _combined(0) and world.camera.global_basis.is_equal_approx(preview.baseline_basis))
	await _capture("live-bicycle")


func _probe_steering_and_rest_phase() -> void:
	await _park_fixture(0, "right")
	await _pulse(KEY_E)
	var mounted := await _wait_for("riding", 2.)
	var views: Dictionary = {}
	_key(KEY_W, true)
	_key(KEY_D, true)
	for index: int in range(ceili(Engine.physics_ticks_per_second*4.8)):
		await _tick()
		if preview.bicycle_heading >= 0 and _combined(preview.bicycle_heading):
			views[preview.bicycle_heading] = true
	_key(KEY_D, false)
	_key(KEY_W, false)
	_check("steering continuously crosses all eight painted views", mounted and views.size() == 8)
	await _rest()
	bike.pedal_angle += 1.1
	await _pulse(KEY_E)
	var left_bike := await _wait_for("walking", 1.6)
	_check("one exit press waits for the crank and returns to painted idle",
		left_bike and bike.crank_at_rest() and _owns_visual())


func _run() -> void:
	create_timer(150).timeout.connect(func() -> void: quit(2))
	root.content_scale_size = Vector2i(960, 600)
	world = load("res://main.tscn").instantiate()
	root.add_child(world)
	preview = world.get_node_or_null("G01Preview")
	interaction = world.interactions
	bike = interaction.bike
	var ready: bool = is_instance_valid(preview) and preview.bicycle_textures.size() == 8
	_check("all eight bicycle sprite sets loaded", ready)
	if not ready:
		quit(1)
		return
	if DisplayServer.get_name() != "headless":
		root.grab_focus()
		await _wait_ticks(.15)
	await _probe_live_sample()
	if preview.close_view:
		preview._toggle_close()
	world.floor_box("BicycleQA", 36., 2., 48., 48., .12, "9da195")
	await _wait_ticks(.1)
	for index: int in range(8):
		for side: String in ["right", "left"]:
			await _sample_heading(index, side)
	await _probe_steering_and_rest_phase()
	if not capture_root.is_empty():
		var output := FileAccess.open(capture_root.path_join("engine-checks.json"), FileAccess.WRITE)
		output.store_string(JSON.stringify({"checks": report, "captured_images": images}, "\t"))
	var failed: int = report.values().count(false)
	print("G01 BICYCLE: %d passed / %d failed" % [report.size()-failed, failed])
	quit(0 if failed == 0 and report.size() == 44 else 1)
