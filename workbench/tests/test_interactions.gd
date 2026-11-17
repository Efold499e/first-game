extends SceneTree
## Injected-key functional checks of diagnostic interaction chains.
## Position resets and inserted blockers are explicit test fixtures, not recorded gameplay.

var world: Node3D
var failures: int = 0
var results: Array[Dictionary] = []
var held: Array[int] = []

func _initialize() -> void:
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--physics-hz="):
			Engine.physics_ticks_per_second = int(argument.get_slice("=",1))
	call_deferred("run")

func key(code: int, pressed: bool, echoed: bool = false) -> void:
	var event := InputEventKey.new()
	event.physical_keycode = code
	event.keycode = code
	event.pressed = pressed
	event.echo = echoed
	Input.parse_input_event(event)
	if pressed and not held.has(code):
		held.append(code)
	elif not pressed:
		held.erase(code)

func release() -> void:
	for code: int in held.duplicate():
		key(code,false)

func tick(seconds: float) -> void:
	var until: int = Engine.get_physics_frames() + maxi(1,roundi(seconds*Engine.physics_ticks_per_second))
	while Engine.get_physics_frames() < until:
		await physics_frame
	await process_frame

func drive(keys: Array[int], seconds: float) -> void:
	for code: int in keys:
		key(code,true)
	await tick(seconds)
	for code: int in keys:
		key(code,false)
	await tick(.03)

func pulse(code: int) -> void:
	await drive([code],.035)

func wait_state(expected: String, timeout: float = 3.0) -> bool:
	var deadline: int = Engine.get_physics_frames() + roundi(timeout*Engine.physics_ticks_per_second)
	while world.interactions.state != expected and Engine.get_physics_frames() < deadline:
		await physics_frame
	await tick(.04)
	return world.interactions.state == expected

func check(title: String, passed: bool, detail: String = "") -> void:
	results.append({"name":title,"passed":passed,"detail":detail})
	if not passed:
		failures += 1
	print(("PASS " if passed else "FAIL ")+title+" "+detail)

func fixture_player(at: Vector3, facing: Vector2) -> void:
	release()
	world.player.reset_at(at+Vector3.UP*.02)
	world.player.facing = facing
	if "--inspection-camera" in OS.get_cmdline_user_args():
		world.focus_inspection(at+Vector3.UP*.7)
	await tick(.12)

func blocker(at: Vector3, size: Vector3) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.name = "ExplicitTestBlocker"
	body.position = at + Vector3.UP*size.y*.5
	var collision := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = size
	collision.shape = shape
	body.add_child(collision)
	# Render explicit negative-test fixtures so recordings show why a path is blocked.
	var visual := MeshInstance3D.new()
	var mesh := BoxMesh.new()
	mesh.size = size
	visual.mesh = mesh
	var surface := StandardMaterial3D.new()
	surface.albedo_color = Color(.72,.38,.18,.45)
	surface.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	visual.material_override = surface
	body.add_child(visual)
	world.add_child(body)
	return body

func capture(title: String) -> void:
	if not "--capture-route" in OS.get_cmdline_user_args():
		return
	await RenderingServer.frame_post_draw
	var folder: String = ProjectSettings.globalize_path("res://../output/workbench")
	DirAccess.make_dir_recursive_absolute(folder)
	root.get_texture().get_image().save_png(folder.path_join(title+".png"))

func contact(joint: String, target: Vector3, tolerance: float = .04) -> void:
	var joints: Dictionary = world.player.avatar.joints
	if not joints.has(joint):
		check("joint_"+joint,false,"missing diagnostic joint")
		return
	var actual: Vector3 = joints[joint]
	var error: float = actual.distance_to(target)
	check("contact_"+joint,error<=tolerance,"error=%.5f"%error)

func bone_lengths(label: String) -> void:
	var joints: Dictionary = world.player.avatar.joints
	var constants: Dictionary = world.player.avatar.get_script().get_script_constant_map()
	var error: float = 0.0
	for side: String in ["left","right"]:
		for segment: Array in [["shoulder_","elbow_","ARM"],["elbow_","hand_","ARM"],["hip_","knee_","LEG"],["knee_","foot_","LEG"]]:
			var measured: float = joints[segment[0]+side].distance_to(joints[segment[1]+side])
			error = maxf(error,absf(measured-float(constants[segment[2]])))
	check("fixed_bone_lengths_"+label,error<.0001,"max_error=%.7f"%error)
	mesh_endpoints(label)

