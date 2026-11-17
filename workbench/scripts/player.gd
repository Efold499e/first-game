extends CharacterBody3D
## Camera-relative grounded movement adapted from Godot's MIT Cubio demo.
## See THIRD_PARTY.md. Deliberately removes its acceleration, jumping and orbit camera.

var walk_speed: float = 2.4
var run_speed: float = 4.2
var control_enabled: bool = true
var input_suspended: bool = false
var camera: Camera3D
var facing: Vector2 = Vector2.UP
var actual_speed: float = 0.0
var travelled: float = 0.0
var cycle_phase: float = 0.0
var motion_state: String = "idle"
var facing_marker: MeshInstance3D

func _ready() -> void:
	floor_snap_length = 0.3
	floor_constant_speed = true
	floor_stop_on_slope = true
	safe_margin = 0.002
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.24
	capsule.height = 1.6
	var collider := CollisionShape3D.new()
	collider.shape = capsule
	collider.position.y = 0.8
	add_child(collider)
	var mesh := CapsuleMesh.new()
	mesh.radius = 0.24
	mesh.height = 1.6
	var visual := MeshInstance3D.new()
	visual.mesh = mesh
	visual.position.y = 0.8
	var material := StandardMaterial3D.new()
	material.albedo_color = Color("d5e8ee")
	material.roughness = 1.0
	visual.material_override = material
	add_child(visual)
	facing_marker = MeshInstance3D.new()
	var marker_mesh := SphereMesh.new()
	marker_mesh.radius = 0.09
	marker_mesh.height = 0.18
	facing_marker.mesh = marker_mesh
	var marker_material := StandardMaterial3D.new()
	marker_material.albedo_color = Color("daaa63")
	facing_marker.material_override = marker_material
	add_child(facing_marker)

func _physics_process(delta: float) -> void:
	var intent := Input.get_vector("move_left", "move_right", "move_up", "move_down") if control_enabled and not input_suspended else Vector2.ZERO
	var right: Vector3 = camera.global_basis.x if camera else Vector3.RIGHT
	var forward: Vector3 = -camera.global_basis.z if camera else Vector3.FORWARD
	right.y = 0.0
	forward.y = 0.0
	var direction: Vector3 = (right.normalized() * intent.x - forward.normalized() * intent.y).limit_length(1.0)
	if intent.length_squared() > 0.001:
		facing = Vector2(direction.x, direction.z).normalized()
	var running: bool = Input.is_action_pressed("run")
	var speed: float = run_speed if running else walk_speed
	velocity.x = direction.x * speed
	velocity.z = direction.z * speed
	velocity.y = -0.1 if is_on_floor() else velocity.y - 18.0 * delta
	var previous: Vector3 = global_position
	move_and_slide()
	var movement := Vector2(global_position.x - previous.x, global_position.z - previous.z)
	actual_speed = movement.length() / delta
	travelled += movement.length()
	motion_state = ("run" if running else "walk") if actual_speed > 0.05 else "idle"
	if motion_state != "idle":
		cycle_phase = fposmod(cycle_phase + movement.length() / (2.52 if running else 1.92), 1.0)
	facing_marker.position = Vector3(facing.x * 0.27, 1.26, facing.y * 0.27)

func reset_at(point: Vector3) -> void:
	global_position = point
	velocity = Vector3.ZERO
	actual_speed = 0.0
	reset_physics_interpolation()

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		input_suspended = true
		for action: String in ["move_left", "move_right", "move_up", "move_down", "run"]:
			Input.action_release(action)
	elif what == NOTIFICATION_APPLICATION_FOCUS_IN:
		input_suspended = false
