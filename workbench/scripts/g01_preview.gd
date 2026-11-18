extends Node3D
## In-scene comparison of the approved side standing drawings.

const BOARD = preload("res://assets/character-preview/g01-attempt-05.png")
const PREVIEW_SHADER = preload("res://assets/character-preview/g01-preview.gdshader")
const SCREEN_PROJECTION_Y: float = 0.772726
const STANDING_HEIGHT: float = 1.6
const PROJECTED_BARE_HEIGHT_PX: float = 850.0
const WORLD_PER_PX: float = STANDING_HEIGHT * SCREEN_PROJECTION_Y / PROJECTED_BARE_HEIGHT_PX
const EAST: Rect2 = Rect2(215, 16, 350, 940)
const WEST: Rect2 = Rect2(970, 16, 344, 940)
const EAST_FOOT: Vector2 = Vector2(430, 937)
const WEST_FOOT: Vector2 = Vector2(1108, 937)

var scene: Node3D
var enabled: bool = true
var art: MeshInstance3D
var material: ShaderMaterial
var quad: QuadMesh
var displayed_side: int = 0
var controls: Label
var close_view: bool = false
var saved_camera: Transform3D
var saved_size: float
var view_camera_at_close: Transform3D

func _ready() -> void:
	art = MeshInstance3D.new()
	quad = QuadMesh.new()
	art.mesh = quad
	material = ShaderMaterial.new()
	material.shader = PREVIEW_SHADER
	material.set_shader_parameter("design_board", BOARD)
	art.material_override = material
	art.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	art.hide()
	add_child(art)
	controls = Label.new()
	controls.text = "G01 试装 · A/D 松键看左右站姿 · F9 切诊断人物 · F10 切预览近景"
	scene.feedback.get_parent().add_child(controls)
	var options: PackedStringArray = OS.get_cmdline_user_args()
	# Start this optional inspection on the open sidewalk, clear of the shelter roof.
	if not Array(options).any(func(option: String) -> bool: return option.begins_with("--sample=")):
		scene.player.reset_at(scene.p(9.25, 5.6, .15))
	scene.player.facing = Vector2.LEFT if "--g01-west" in options else Vector2.RIGHT
	if "--g01-close" in options:
		_toggle_close()

func _process(_delta: float) -> void:
	var actor: CharacterBody3D = scene.player
	var camera: Camera3D = scene.camera
	var side: int = 0
	if enabled and scene.interactions.state == "walking" and actor.is_on_floor() and actor.actual_speed < .025 and absf(actor.facing.x) > .94:
		side = 1 if actor.facing.x > 0.0 else -1
	if side != 0 and side != displayed_side:
		_set_side(side)
	displayed_side = side
	art.visible = side != 0
	actor.avatar.visible = side == 0
	if art.visible:
		var floor_point: Vector3 = actor.get_global_transform_interpolated().origin
		art.global_transform = Transform3D(camera.global_basis, floor_point)

func _set_side(side: int) -> void:
	var region: Rect2 = EAST if side > 0 else WEST
	var anchor: Vector2 = (EAST_FOOT if side > 0 else WEST_FOOT) - region.position
	var size: Vector2 = Vector2(BOARD.get_width(), BOARD.get_height())
	material.set_shader_parameter("reference_region", Vector4(region.position.x / size.x, region.position.y / size.y, region.size.x / size.x, region.size.y / size.y))
	quad.size = region.size * WORLD_PER_PX
	quad.center_offset = Vector3(region.size.x * .5 - anchor.x, anchor.y - region.size.y * .5, 0) * WORLD_PER_PX

func _unhandled_key_input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed or event.echo:
		return
	match event.physical_keycode:
		KEY_F9:
			enabled = not enabled
			get_viewport().set_input_as_handled()
		KEY_F10:
			_toggle_close()
			get_viewport().set_input_as_handled()
		KEY_F5, KEY_F6, KEY_F7, KEY_F8:
			close_view = false

func _toggle_close() -> void:
	var camera: Camera3D = scene.camera
	if close_view and camera.global_transform.is_equal_approx(view_camera_at_close):
		camera.global_transform = saved_camera
		camera.size = saved_size
		close_view = false
	else:
		saved_camera = camera.global_transform
		saved_size = camera.size
		var target: Vector3 = scene.player.global_position + Vector3.UP * .78
		camera.global_transform = Transform3D(camera.global_basis, target + camera.global_basis.z * 18.0)
		camera.size = 4.8
		view_camera_at_close = camera.global_transform
		close_view = true
	camera.reset_physics_interpolation()
