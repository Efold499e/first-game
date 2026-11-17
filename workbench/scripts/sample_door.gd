extends Node3D
## Physical hinged entry or sliding lift door; collision remains active while moving.

var width: float = 1.8
var sliding: bool = false
var opened: bool = false
var fraction: float = 0.0
var title: String = "门"
var panels: Array[AnimatableBody3D] = []
var panel_meshes: Array[MeshInstance3D] = []
var interaction_point: Vector3

func _ready() -> void:
	for index: int in range(2 if sliding else 1):
		var body := AnimatableBody3D.new()
		body.sync_to_physics = false
		add_child(body)
		panels.append(body)
		var shape := BoxShape3D.new()
		shape.size = Vector3(width / 2.0 if sliding else width, 2.15, 0.10)
		var collision := CollisionShape3D.new()
		collision.shape = shape
		collision.position = Vector3(0.0 if sliding else width / 2.0, 1.075, 0.0)
		body.add_child(collision)
		var visual := MeshInstance3D.new()
		var mesh := BoxMesh.new()
		mesh.size = shape.size
		visual.mesh = mesh
		visual.position = collision.position
		var material := StandardMaterial3D.new()
		material.albedo_color = Color("8caaa6") if sliding else Color("b7aa8f")
		material.roughness = 1.0
		visual.material_override = material
		body.add_child(visual)
		panel_meshes.append(visual)
	update_panels()

func _physics_process(delta: float) -> void:
	fraction = move_toward(fraction, 1.0 if opened else 0.0, delta / 0.65)
	update_panels()

func update_panels() -> void:
	for index: int in range(panels.size()):
		if sliding:
			panels[index].position.x = (-1.0 if index == 0 else 1.0) * (width / 4.0 + fraction * width * 0.5)
		else:
			panels[index].rotation.y = fraction * PI / 2.0

func request_toggle(player_position: Vector3) -> String:
	var local: Vector3 = to_local(player_position)
	# Reject closing with a capsule in the doorway, and either motion in a hinge sweep.
	var in_sweep: bool = local.x > -0.3 and local.x < width + 0.3 and local.z < 0.3 and local.z > -width - 0.3
	if not sliding and in_sweep:
		return "请先离开门板扫掠区域"
	if sliding and opened and absf(local.z) < 0.45 and absf(local.x) < width * 0.5 + 0.24:
		return "门洞有人，暂不关闭"
	opened = not opened
	return title + ("正在打开" if opened else "正在关闭")

func set_visual_fade(fade: bool) -> void:
	for visual: MeshInstance3D in panel_meshes:
		var surface := visual.material_override as StandardMaterial3D
		surface.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA if fade else BaseMaterial3D.TRANSPARENCY_DISABLED
		surface.albedo_color.a = 0.22 if fade else 1.0
