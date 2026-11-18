extends SceneTree
## Exercises the optional pose review through the real player and interaction inputs.

const OUTPUT := "res://../output/asset-production/character-structure/review"
var world: Node3D
var preview: Node3D
var output: String
var capture: bool
var results: Dictionary = {}
var walk_capture_files: Array[String] = []

func _initialize() -> void:
	call_deferred("run")

func check(label: String, success: bool) -> void:
	results[label] = success
	print(("PASS " if success else "FAIL ") + label)

func key(code: int, pressed: bool) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.physical_keycode = code
	event.pressed = pressed
	Input.parse_input_event(event)

func tick(count: int) -> void:
	for i: int in range(count):
		await physics_frame
	await process_frame

func tap(code: int) -> void:
	key(code, true)
	await tick(4)
	key(code, false)
	await tick(4)

func shot(file: String) -> void:
	if capture:
		await RenderingServer.frame_post_draw
		var error: Error = root.get_texture().get_image().save_png(output.path_join(file + ".png"))
		check("screenshot " + file, error == OK)

func wait_state(expected: String) -> bool:
	for i: int in range(360):
		if world.interactions.state == expected:
			return true
		await physics_frame
	return false

func check_camera_projection() -> void:
	var file: String = ProjectSettings.globalize_path(preview.BUNDLE).path_join("structure-manifest.json")
	var manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(file))
	var camera_data: Dictionary = manifest["camera"]
	var root_pixel: Array = camera_data["ground_root_pixel"]
	var canvas_root := Vector2(root_pixel[0], root_pixel[1])
	var live_bike: Node3D = world.interactions.bike
	var live_origin: Vector2 = world.camera.unproject_position(live_bike.global_position)
	var ratio: float = world.camera.get_viewport().get_visible_rect().size.y / world.camera.size / camera_data["pixels_per_world_unit"]
	for contact: String in ["sole_R", "palm_L"]:
		var point: Dictionary = manifest["riding"][0]["contact_records"][contact]["target"]
		var local: Array = point["godot_east_from_root"]
		var pixel: Array = point["pixel"]
		var projected: Vector2 = world.camera.unproject_position(live_bike.global_position + Vector3(local[0], local[1], local[2]))
		var expected: Vector2 = live_origin + (Vector2(pixel[0], pixel[1]) - canvas_root)*ratio
		check("normal camera projection " + contact, projected.distance_to(expected) < .05)

func run() -> void:
	create_timer(50).timeout.connect(func() -> void: quit(2))
	capture = "--capture-structure" in OS.get_cmdline_user_args() and DisplayServer.get_name() != "headless"
	output = ProjectSettings.globalize_path(OUTPUT)
	DirAccess.make_dir_recursive_absolute(output)
	root.content_scale_size = Vector2i(960, 600)
	world = load("res://main.tscn").instantiate()
	root.add_child(world)
	preview = world.get_node_or_null("G01Preview")
	check("structure preview loaded", preview != null and preview.get("valid_bundle") == true)
	if not results["structure preview loaded"]:
		quit(1)
		return
	world.player.input_suspended = false
	if capture:
		world.feedback.get_parent().hide()
		for child: Node in world.get_children():
			if child is Label3D:
				child.hide()
	await tick(18)
	check("approved G01 on the original camera", preview.displayed_pose == "G01" and is_equal_approx(world.camera.size, 23))
	await shot("normal-g01")
	await tap(KEY_F10)
	await shot("close-g01")
	await tap(KEY_TAB)
	check("standing rig comparison", preview.displayed_pose == "stand")
	await shot("close-stand")
	await tap(KEY_TAB)
	await tap(KEY_F10)
	key(KEY_D, true)
	await tick(12)
	check("walking starts from movement input", world.player.motion_state == "walk" and preview.displayed_pose == "walk")
	await tick(84)
	await shot("normal-walk")
	await tap(KEY_F10)
	var selected_frames: Dictionary = {}
	var loops: int = 0
	var previous: int = -1
	var fixed_basis: Basis = world.camera.global_basis
	var start: int = Engine.get_physics_frames()
	while Engine.get_physics_frames() - start < 392:
		var current: int = preview.displayed_walk_index
		if current >= 0:
			selected_frames[current] = true
			if current < previous:
				loops += 1
			if capture and current != previous:
				var focus: Vector3 = world.player.global_position + Vector3.UP*.78
				world.camera.global_transform = Transform3D(fixed_basis, focus + fixed_basis.z*18.0)
				world.camera.reset_physics_interpolation()
				await RenderingServer.frame_post_draw
				var image: Image = root.get_texture().get_image()
				var crop: Image = image.get_region(Rect2i(350, 145, 260, 310))
				var directory: String = ProjectSettings.globalize_path("res://../tmp/character-structure-review")
				DirAccess.make_dir_recursive_absolute(directory)
				var file: String = "%02d-%02d.png" % [loops, current]
				if crop.save_png(directory.path_join(file)) == OK:
					walk_capture_files.append(file)
				if current == 0 and loops == 1:
					check("screenshot close walk", image.save_png(output.path_join("close-walk.png")) == OK)
			previous = current
		await process_frame
	key(KEY_D, false)
	await tick(12)
	check("all walk frames in at least three cycles", selected_frames.size() == 24 and loops >= 3)
	if capture:
		check("at least three loops worth of walk captures", walk_capture_files.size() >= 72)
	check("returns to G01 after stopping", preview.displayed_pose == "G01" and world.player.motion_state == "idle")
	key(KEY_A, true)
	await tick(8)
	check("unsupported direction uses diagnostic", preview.displayed_pose == "diagnostic")
	key(KEY_A, false)
	await tap(KEY_F7)
	check("F7 sets bicycle side and phase", absf(world.interactions.bike.rotation.y - PI/2.0) < .001 and absf(world.interactions.bike.pedal_angle) < .001)
	await tap(KEY_E)
	check("E reaches mounted state", await wait_state("riding"))
	await tick(12)
	check("same-phase rider and bicycle composite", preview.displayed_pose == "riding" and not world.interactions.bike_data["root"].visible)
	await shot("close-ride")
	await tap(KEY_F10)
	check("rider on original camera", preview.displayed_pose == "riding" and is_equal_approx(world.camera.size, 23))
	check_camera_projection()
	await shot("normal-ride")
	await tap(KEY_F9)
	check("diagnostic toggle restores bicycle meshes", preview.displayed_pose == "diagnostic" and world.interactions.bike_data["root"].visible)
	await tap(KEY_F9)
	key(KEY_W, true)
	await tick(43)
	key(KEY_W, false)
	check("throttle restores the continuous functional bicycle", world.interactions.bike.pedal_angle > .01 and preview.displayed_pose == "diagnostic" and world.interactions.bike_data["root"].visible)
	await tap(KEY_F5)
	check("F5 returns to walking with original camera", world.interactions.state == "walking" and is_equal_approx(world.camera.size, 23))
	if capture:
		var report := FileAccess.open(output.path_join("engine-checks.json"), FileAccess.WRITE)
		report.store_string(JSON.stringify({"checks": results, "walk_cycles": loops, "walk_distinct_frames": selected_frames.size(), "walk_captures": walk_capture_files, "automatic_inputs": true}, "\t"))
		report.close()
	var failures: int = results.values().count(false)
	print("STRUCTURE PREVIEW %d passed / %d failed" % [results.size() - failures, failures])
	world.queue_free()
	await process_frame
	quit(1 if failures else 0)
