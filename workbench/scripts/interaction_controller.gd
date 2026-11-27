extends Node3D
## Functional samples: grounded alignment, guarded exits and measured avatar contacts.
const FactoryScript = preload("res://scripts/prop_layout.gd")
const BicycleScript = preload("res://scripts/bicycle_motor.gd")
var world: Node3D
var state: String = "walking"
var state_elapsed: float = 0.0
var state_progress: float = 0.0
var bench_data: Dictionary
var bike_data: Dictionary
var bike: CharacterBody3D
var lift_button: Marker3D
var button_approach: Vector3
var factory: RefCounted
var transition_start: Vector3
var transition_target: Vector3
var initial_pose: Dictionary = {}
var aligned: bool = false
var button_sent: bool = false
var notice: String = ""
var recorded_states: Array[String] = ["walking"]
var transition_count: int = 0
var swing_foot: String = "foot_left"
var transition_start_angle: float = 0.0
var bicycle_side: String = "right"
var bicycle_mount_from: float = 0.
var pending_dismount: bool = false

func _ready() -> void:
	process_physics_priority = -20
	factory = FactoryScript.new()
	bench_data = world.bench_data
	bike = BicycleScript.new()
	bike.name = "BicycleMotor"
	world.add_child(bike)
	bike.global_position = world.p(14.9,7.1,.12)
	bike_data = factory.build_bicycle(bike,Vector3.ZERO)
	bike.data = bike_data
	bike.factory = factory
	var collider := CollisionShape3D.new()
	collider.name = "CollisionShape3D"
	var shape := BoxShape3D.new()
	shape.size = bike_data["collision_size"]
	collider.shape = shape
	collider.position = bike_data["collision_offset"]
	bike.add_child(collider)
	bike.rider_shape = CapsuleShape3D.new()
	bike.rider_shape.radius = .36
	bike.rider_shape.height = 1.5
	bike.rider_collision = CollisionShape3D.new()
	bike.rider_collision.name = "RiderClearance"
	bike.rider_collision.shape = bike.rider_shape
	bike.rider_collision.position.y = 1.0
	bike.rider_collision.disabled = true
	bike.add_child(bike.rider_collision)
	lift_button = Marker3D.new()
	lift_button.name = "LiftButtonContact"
	lift_button.position = world.p(21.65,11.38,1.36)
	world.add_child(lift_button)
	button_approach = world.p(21.65,12.05,.36)
	world.block("LiftButtonPanel",lift_button.position+Vector3(0,0,-.04),Vector3(.22,.32,.06),"697e80",false)
	world.block("LiftCallKey",lift_button.position,Vector3(.09,.09,.055),"daa75e",false)
	world.lift_door.occupant = world.player
	world.left_door.occupant = world.player
	world.right_door.occupant = world.player
	var guards: Array[PhysicsBody3D] = [world.player,bike]
	for door: Node3D in world.doors:
		door.guard_bodies = guards

func _set_state(next: String) -> void:
	state = next
	state_elapsed = 0
	state_progress = 0
	transition_count += 1
	recorded_states.append(next)

func _anchor(data: Dictionary, name: String) -> Vector3:
	return data["anchors"][name].global_position

func _facing_near(point: Vector3, radius: float) -> bool:
	var delta: Vector3 = point-world.player.global_position
	var horizontal := Vector2(delta.x,delta.z)
	return horizontal.length()<radius and (horizontal.length()<.25 or world.player.facing.dot(horizontal.normalized())>.15)

func _visible(point: Vector3, allowed: PhysicsBody3D = null) -> bool:
	var query := PhysicsRayQueryParameters3D.create(world.player.global_position+Vector3.UP*.8,point+Vector3.UP*.8)
	query.exclude = [world.player.get_rid()]
	var hit: Dictionary = get_world_3d().direct_space_state.intersect_ray(query)
	return hit.is_empty() or hit.get("collider")==allowed

func is_clear(point: Vector3, ignore_bench: bool = false) -> bool:
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = world.player.body_shape
	query.transform = Transform3D(Basis.IDENTITY,point+Vector3.UP*.8)
	query.exclude = [world.player.get_rid(),bike.get_rid()]
	if ignore_bench:
		query.exclude = [world.player.get_rid(),bike.get_rid(),bench_data["collision_body"].get_rid()]
	return get_world_3d().direct_space_state.intersect_shape(query,1).is_empty()