func mesh_endpoints(label: String) -> void:
	var avatar: Node3D = world.player.avatar
	var joints: Dictionary = avatar.joints
	var segments: Array = [["torso","pelvis","chest"]]
	for side: String in ["left","right"]:
		segments.append(["upper_arm_"+side,"shoulder_"+side,"elbow_"+side])
		segments.append(["lower_arm_"+side,"elbow_"+side,"hand_"+side])
		segments.append(["thigh_"+side,"hip_"+side,"knee_"+side])
		segments.append(["shin_"+side,"knee_"+side,"foot_"+side])
	var error: float = 0.0
	var valid: bool = true
	for segment: Array in segments:
		var visual: MeshInstance3D = avatar.pieces.get(segment[0])
		if not is_instance_valid(visual) or not visual.mesh is CylinderMesh or not is_equal_approx(visual.mesh.height,1.0):
			valid = false
			continue
		# Probe the actual rendered mesh's two cap centres in world coordinates.
		# This catches world-axis scaling even when all IK metadata is correct.
		var start: Vector3 = visual.global_transform*Vector3(0,-.5,0)
		var end: Vector3 = visual.global_transform*Vector3(0,.5,0)
		error = maxf(error,start.distance_to(joints[segment[1]]))
		error = maxf(error,end.distance_to(joints[segment[2]]))
	check("rendered_mesh_endpoints_"+label,valid and error<=.003,"segments=%d max_error=%.7f"%[segments.size(),error])

func fresh_world() -> void:
	release()
	if is_instance_valid(world):
		world.queue_free()
		await process_frame
	world = load("res://main.tscn").instantiate()
	root.add_child(world)
	await tick(.2)

func test_seating() -> bool:
	await fresh_world()
	await fixture_player(world.p(8,5.8,.12),Vector2.UP)
	await pulse(KEY_E)
	check("far_interact_does_not_teleport",world.interactions.state=="walking")
	var anchors: Dictionary = world.interactions.bench_data["anchors"]
	await fixture_player(anchors["approach"].global_position,Vector2.UP)
	key(KEY_E,true)
	await tick(.12)
	# Repeat OS key events while held must not restart/duplicate the transition.
	for index: int in range(3):
		key(KEY_E,true,true)
		await tick(.06)
	check("sit_held_key_single_transition",await wait_state("seated"))
	key(KEY_E,false)
	await tick(.15)
	check("seated_state_stable",world.interactions.state=="seated")
	contact("pelvis",anchors["seat"].global_position,.03)
	contact("foot_left",anchors["foot_left"].global_position)
	contact("foot_right",anchors["foot_right"].global_position)
	bone_lengths("seated")
	await capture("interaction-bench-seated")
	var previous: Vector3 = world.player.position
	await drive([KEY_D,KEY_SHIFT],.35)
	check("seated_walk_input_locked",world.player.position.distance_to(previous)<.015)
	var blockers: Array[StaticBody3D] = []
	for name: String in ["stand_exit","stand_exit_left","stand_exit_right"]:
		blockers.append(blocker(anchors[name].global_position,Vector3(.75,2.2,.75)))
	await tick(.12)
	await pulse(KEY_E)
	await tick(.9)
	check("blocked_stand_keeps_seated",world.interactions.state=="seated")
	for body: StaticBody3D in blockers:
		body.queue_free()
	await tick(.1)
	await pulse(KEY_E)
	check("stand_up_returns_to_walking",await wait_state("walking"))
	previous = world.player.position
	await drive([KEY_D],.2)
	check("movement_restored_after_standing",world.player.position.x>previous.x+.25)
	# Re-enter after a complete exit; no stale occupied flag is allowed.
	await fixture_player(anchors["approach"].global_position,Vector2.UP)
	await pulse(KEY_E)
	for index: int in range(3):
		await pulse(KEY_E)
	check("seat_reentry",await wait_state("seated"))
	check("rapid_E_during_sit_does_not_duplicate",world.interactions.recorded_states.count("stand_up")==1)
	await pulse(KEY_F5)
	check("reset_exits_seated",world.interactions.state=="walking" and world.player.collision_mask==1)
	return true

