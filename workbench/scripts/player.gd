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
const AvatarScript = preload("res://scripts/interaction_actor.gd")
var avatar: Node3D
var body_shape: CapsuleShape3D
var locomotion_locked: bool = false
var gravity_enabled: bool = true
var scripted_velocity: Vector3 = Vector3.ZERO
var ride_source: CharacterBody3D
var walk_driver: Node3D

func _ready() -> void:
	floor_snap_length = 0.3
	floor_constant_speed = true
	floor_stop_on_slope = true
	safe_margin = 0.002
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.24
	capsule.height = 1.6
	body_shape = capsule
	var collider := CollisionShape3D.new()
	collider.shape = capsule
	collider.position.y = 0.8
	add_child(collider)
	avatar = AvatarScript.new()
	avatar.name = "DiagnosticActor"
	add_child(avatar)

func _physics_process(delta: float) -> void:
	if is_instance_valid(ride_source):
		if is_instance_valid(walk_driver):
			walk_driver.reset_motion()
		global_position = ride_source.global_position
		velocity = Vector3.ZERO
		actual_speed = ride_source.actual_speed
		motion_state = "riding" if actual_speed>.05 else "riding_idle"
		avatar.facing_angle = ride_source.rotation.y
		avatar.gait_strength = 0
		return
	var intent := Input.get_vector("move_left", "move_right", "move_up", "move_down") if control_enabled and not input_suspended and not locomotion_locked else Vector2.ZERO
	var right: Vector3 = camera.global_basis.x if camera else Vector3.RIGHT
	var forward: Vector3 = -camera.global_basis.z if camera else Vector3.FORWARD
	right.y = 0.0
	forward.y = 0.0
	var direction: Vector3 = (right.normalized() * intent.x - forward.normalized() * intent.y).limit_length(1.0)
	if intent.length_squared() > 0.001:
		facing = Vector2(direction.x, direction.z).normalized()
	var running: bool = Input.is_action_pressed("run")
	var speed: float = run_speed if running else walk_speed
	var horizontal: Vector3 = direction * speed
	if is_instance_valid(walk_driver):
		horizontal = walk_driver.plan_horizontal_velocity(direction, horizontal, running, delta)
	velocity.x = horizontal.x
	velocity.z = horizontal.z
	if not scripted_velocity.is_zero_approx() and control_enabled and not input_suspended:
		velocity = scripted_velocity
	elif not gravity_enabled:
		velocity.y = 0
	else:
		velocity.y = -0.1 if is_on_floor() else velocity.y - 18.0 * delta
	var previous: Vector3 = global_position
	move_and_slide()
	var movement := Vector2(global_position.x - previous.x, global_position.z - previous.z)
	actual_speed = movement.length() / delta
	travelled += movement.length()
	if is_instance_valid(walk_driver):
		walk_driver.record_motion(movement.x, delta)
	motion_state = ("run" if running else "walk") if actual_speed > 0.05 else "idle"
	if motion_state != "idle":
		cycle_phase = fposmod(cycle_phase + movement.length() / (2.52 if running else 1.92), 1.0)
	avatar.facing_angle = atan2(facing.x,facing.y)
	avatar.gait_phase = cycle_phase
	avatar.gait_strength = minf(1,actual_speed/2.4) if not locomotion_locked else 0

func reset_at(point: Vector3) -> void:
	if is_instance_valid(walk_driver):
		walk_driver.reset_motion()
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
