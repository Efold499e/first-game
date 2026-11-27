extends CharacterBody3D
## One motion authority for both parked and ridden bicycle.
var rider_active: bool = false
var input_enabled: bool = true
var speed: float = 0.0
var actual_speed: float = 0.0
var wheel_angle: float = 0.0
var pedal_angle: float = 0.0
var max_speed: float = 4.8
var data: Dictionary
var factory: RefCounted
var rider_shape: CapsuleShape3D
var rider_collision: CollisionShape3D
var rider_profile_active: bool = false
var painted_motion: bool = false

func _ready() -> void:
	process_physics_priority = -10
	floor_snap_length = .3
	floor_constant_speed = true
	floor_max_angle = deg_to_rad(30)
	safe_margin = .002

func _can_rotate(angle: float) -> bool:
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = $CollisionShape3D.shape
	query.transform = Transform3D(Basis(Vector3.UP,angle),global_position+Vector3.UP*data["collision_offset"].y)
	query.exclude = [get_rid()]
	if not get_world_3d().direct_space_state.intersect_shape(query,1).is_empty():
		return false
	if rider_active:
		query.shape = rider_shape
		query.transform = Transform3D(Basis(Vector3.UP,angle),global_position+Vector3.UP)
		return get_world_3d().direct_space_state.intersect_shape(query,1).is_empty()
	return true

func rider_space_clear(player_rid: RID) -> bool:
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = rider_shape
	query.transform = Transform3D(global_basis,global_position+Vector3.UP)
	query.exclude = [get_rid(),player_rid]
	return get_world_3d().direct_space_state.intersect_shape(query,1).is_empty()


func crank_at_rest() -> bool:
	return absf(wrapf(pedal_angle, -PI, PI)) < .015

func _physics_process(delta: float) -> void:
	if rider_collision and rider_profile_active!=rider_active:
		rider_profile_active = rider_active
		rider_collision.disabled = not rider_active
	if not input_enabled:
		speed = 0
		velocity = Vector3.ZERO
		actual_speed = 0
		return
	var throttle: bool = rider_active and input_enabled and Input.is_action_pressed("move_up")
	var braking: bool = rider_active and input_enabled and Input.is_action_pressed("move_down")
	var desired: float = max_speed if throttle and not braking else 0.0
	speed = move_toward(speed,desired,(6.0 if desired>speed else (9.0 if braking else 4.0))*delta)
	var steer: float = Input.get_axis("move_left","move_right") if rider_active and input_enabled else 0.0
	var target_angle: float = rotation.y-steer*1.8*delta*minf(1,speed/1.5)
	if absf(target_angle-rotation.y)>.00001 and _can_rotate(target_angle):
		rotation.y = target_angle
	velocity = global_basis.z*speed+Vector3.UP*(-.1 if is_on_floor() else velocity.y-18.0*delta)
	var previous: Vector3 = global_position
	move_and_slide()
	var motion: Vector3 = global_position-previous
	var horizontal := Vector3(motion.x,0,motion.z)
	actual_speed = horizontal.length()/delta
	if actual_speed < speed*.2 and speed>.3:
		speed = actual_speed
	wheel_angle += horizontal.dot(global_basis.z)/data["wheel_radius"]
	if throttle and actual_speed>.05:
		pedal_angle += horizontal.length()/data["wheel_radius"]*.5
	elif painted_motion and actual_speed < .18 and speed < .18:
		pedal_angle = move_toward(pedal_angle, snappedf(pedal_angle, TAU), 19.*delta)
		if rider_active:
			var idle_yaw: float = snappedf(rotation.y, PI/4.)
			var next_yaw: float = move_toward(rotation.y, idle_yaw, 3.6*delta)
			if absf(next_yaw-rotation.y) > .00001 and _can_rotate(next_yaw):
				rotation.y = next_yaw
	if factory and not data.is_empty():
		factory.set_bicycle_phase(data,pedal_angle,wheel_angle)
		data["steering"].rotation.y = -steer*.2

func stop() -> void:
	speed = 0
	velocity = Vector3.ZERO
	rider_active = false