func test_bicycle() -> bool:
	await fresh_world()
	var data: Dictionary = world.interactions.bike_data
	var anchors: Dictionary = data["anchors"]
	await fixture_player(anchors["approach"].global_position,Vector2.LEFT)
	key(KEY_E,true)
	await tick(.12)
	key(KEY_E,true,true)
	check("mount_held_key_single_transition",await wait_state("riding"))
	key(KEY_E,false)
	await tick(.12)
	check("riding_state_stable",world.interactions.state=="riding")
	contact("pelvis",anchors["saddle"].global_position)
	contact("hand_left",anchors["grip_left"].global_position)
	contact("hand_right",anchors["grip_right"].global_position)
	contact("foot_left",anchors["pedal_left"].global_position)
	contact("foot_right",anchors["pedal_right"].global_position)
	bone_lengths("mounted")
	await capture("interaction-bicycle-mounted")
	var previous: Vector3 = world.interactions.bike.position
	await drive([KEY_W],.60)
	var distance: float = world.interactions.bike.position.distance_to(previous)
	check("riding_real_displacement",distance>.70 and distance<2.5,"distance=%.5f"%distance)
	check("rider_follows_vehicle",world.player.position.distance_to(world.interactions.bike.position)<.12)
	contact("hand_left",anchors["grip_left"].global_position)
	contact("foot_left",anchors["pedal_left"].global_position)
	await drive([KEY_S],.5)
	var stopped_velocity: Vector3 = world.interactions.bike.velocity
	check("bicycle_brake_stops",Vector2(stopped_velocity.x,stopped_velocity.z).length()<.08)
	var obstacle: StaticBody3D = blocker(world.interactions.bike.position+Vector3(0,0,1.5),Vector3(3,2.4,.3))
	await tick(.1)
	await drive([KEY_W],.7)
	previous = world.interactions.bike.position
	var wheel_before: float = data["front_wheel"].rotation.x
	await drive([KEY_W],.3)
	check("bike_collision_blocks",world.interactions.bike.position.distance_to(previous)<.025)
	check("blocked_wheel_stops",absf(data["front_wheel"].rotation.x-wheel_before)<.025)
	obstacle.queue_free()
	await tick(.1)
	var exit_blockers: Array[StaticBody3D] = []
	for name: String in ["exit_left","exit_right"]:
		exit_blockers.append(blocker(anchors[name].global_position,Vector3(.85,2.2,.85)))
	await tick(.1)
	await pulse(KEY_E)
	await tick(.9)
	check("blocked_dismount_remains_riding",world.interactions.state=="riding")
	for body: StaticBody3D in exit_blockers:
		body.queue_free()
	await tick(.1)
	await pulse(KEY_E)
	check("dismount_returns_to_walking",await wait_state("walking"))
	previous = world.player.position
	await drive([KEY_D],.2)
	check("movement_restored_after_dismount",world.player.position.x>previous.x+.25)
	await capture("interaction-bicycle-dismounted")
	return true

