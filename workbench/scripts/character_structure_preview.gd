extends "res://scripts/g01_preview.gd"
## Optional review of the source renders with the workbench avatar and props.

const BUNDLE := "res://../output/asset-production/character-structure"
# The near sole projects below the center of the footfall plane. Move the
# review card toward the orthographic camera without shifting any pixels.
const CARD_DEPTH_OFFSET := .16
var walk_frames: Array[Texture2D] = []
var rig_stand: Texture2D
var mounted: Texture2D
var model_quad: MeshInstance3D
var model_material: StandardMaterial3D
var baseline_camera: Transform3D
var walk_started_at: float = 0.0
var stride: float
var showing_walk: bool = false
var rig_idle: bool = false
var valid_bundle: bool = false
var displayed_pose: String = ""
var displayed_walk_index: int = -1

func _ready() -> void:
	super._ready()
	baseline_camera = scene.camera.global_transform
	var base: String = ProjectSettings.globalize_path(BUNDLE)
	var manifest: Variant = JSON.parse_string(FileAccess.get_file_as_string(base.path_join("structure-manifest.json")))
	if not manifest is Dictionary or manifest["walk"]["frames"].size() != 24:
		push_error("Run the complete character structure export before starting preview.")
		return
	stride = manifest["walk"]["stride_world"]
	scene.player.walk_speed = manifest["walk"]["reference_speed"]
	for frame: Dictionary in manifest["walk"]["frames"]:
		walk_frames.append(_texture(base.path_join(frame["file"])))
	rig_stand = _texture(base.path_join(manifest["stand"]["E"]["file"]))
	mounted = _texture(base.path_join(manifest["riding"][0]["files"]["composite"]["file"]))
	if rig_stand == null or mounted == null or walk_frames.has(null):
		push_error("Character structure preview frames are missing or invalid.")
		return
	var camera_data: Dictionary = manifest["camera"]
	var scale_in_world: float = camera_data["vertical_span_world"]
	var source_size := Vector2(float(camera_data["canvas"][0]), float(camera_data["canvas"][1]))
	var origin := Vector2(float(camera_data["ground_root_pixel"][0]), float(camera_data["ground_root_pixel"][1]))
	var card := QuadMesh.new()
	card.size = source_size * scale_in_world / source_size.y
	card.center_offset = Vector3(source_size.x*.5 - origin.x, origin.y - source_size.y*.5, 0.0) * scale_in_world / source_size.y
	model_material = StandardMaterial3D.new()
	model_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	model_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	model_material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	model_quad = MeshInstance3D.new()
	model_quad.mesh = card
	model_quad.material_override = model_material
	model_quad.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	model_quad.hide()
	add_child(model_quad)
	controls.text = "结构底稿 · D 向右走 · F7 后按 E 看骑姿 · F9 切诊断 · F10 切镜头 · Tab 切站姿"
	valid_bundle = true

func _texture(path: String) -> Texture2D:
	var png: Image = Image.load_from_file(path)
	if png == null or png.is_empty():
		return null
	png.generate_mipmaps()
	return ImageTexture.create_from_image(png)

func _physics_process(_delta: float) -> void:
	if valid_bundle and Input.is_action_just_pressed("sample_bike"):
		prepare_side_bike()

func prepare_side_bike() -> void:
	var interactions: Node3D = scene.interactions
	var bike: Node3D = interactions.bike
	interactions.reset_sample(true)
	bike.rotation.y = PI/2.0
	bike.reset_physics_interpolation()
	var approach: Marker3D = interactions.bike_data["anchors"]["approach"]
	var saddle: Marker3D = interactions.bike_data["anchors"]["saddle_surface"]
	scene.player.reset_at(approach.global_position + Vector3.UP*.02)
	var toward_saddle: Vector3 = saddle.global_position - approach.global_position
	scene.player.facing = Vector2(toward_saddle.x, toward_saddle.z).normalized()
	saved_camera = baseline_camera
	saved_size = 23.0
	_set_close_target(bike.global_position)

func _set_close_target(point: Vector3) -> void:
	var camera: Camera3D = scene.camera
	var basis: Basis = baseline_camera.basis
	camera.global_transform = Transform3D(basis, point + Vector3.UP*.78 + basis.z*18.0)
	camera.size = 4.8
	camera.reset_physics_interpolation()
	close_view = true
	view_camera_at_close = camera.global_transform

func _unhandled_key_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.physical_keycode == KEY_TAB:
		rig_idle = not rig_idle
		get_viewport().set_input_as_handled()
		return
	super._unhandled_key_input(event)

func _process(delta: float) -> void:
	super._process(delta)
	if not valid_bundle:
		return
	var actor: CharacterBody3D = scene.player
	var interactions: Node3D = scene.interactions
	var bike: CharacterBody3D = interactions.bike
	var bicycle_visual: Node3D = interactions.bike_data["root"]
	var camera: Camera3D = scene.camera
	var side_camera: bool = camera.global_basis.is_equal_approx(baseline_camera.basis)
	var east: bool = actor.facing.x > .995
	var walk: bool = enabled and side_camera and east and interactions.state == "walking" and actor.motion_state == "walk"
	var riding: bool = enabled and side_camera and interactions.state == "riding" and actor.motion_state == "riding_idle" \
		and absf(wrapf(bike.rotation.y - PI/2.0, -PI, PI)) < .001 \
		and absf(wrapf(bike.pedal_angle, -PI, PI)) < .001
	var texture: Texture2D = null
	var anchor: Vector3 = actor.get_global_transform_interpolated().origin
	displayed_pose = "G01" if art.visible else "diagnostic"
	displayed_walk_index = -1
	if walk:
		if not showing_walk:
			walk_started_at = actor.travelled
		var phase: float = fposmod((actor.travelled - walk_started_at) / stride + .25, 1.0)
		displayed_walk_index = mini(floori(phase*walk_frames.size()), walk_frames.size() - 1)
		texture = walk_frames[displayed_walk_index]
		displayed_pose = "walk"
	elif riding:
		texture = mounted
		anchor = bike.get_global_transform_interpolated().origin
		displayed_pose = "riding"
	elif rig_idle and art.visible and east and side_camera:
		texture = rig_stand
		displayed_pose = "stand"
	showing_walk = walk
	bicycle_visual.visible = not riding
	model_quad.visible = texture != null
	if model_quad.visible:
		model_material.albedo_texture = texture
		model_quad.global_transform = Transform3D(camera.global_basis, anchor + camera.global_basis.z * CARD_DEPTH_OFFSET)
		art.hide()
		actor.avatar.hide()
