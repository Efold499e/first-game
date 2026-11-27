extends SceneTree
## Compare the three stand textures at exactly the same position in the demo.

const BUNDLE := "res://../output/asset-production/g01-refined-static"
const VARIANTS := {"A-original": "A-original", "B-head": "B-head", "C-head-hair-cloth": "C-head-hair-cloth"}
const IDLE_BUNDLE := "res://../output/asset-production/g01-stock-motion-trial"
const IDLE_VARIANTS := {"current": "current/00", "stock": "Idle_relaxed/00", "adapted": "adapted-idle/00"}
var world: Node3D
var preview: Node3D
var output: String
var bundle: String = BUNDLE
var variants: Dictionary = VARIANTS


func _initialize() -> void:
	for option: String in OS.get_cmdline_user_args():
		if option.begins_with("--idle-motion-review="):
			bundle = IDLE_BUNDLE
			variants = IDLE_VARIANTS
			output = option.trim_prefix("--idle-motion-review=")
	call_deferred("_run")


func _run() -> void:
	create_timer(15.0).timeout.connect(func() -> void: quit(2))
	if DisplayServer.get_name() == "headless":
		push_error("Portrait review requires a graphical viewport.")
		quit(1)
		return
	if output.is_empty():
		output = ProjectSettings.globalize_path(bundle).path_join("review")
	DirAccess.make_dir_recursive_absolute(output)
	root.content_scale_size = Vector2i(960, 600)
	world = load("res://main.tscn").instantiate()
	root.add_child(world)
	preview = world.get_node_or_null("G01Preview")
	if not is_instance_valid(preview) or not preview.bundle_valid:
		push_error("Run the portrait review with --painted-preview.")
		quit(1)
		return
	preview.idle_overlay.clear()
	preview.review_hud.hide()
	preview.review_hud.modulate = Color(1, 1, 1, 0)
	world.player.reset_at(world.p(12.61, 5.60, .15))
	world.player.facing = Vector2.RIGHT
	for step: int in range(16):
		await physics_frame
	var baseline: Transform3D = world.camera.global_transform
	var baseline_player: Vector3 = world.player.global_position
	if not await _capture_row("normal", variants):
		quit(1)
		return
	preview._toggle_close()
	if not await _capture_row("close", variants):
		quit(1)
		return
	if bundle == IDLE_BUNDLE:
		var loop: Dictionary = {}
		for frame: int in range(30):
			var index: String = "%02d" % frame
			loop[index] = "adapted-idle/" + index
		if not await _capture_row("idle", loop):
			quit(1)
			return
	var matched: bool = (world.camera.global_basis.is_equal_approx(baseline.basis)
		and world.player.global_position.distance_to(baseline_player) < .0001)
	var shot_count: int = 36 if bundle == IDLE_BUNDLE else 6
	print("PORTRAIT REVIEW | %d game captures | locked camera direction and ground anchor: %s" % [shot_count, matched])
	quit(0 if matched else 1)


func _capture_row(camera_name: String, files: Dictionary) -> bool:
	var anchor: Vector3 = world.player.global_position
	var camera: Transform3D = world.camera.global_transform
	var displayed_file: String = preview.stand_frame["file"]
	for variant: String in files:
		var filename: String = ProjectSettings.globalize_path(bundle).path_join(files[variant] + ".png")
		var image := Image.load_from_file(filename)
		if image == null or image.is_empty():
			push_error("Missing portrait sprite " + filename)
			return false
		image.fix_alpha_edges()
		image.generate_mipmaps()
		var texture := ImageTexture.create_from_image(image)
		preview.textures[displayed_file] = texture
		await process_frame
		await RenderingServer.frame_post_draw
		if (not preview.sprite.visible or preview.sprite_material.albedo_texture != texture
			or world.player.position.distance_to(anchor) >= .0001
			or not world.camera.global_transform.is_equal_approx(camera)):
			push_error("Portrait failed to hold its stand, camera, or texture.")
			return false
		var screenshot: Image = root.get_texture().get_image()
		if screenshot.save_png(output.path_join(camera_name + "-" + variant + ".png")) != OK:
			return false
	return true
