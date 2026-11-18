extends SceneTree

var checks_failed: int = 0

func _initialize() -> void:
	call_deferred("run")

func check(label: String, condition: bool) -> void:
	print(("PASS " if condition else "FAIL ") + label)
	if not condition:
		checks_failed += 1

func frames(count: int = 12) -> void:
	for index: int in range(count):
		await physics_frame
	await process_frame

func press(code: Key, is_down: bool) -> void:
	var key := InputEventKey.new()
	key.physical_keycode = code
	key.pressed = is_down
	Input.parse_input_event(key)

func capture(filename: String) -> void:
	if "--capture-g01" not in OS.get_cmdline_user_args():
		return
	await RenderingServer.frame_post_draw
	var output: String = ProjectSettings.globalize_path("res://../output/asset-production/game-preview")
	DirAccess.make_dir_recursive_absolute(output)
	check("saved " + filename, root.get_texture().get_image().save_png(output.path_join(filename)) == OK)

func run() -> void:
	create_timer(30).timeout.connect(func() -> void: quit(2))
	var world: Node3D = load("res://main.tscn").instantiate()
	root.add_child(world)
	await frames(24)
	var preview: Node3D = world.get_node_or_null("G01Preview")
	if not is_instance_valid(preview):
		check("preview entry boots with --g01-preview", false)
		quit(1)
		return
	check("east shows the art and hides the diagnostic mesh", preview.displayed_side == 1 and preview.art.visible and not world.player.avatar.visible)
	check("geometry floor anchor equals the active player root", preview.art.global_position.distance_to(world.player.get_global_transform_interpolated().origin) < .002)
	await capture("g01-normal-east.png")
	press(KEY_F10, true)
	await frames()
	press(KEY_F10, false)
	check("F10 applies the inspection zoom", is_equal_approx(world.camera.size, 4.8))
	await capture("g01-close-east.png")
	press(KEY_A, true)
	await frames(24)
	check("walk retains the working diagnostic animation", not preview.art.visible and world.player.avatar.visible and world.player.motion_state == "walk")
	press(KEY_A, false)
	await frames()
	check("west uses its separate source region", preview.displayed_side == -1 and preview.art.visible and preview.material.get_shader_parameter("reference_region").x > .5)
	await capture("g01-close-west.png")
	press(KEY_F9, true)
	await frames()
	press(KEY_F9, false)
	check("F9 restores the diagnostic mesh", not preview.enabled and not preview.art.visible and world.player.avatar.visible)
	await capture("g01-close-diagnostic.png")
	press(KEY_F9, true)
	await frames()
	press(KEY_F9, false)
	check("F9 brings back the painted side view", preview.enabled and preview.art.visible)
	world.player.facing = Vector2.UP
	await frames()
	check("unavailable north pose uses the diagnostic mesh", not preview.art.visible and world.player.avatar.visible)
	press(KEY_F6, true)
	await frames()
	press(KEY_F6, false)
	press(KEY_E, true)
	await frames(8)
	press(KEY_E, false)
	await frames(155)
	check("original seat interaction and diagnostic rig are available", world.interactions.state == "seated" and not preview.art.visible and world.player.avatar.visible)
	quit(0 if checks_failed == 0 else 1)