func test_elevator() -> bool:
	await fresh_world()
	await fixture_player(world.p(21.65,12.05,.36),Vector2.DOWN)
	await pulse(KEY_E)
	check("button_press_state",world.interactions.state=="button_press")
	var previous: Vector3 = world.player.position
	await drive([KEY_A],.18)
	check("button_press_locks_movement",world.player.position.distance_to(previous)<.015)
	while world.interactions.state=="button_press" and world.interactions.state_elapsed<.29:
		await physics_frame
	await process_frame
	var hand_position: Vector3 = world.player.avatar.joints["hand_right"]
	var button_error: float = hand_position.distance_to(world.interactions.lift_button.global_position)
	check("button_hand_reaches_contact",world.interactions.state=="button_press" and button_error<.04,"phase=%.4f error=%.5f"%[world.interactions.state_elapsed,button_error])
	mesh_endpoints("button")
	await capture("interaction-elevator-button")
	await tick(1.25)
	check("button_opens_lift",world.lift_door.opened and world.lift_door.fraction>.99)
	check("button_returns_to_walking",world.interactions.state=="walking")
	# Return to the call position and request closure using the same real E path.
	await fixture_player(world.p(21.65,12.05,.36),Vector2.DOWN)
	await pulse(KEY_E)
	await tick(.64)
	check("lift_begins_closing",not world.lift_door.opened and world.lift_door.fraction<.99 and world.lift_door.fraction>.05,"fraction=%.3f"%world.lift_door.fraction)
	# Explicit fixture: introduce the physical player after closing has started.
	world.player.reset_at(world.p(20.7,11.2,.36)+Vector3.UP*.02)
	await tick(.15)
	check("closing_occupant_reopens_lift",world.lift_door.opened)
	await tick(.75)
	check("occupied_lift_remains_open",world.lift_door.fraction>.99)
	await capture("interaction-elevator-antipinch")
	return true

func test_bicycle_turning() -> bool:
	await fresh_world()
	var anchors: Dictionary = world.interactions.bike_data["anchors"]
	await fixture_player(anchors["approach"].global_position,Vector2.LEFT)
	await pulse(KEY_E)
	for index: int in range(3):
		await pulse(KEY_E)
	check("turn_sample_mount",await wait_state("riding"))
	var initial: float = world.interactions.bike.rotation.y
	await drive([KEY_W,KEY_D],.7)
	var right_angle: float = world.interactions.bike.rotation.y
	check("ride_right_steers",absf(right_angle-initial)>.02,"angle=%.5f"%right_angle)
	contact("hand_left",anchors["grip_left"].global_position)
	contact("hand_right",anchors["grip_right"].global_position)
	contact("foot_left",anchors["pedal_left"].global_position)
	contact("foot_right",anchors["pedal_right"].global_position)
	bone_lengths("steering")
	await pulse(KEY_ESCAPE)
	var paused_bike: Vector3 = world.interactions.bike.position
	var paused_rider: Vector3 = world.player.position
	await drive([KEY_W,KEY_D],.25)
	check("riding_menu_freezes_vehicle",world.interactions.bike.position.distance_to(paused_bike)<.01)
	check("riding_menu_freezes_rider",world.player.position.distance_to(paused_rider)<.01 and world.interactions.state=="riding")
	await pulse(KEY_ESCAPE)
	await drive([KEY_W],.2)
	world.player.notification(NOTIFICATION_APPLICATION_FOCUS_OUT)
	paused_bike = world.interactions.bike.position
	await tick(.2)
	check("riding_focus_out_freezes_vehicle",world.interactions.bike.position.distance_to(paused_bike)<.01)
	check("riding_focus_out_retains_state",world.interactions.state=="riding")
	world.player.notification(NOTIFICATION_APPLICATION_FOCUS_IN)
	await drive([KEY_W,KEY_A],.5)
	var left_delta: float = world.interactions.bike.rotation.y-right_angle
	check("ride_left_reverses_steering",left_delta*(right_angle-initial)<-.0004,"delta=%.5f"%left_delta)
	await capture("interaction-bicycle-turning")
	await pulse(KEY_F5)
	check("reset_exits_riding",world.interactions.state=="walking" and not world.interactions.bike.rider_active and world.player.collision_mask==1)
	check("reset_returns_bicycle_to_parking",Vector2(world.interactions.bike.position.x-14.9,world.interactions.bike.position.z+7.1).length()<.01)
	return true