func _clear_path(from: Vector3, to: Vector3, ignore_bench: bool = false) -> bool:
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = world.player.body_shape
	# Lift only this horizontal-transition query 5mm above support contact.
	# Otherwise sub-millimetre floor settling reports a blocked cast at its very end.
	# Wall/prop masks, capsule size and the >.995 motion fraction remain unchanged.
	query.transform = Transform3D(Basis.IDENTITY,from+Vector3.UP*.805)
	query.motion = to-from
	query.exclude = [world.player.get_rid(),bike.get_rid()]
	if ignore_bench:
		query.exclude = [world.player.get_rid(),bike.get_rid(),bench_data["collision_body"].get_rid()]
	var result: PackedFloat32Array = get_world_3d().direct_space_state.cast_motion(query)
	return result.is_empty() or result[0]>.995

func _snapshot() -> Dictionary:
	var result: Dictionary = {}
	for key: String in ["pelvis","hand_left","hand_right","foot_left","foot_right"]:
		result[key] = world.player.avatar.joints.get(key,world.player.global_position)
	result["lean"] = 0.0
	return result

func _seat_pose() -> Dictionary:
	var hip: Vector3 = _anchor(bench_data,"seat")
	return {"pelvis":bench_data["anchors"]["seat"],"hand_left":hip+Vector3(-.20,.12,.31),"hand_right":hip+Vector3(.20,.12,.31),"foot_left":bench_data["anchors"]["foot_left"],"foot_right":bench_data["anchors"]["foot_right"],"lean":.03}

func _ride_pose() -> Dictionary:
	return {"pelvis":bike_data["anchors"]["saddle"],"hand_left":bike_data["anchors"]["grip_left"],"hand_right":bike_data["anchors"]["grip_right"],"foot_left":bike_data["anchors"]["pedal_left"],"foot_right":bike_data["anchors"]["pedal_right"],"lean":.95,"facing_source":bike}

func _blend_pose(target: Dictionary, weight: float) -> void:
	var result: Dictionary = {}
	for key: String in ["pelvis","hand_left","hand_right","foot_left","foot_right"]:
		var value: Variant = target[key]
		var point: Vector3 = value.global_position if value is Marker3D else value
		result[key] = initial_pose[key].lerp(point,weight)
	result["lean"] = lerpf(float(initial_pose.get("lean",0)),float(target.get("lean",0)),weight)
	if state in ["mount","dismount"]:
		result[swing_foot].y += sin(weight*PI)*.32
		result["pelvis"].y += sin(weight*PI)*.08
	world.player.avatar.pose_override = result

func _lock_player(locked: bool) -> void:
	world.player.locomotion_locked = locked
	world.player.gravity_enabled = not locked
	world.player.scripted_velocity = Vector3.ZERO
	world.player.velocity = Vector3.ZERO

func _restore_walk() -> void:
	pending_dismount = false
	world.player.ride_source = null
	world.player.collision_layer = 1
	world.player.collision_mask = 1
	world.player.remove_collision_exception_with(bench_data["collision_body"])
	world.player.avatar.pose_override = {}
	_lock_player(false)
	_set_state("walking")

func reset_sample(reset_vehicle: bool = false) -> void:
	bike.stop()
	_restore_walk()
	if reset_vehicle:
		bike.position = world.p(14.9,7.1,.14)
		bike.rotation.y = 0
		bike.wheel_angle = 0
		bike.pedal_angle = 0
		bike.reset_physics_interpolation()

func _start_transition(next: String, target: Vector3) -> void:
	if next == "mount":
		bicycle_mount_from = 1.-state_progress if state == "dismount" else 0.
	transition_start = world.player.global_position
	transition_target = target
	initial_pose = _snapshot()
	transition_start_angle = atan2(world.player.facing.x,world.player.facing.y)
	aligned = false
	_lock_player(true)
	_set_state(next)

func handle_interact() -> bool:
	if not world.player.control_enabled or world.player.input_suspended:
		return true
	if state=="seated":
		for key: String in ["stand_exit","stand_exit_left","stand_exit_right"]:
			var exit: Vector3 = _anchor(bench_data,key)
			if is_clear(exit) and _clear_path(world.player.global_position,exit,true):
				_start_transition("stand_up",exit)
				return true
		notice = "起身位置被挡住，请先清空座椅前方"
		return true
	if state=="riding":
		if bike.actual_speed>.18 or bike.speed>.18:
			notice = "先按 S 刹停，再按 E 下车"
			return true
		if bike.painted_motion and not bike.crank_at_rest():
			pending_dismount = true
			return true
		pending_dismount = false
		for key: String in ["exit_right","exit_left"]:
			var exit: Vector3 = _anchor(bike_data,key)
			if is_clear(exit) and _clear_path(bike.global_position,exit):
				bicycle_side = key.trim_prefix("exit_")
				if bike.painted_motion:
					world.player.facing = Vector2(sin(bike.rotation.y), cos(bike.rotation.y))
					swing_foot = "foot_left" if bicycle_side == "right" else "foot_right"
				bike.stop()
				world.player.ride_source = null
				_start_transition("dismount",exit)
				return true
		notice = "自行车两侧都被挡住，暂时不能下车"
		return true
	if state!="walking":
		return true
	if _facing_near(_anchor(bench_data,"approach"),1.05) and _visible(_anchor(bench_data,"approach"),bench_data["collision_body"]):
		_start_transition("align_seat",_anchor(bench_data,"approach"))
		return true
	var saddle: Vector3 = _anchor(bike_data,"saddle")
	var bike_delta := Vector2(saddle.x-world.player.position.x,saddle.z-world.player.position.z)
	if bike_delta.length()<1.35 and world.player.facing.dot(bike_delta.normalized())>.15 and _visible(bike.position,bike):
		if not bike.rider_space_clear(world.player.get_rid()):
			notice = "骑乘身体上方或周围有障碍，暂时不能上车"
			return true
		var left: Vector3 = _anchor(bike_data,"mount_left")
		var right: Vector3 = _anchor(bike_data,"mount_right")
		var target: Vector3 = left if world.player.position.distance_to(left)<world.player.position.distance_to(right) else right
		if is_clear(target) and _clear_path(world.player.position,target) and _clear_path(target,bike.position):
			bicycle_side = "left" if target == left else "right"
			_start_transition("align_bike",target)
		else:
			notice = "自行车接近位置被挡住"
		return true
	if -world.player.position.z>11.25 and _facing_near(button_approach,1.15) and _visible(button_approach):
		_start_transition("button_press",button_approach)
		aligned = false
		button_sent = false
		return true
	return false

func interaction_label() -> String:
	if state=="seated":
		return "E · 起身"
	if state=="riding":
		return "W 前进 · S 刹车 · A/D 转向 · E 停车后下车"
	if state!="walking":
		return "交互进行中 · "+state
	if _facing_near(_anchor(bench_data,"approach"),1.05):
		return "E · 坐到公交站座椅"
	if _facing_near(bike.position,1.35):
		return "E · 骑上自行车"
	if -world.player.position.z>11.25 and _facing_near(button_approach,1.15):
		return "E · 电梯按钮"
	return ""

func _align(delta: float) -> bool:
	var offset: Vector3 = transition_target-world.player.global_position
	offset.y = 0
	if offset.length()<.025:
		world.player.scripted_velocity = Vector3.ZERO
		return true
	world.player.scripted_velocity = offset.normalized()*minf(2.8,offset.length()/delta)
	if state_elapsed>1.8:
		notice = "接近路线被挡住，已取消交互"
		_restore_walk()
	return false