func test_mount_path_and_dynamic_dismount() -> bool:
	await fresh_world()
	var anchors: Dictionary = world.interactions.bike_data["anchors"]
	# Reported reproduction: center=(15.5,.47,-7.1), dimensions=(.08,.70,.25).
	var pillar_center: Vector3 = world.p(15.5,7.1,.47)
	var pillar: StaticBody3D = blocker(pillar_center-Vector3.UP*.35,Vector3(.08,.70,.25))
	await tick(.1)
	await fixture_player(anchors["approach"].global_position,Vector2.LEFT)
	await pulse(KEY_E)
	await tick(1.2)
	check("small_pillar_blocks_mount_path",world.interactions.state=="walking" and not world.interactions.bike.rider_active)
	var root_point: Vector3 = world.player.position
	var dx: float = maxf(0,absf(root_point.x-pillar_center.x)-.04)
	var dz: float = maxf(0,absf(root_point.z-pillar_center.z)-.125)
	check("blocked_mount_body_stays_outside_pillar",Vector2(dx,dz).length()>.235)
	var feet_clear: bool = true
	for name: String in ["foot_left","foot_right"]:
		var foot: Vector3 = world.player.avatar.joints[name]
		if absf(foot.x-pillar_center.x)<.095 and absf(foot.z-pillar_center.z)<.180 and foot.y>.065 and foot.y<.875:
			feet_clear = false
	check("blocked_mount_feet_stay_outside_pillar",feet_clear)
	pillar.queue_free()
	await tick(.1)
	await pulse(KEY_E)
	check("mount_recovers_after_small_pillar_removed",await wait_state("riding"))
	await pulse(KEY_E)
	check("dynamic_dismount_started",world.interactions.state=="dismount")
	var exit_obstacle: StaticBody3D = blocker(world.interactions.transition_target,Vector3(.85,2.2,.85))
	await tick(.1)
	var returned: bool = await wait_state("riding")
	check("dynamic_dismount_returns_safely_to_vehicle",returned,"state=%s notice=%s player=%s target=%s path_back=%s rider_clear=%s"%[world.interactions.state,world.interactions.notice,world.player.position,world.interactions.transition_target,world.interactions._clear_path(world.player.position,world.interactions.bike.position),world.interactions.bike.rider_space_clear(world.player.get_rid())])
	if not returned:
		var debug_query := PhysicsShapeQueryParameters3D.new()
		debug_query.shape = world.player.body_shape
		debug_query.transform = Transform3D(Basis.IDENTITY,world.player.position+Vector3.UP*.8)
		debug_query.exclude = [world.player.get_rid(),world.interactions.bike.get_rid()]
		for hit: Dictionary in world.get_world_3d().direct_space_state.intersect_shape(debug_query,16):
			print("DISMOUNT DEBUG current overlap ",hit["collider"].name," at ",hit["collider"].global_position)
		debug_query.motion = world.interactions.bike.position-world.player.position
		print("DISMOUNT DEBUG cast ",world.get_world_3d().direct_space_state.cast_motion(debug_query)," margin ",debug_query.margin," motion ",debug_query.motion)
	check("rollback_keeps_collision_ownership",world.player.collision_mask==0 and world.interactions.bike.rider_active and not world.interactions.bike.rider_collision.disabled)
	exit_obstacle.queue_free()
	await tick(.1)
	await pulse(KEY_E)
	check("dynamic_dismount_recovers_after_exit_cleared",await wait_state("walking"))
	return true

func test_vehicle_in_elevator_doorway() -> bool:
	await fresh_world()
	await fixture_player(world.p(21.65,12.05,.36),Vector2.DOWN)
	await pulse(KEY_E)
	await tick(1.4)
	var parked_in_door: Vector3 = world.p(20.7,11.9,.36)
	world.interactions.bike.position = parked_in_door
	world.interactions.bike.reset_physics_interpolation()
	await tick(.15)
	var before: Vector3 = world.interactions.bike.position
	await pulse(KEY_E)
	await tick(1.1)
	check("vehicle_doorway_refuses_closing",world.lift_door.opened and world.lift_door.fraction>.99)
	var movement: Vector3 = world.interactions.bike.position-before
	check("door_does_not_squeeze_stationary_bicycle",Vector2(movement.x,movement.z).length()<.015,"distance=%.6f"%Vector2(movement.x,movement.z).length())
	world.interactions.bike.position = world.p(14.9,7.1,.14)
	world.interactions.bike.reset_physics_interpolation()
	await tick(.15)
	await pulse(KEY_E)
	await tick(.64)
	check("vehicle_antipinch_test_starts_during_close",not world.lift_door.opened and world.lift_door.fraction>.05 and world.lift_door.fraction<.99)
	world.interactions.bike.position = parked_in_door
	world.interactions.bike.reset_physics_interpolation()
	await tick(.15)
	check("closing_bicycle_occupant_reopens_lift",world.lift_door.opened)
	await tick(.75)
	movement = world.interactions.bike.position-parked_in_door
	check("reopening_does_not_squeeze_bicycle",Vector2(movement.x,movement.z).length()<.015 and world.lift_door.fraction>.99)
	return true

func test_rider_overhead_clearance() -> bool:
	await fresh_world()
	var anchors: Dictionary = world.interactions.bike_data["anchors"]
	# This beam is above the bicycle's 1.12-high body but intersects a mounted rider.
	var low_roof: StaticBody3D = blocker(world.interactions.bike.position+Vector3(0,1.4,0),Vector3(.8,.2,1.5))
	await tick(.1)
	await fixture_player(anchors["approach"].global_position,Vector2.LEFT)
	await pulse(KEY_E)
	await tick(1.2)
	check("overhead_obstacle_blocks_mount",world.interactions.state=="walking" and not world.interactions.bike.rider_active)
	low_roof.queue_free()
	await tick(.12)
	await pulse(KEY_E)
	check("mount_recovers_after_roof_removed",await wait_state("riding"))
	await tick(.05)
	check("rider_collision_enabled",not world.interactions.bike.rider_collision.disabled)
	var before: Vector3 = world.interactions.bike.position
	var beam_front: float = before.z+1.4
	var high_beam: StaticBody3D = blocker(before+Vector3(0,1.4,1.5),Vector3(3.0,.2,.2))
	await tick(.1)
	await drive([KEY_W],1.2)
	var displacement: float = world.interactions.bike.position.z-before.z
	check("riding_high_beam_blocks_body",displacement>.5 and displacement<1.25,"forward=%.5f"%displacement)
	var head: Vector3 = world.player.avatar.joints["head"]
	check("riding_head_does_not_cross_beam",head.z+.17<beam_front+.02,"head_front=%.4f beam_front=%.4f"%[head.z+.17,beam_front])
	var wheel_angle: float = world.interactions.bike_data["front_wheel"].rotation.x
	await drive([KEY_W],.25)
	check("overhead_collision_stops_wheel",absf(world.interactions.bike_data["front_wheel"].rotation.x-wheel_angle)<.025)
	await capture("interaction-bicycle-overhead-blocked")
	high_beam.queue_free()
	return true

func run() -> void:
	create_timer(90).timeout.connect(func() -> void: quit(2))
	for name: String in ["test_seating","test_bicycle","test_bicycle_turning","test_rider_overhead_clearance","test_mount_path_and_dynamic_dismount","test_vehicle_in_elevator_doorway","test_elevator"]:
		var finished: Variant = await call(name)
		if finished != true:
			check(name+"_completed",false,"runtime error or incomplete test")
	if "--prove-failure" in OS.get_cmdline_user_args():
		check("intentional_runner_failure",false,"negative control only")
	var folder: String = ProjectSettings.globalize_path("res://../output/workbench")
	DirAccess.make_dir_recursive_absolute(folder)
	var label: String = "-failure-proof" if "--prove-failure" in OS.get_cmdline_user_args() else ("-visual" if "--capture-route" in OS.get_cmdline_user_args() else "")
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--case-label="):
			label += "-"+argument.get_slice("=",1)
	var file := FileAccess.open(folder.path_join("interaction-tests-%dhz%s.json"%[Engine.physics_ticks_per_second,label]),FileAccess.WRITE)
	file.store_string(JSON.stringify({"physics_hz":Engine.physics_ticks_per_second,"checks":results,"failed":failures,"arguments":OS.get_cmdline_args(),"note":"Injected physical-key events; test fixtures reset positions and insert blockers. Diagnostic geometry/contact checks are not final art or human play acceptance."},"\t"))
	file.close()
	print("RESULT: %d checks, %d failed"%[results.size(),failures])
	release()
	if is_instance_valid(world):
		world.queue_free()
		await process_frame
	quit(1 if failures>0 else 0)