func _physics_process(delta: float) -> void:
	if not is_instance_valid(world.player):
		return
	var paused: bool = not world.player.control_enabled or world.player.input_suspended
	bike.input_enabled = not paused
	if paused:
		world.player.scripted_velocity = Vector3.ZERO
		return
	if pending_dismount and state == "riding":
		if Input.is_action_pressed("move_up"):
			pending_dismount = false
		elif bike.crank_at_rest():
			handle_interact()
	state_elapsed += delta
	match state:
		"walking":
			pass
		"align_seat":
			if _align(delta):
				if not aligned:
					aligned = true
					state_elapsed = 0
				var turn: float = smoothstep(0,1,clampf(state_elapsed/.26,0,1))
				var angle: float = lerp_angle(transition_start_angle,0.0,turn)
				world.player.facing = Vector2(sin(angle),cos(angle))
				if turn>=1:
					# Capture the turned standing pose, not the opposite-facing old limbs.
					world.player.avatar.facing_angle = 0
					world.player.avatar.gait_strength = 0
					world.player.avatar.pose_override = {}
					world.player.avatar.update_pose()
					world.player.add_collision_exception_with(bench_data["collision_body"])
					_start_transition("sit_down",Vector3(_anchor(bench_data,"seat").x,.135,_anchor(bench_data,"seat").z))
		"sit_down":
			state_progress = clampf(state_elapsed/.65,0,1)
			var t: float = smoothstep(0,1,state_progress)
			var target: Vector3 = transition_start.lerp(transition_target,t)
			world.player.scripted_velocity = (target-world.player.position)/delta
			_blend_pose(_seat_pose(),t)
			if state_progress>=1:
				world.player.scripted_velocity = Vector3.ZERO
				world.player.avatar.pose_override = _seat_pose()
				_set_state("seated")
		"seated":
			world.player.avatar.pose_override = _seat_pose()
		"stand_up":
			state_progress = clampf(state_elapsed/.65,0,1)
			var t: float = smoothstep(0,1,state_progress)
			world.player.scripted_velocity = ((transition_start.lerp(transition_target,t)-world.player.position)/delta).limit_length(2.8)
			var pose: Dictionary = world.player.avatar.standing_pose()
			_blend_pose(pose,t)
			if state_progress>=1 and world.player.position.distance_to(transition_target)<.03 and is_clear(transition_target):
				_restore_walk()
		"align_bike":
			if _align(delta):
				if not _clear_path(world.player.position,bike.position) or not bike.rider_space_clear(world.player.get_rid()):
					notice = "上车路径被挡住，已取消"
					_restore_walk()
					return
				if bike.painted_motion:
					if not aligned:
						aligned = true
						state_elapsed = 0.
					var turn: float = smoothstep(0., 1., clampf(state_elapsed/.20, 0., 1.))
					var yaw: float = lerp_angle(transition_start_angle, bike.rotation.y, turn)
					world.player.facing = Vector2(sin(yaw), cos(yaw))
					if turn < 1.:
						return
				world.player.collision_layer = 0
				world.player.collision_mask = 0
				swing_foot = "foot_left" if bike.to_local(world.player.position).x>0 else "foot_right"
				_start_transition("mount",bike.position)
		"mount":
			state_progress = clampf(state_elapsed/.75,0,1)
			var t: float = smoothstep(0,1,state_progress)
			world.player.position = transition_start.lerp(bike.position,t)
			var angle: float = lerp_angle(transition_start_angle,bike.rotation.y,t)
			world.player.facing = Vector2(sin(angle),cos(angle))
			_blend_pose(_ride_pose(),t)
			if state_progress>=1:
				world.player.ride_source = bike
				world.player.avatar.pose_override = _ride_pose()
				bike.rider_active = true
				_set_state("riding")
		"riding":
			world.player.avatar.pose_override = _ride_pose()
		"dismount":
			state_progress = clampf(state_elapsed/.75,0,1)
			var t: float = smoothstep(0,1,state_progress)
			var next: Vector3 = transition_start.lerp(transition_target,t)
			if not is_clear(transition_target) or not _clear_path(world.player.position,next):
				if _clear_path(world.player.position,bike.position) and bike.rider_space_clear(world.player.get_rid()):
					_start_transition("mount",bike.position)
					notice = "下车路线刚被挡住，返回车上"
				else:
					state_elapsed = maxf(0,state_elapsed-delta)
					notice = "下车路线被挡住，等待空间"
				return
			world.player.position = next
			_blend_pose(world.player.avatar.standing_pose(),t)
			if state_progress>=1:
				_restore_walk()
		"button_press":
			if not aligned:
				if _align(delta):
					aligned = true
					state_elapsed = 0
					world.player.facing = Vector2.DOWN
					initial_pose = _snapshot()
				return
			var weight: float = sin(clampf(state_elapsed/.6,0,1)*PI)
			var pose: Dictionary = world.player.avatar.standing_pose()
			pose["hand_right"] = lift_button.global_position
			pose["lean"] = .35
			_blend_pose(pose,weight)
			if state_elapsed>=.30 and not button_sent:
				button_sent = true
				notice = world.lift_door.request_toggle(world.player.position)
			if state_elapsed>=.6:
				_restore_walk()
