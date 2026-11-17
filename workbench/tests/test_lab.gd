extends SceneTree

var world: Node3D
var failures: int = 0
var results: Array[Dictionary] = []
var held: Array[int] = []

func _initialize() -> void:
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--physics-hz="):
			Engine.physics_ticks_per_second = int(argument.get_slice("=",1))
	call_deferred("run")

func key(code: int, pressed: bool) -> void:
	var event := InputEventKey.new()
	event.physical_keycode = code
	event.keycode = code
	event.pressed = pressed
	Input.parse_input_event(event)
	if pressed and not held.has(code):
		held.append(code)
	elif not pressed:
		held.erase(code)

func release() -> void:
	for code: int in held.duplicate():
		key(code,false)

func wait_seconds(seconds: float) -> void:
	var until: int = Engine.get_physics_frames() + roundi(seconds * Engine.physics_ticks_per_second)
	while Engine.get_physics_frames() < until:
		await physics_frame
	await process_frame

func drive(keys: Array[int], seconds: float) -> void:
	for code: int in keys:
		key(code,true)
	await wait_seconds(seconds)
	release()

func setup_at(x: float, z: float, y: float = .12) -> void:
	release()
	world.player.reset_at(world.p(x,z,y+.015))
	await wait_seconds(.1)

func check(label: String, passed: bool, detail: String = "") -> void:
	results.append({"name":label,"passed":passed,"detail":detail})
	if not passed:
		failures += 1
	print(("PASS " if passed else "FAIL ")+label+" "+detail)

func capture(title: String) -> void:
	if not "--capture-route" in OS.get_cmdline_user_args():
		return
	await RenderingServer.frame_post_draw
	var folder: String = ProjectSettings.globalize_path("res://../output/workbench")
	DirAccess.make_dir_recursive_absolute(folder)
	root.get_texture().get_image().save_png(folder.path_join(title+".png"))

func pulse(code: int) -> void:
	key(code,true)
	await wait_seconds(.035)
	key(code,false)
	await wait_seconds(.035)

func run() -> void:
	create_timer(45).timeout.connect(func() -> void: quit(2))
	world = load("res://main.tscn").instantiate()
	root.add_child(world)
	await process_frame
	await wait_seconds(.2)
	check("scene_ready",is_instance_valid(world.player) and world.doors.size()==3)
	await setup_at(8,5.8)
	var before: Vector3 = world.player.position
	await drive([KEY_D],1)
	var distance: float = Vector2(world.player.position.x-before.x,world.player.position.z-before.z).length()
	check("walk_distance",absf(distance-2.4)<.06,"distance=%.4f"%distance)
	before = world.player.position
	await wait_seconds(.2)
	check("release_stops",world.player.position.distance_to(before)<.01)
	await setup_at(8,5.8)
	before = world.player.position
	await drive([KEY_D,KEY_S],.5)
	distance = Vector2(world.player.position.x-before.x,world.player.position.z-before.z).length()
	check("diagonal_normalized",absf(distance-1.2)<.06,"distance=%.4f"%distance)
	await setup_at(8,5.8)
	before = world.player.position
	await drive([KEY_D,KEY_SHIFT],.5)
	distance = world.player.position.x-before.x
	check("run_distance",absf(distance-2.1)<.07,"distance=%.4f"%distance)
	await setup_at(8,5.8)
	before = world.player.position
	await drive([KEY_A,KEY_D],.3)
	check("opposite_input_cancels",absf(world.player.position.x-before.x)<.01)
	await drive([KEY_D],.15)
	before = world.player.position
	await drive([KEY_A],.1)
	check("reverse_without_coasting",world.player.position.x<before.x-.16)
	await setup_at(8,5.8)
	await pulse(KEY_ESCAPE)
	before = world.player.position
	await drive([KEY_D],.3)
	check("ui_captures_movement",world.player.position.distance_to(before)<.01 and not world.player.control_enabled)
	await pulse(KEY_ESCAPE)
	key(KEY_D,true)
	await wait_seconds(.1)
	world.player.notification(NOTIFICATION_APPLICATION_FOCUS_OUT)
	before = world.player.position
	await wait_seconds(.2)
	check("focus_out_stops",world.player.position.distance_to(before)<.01)
	release()
	world.player.notification(NOTIFICATION_APPLICATION_FOCUS_IN)
	await setup_at(5,4.05)
	await drive([KEY_W],1)
	check("station_bench_collision",-world.player.position.z<4.61,"depth=%.3f"%-world.player.position.z)
	check("blocked_state_idle",world.player.motion_state=="idle")
	await setup_at(16.5,2.7,0)
	await drive([KEY_W],1)
	check("road_sidewalk_ramp",-world.player.position.z>4.8 and absf(world.player.position.y-.12)<.03,"pos=%s"%world.player.position)
	await setup_at(16.7,7.7)
	await drive([KEY_W],1)
	check("left_door_closed_blocks",-world.player.position.z<8.8)
	await setup_at(16.7,7.7)
	await drive([KEY_W],.03)
	await pulse(KEY_E)
	await wait_seconds(.8)
	check("left_door_key_opens",world.left_door.opened and world.left_door.fraction>.99)
	await drive([KEY_W],1.82)
	check("left_entry_crossed",-world.player.position.z>11.7 and absf(world.player.position.y-.36)<.04,"pos=%s"%world.player.position)
	await drive([KEY_D],1.67)
	check("right_turn_reaches_lift_corridor",world.player.position.x>20.3,"pos=%s"%world.player.position)
	await capture("lab-p0-left-turn")
	# Lift interaction now targets its real call button rather than toggling from the doorway.
	await drive([KEY_D],.4)
	await drive([KEY_S],.03)
	await pulse(KEY_E)
	await wait_seconds(1.35)
	check("lift_right_hand_door_opens",world.lift_door.opened)
	await drive([KEY_A],.4)
	await drive([KEY_S],.7)
	check("walk_into_lift_cabin",-world.player.position.z<11.0 and -world.player.position.z>9.5,"pos=%s"%world.player.position)
	await capture("lab-p0-lift-cabin")
	await setup_at(16.7,9.8,.36)
	var response: String = world.left_door.request_toggle(world.player.position)
	check("hinge_sweep_prevents_close",world.left_door.opened and response.contains("扫掠"))
	await setup_at(22.6,12,.36)
	await drive([KEY_D],1.3)
	check("wings_do_not_connect",world.player.position.x<23.69,"x=%.3f"%world.player.position.x)
	await setup_at(26.9,7.7)
	await drive([KEY_W],.03)
	await pulse(KEY_E)
	await wait_seconds(.8)
	check("right_door_key_opens",world.right_door.opened)
	await drive([KEY_W],3.35)
	check("stairs_rise",absf(world.player.position.y-1.96)<.04 and -world.player.position.z>15.1,"pos=%s"%world.player.position)
	await capture("lab-p0-stair-landing")
	await drive([KEY_S],3.35)
	check("stairs_descend",world.player.position.y<.2 and -world.player.position.z<8.2,"pos=%s"%world.player.position)
	await setup_at(25.3,13,.36)
	await drive([KEY_D],1)
	check("stairs_side_is_blocked",world.player.position.x<25.7)
	if "--prove-failure" in OS.get_cmdline_user_args():
		check("intentional_runner_failure",false,"exit-code proof only")
	var output: String = ProjectSettings.globalize_path("res://../output/workbench")
	DirAccess.make_dir_recursive_absolute(output)
	var render_rate: int = int(ProjectSettings.get_setting("application/run/max_fps",0))
	var suffix: String = "-failure-proof" if "--prove-failure" in OS.get_cmdline_user_args() else ("-visual" if "--capture-route" in OS.get_cmdline_user_args() else "")
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--case-label="):
			suffix += "-"+argument.get_slice("=",1)
	# CLI fixed-fps is recorded separately by the verification log; never infer GPU performance.
	var file := FileAccess.open(output.path_join("tests-%dhz%s.json"%[Engine.physics_ticks_per_second,suffix]),FileAccess.WRITE)
	file.store_string(JSON.stringify({"physics_hz":Engine.physics_ticks_per_second,"arguments":OS.get_cmdline_args(),"user_arguments":OS.get_cmdline_user_args(),"project_render_cap":render_rate,"checks":results,"failed":failures,"method":"Injected InputEventKey + Godot physics; not human playtesting or visual animation acceptance"},"\t"))
	file.close()
	print("RESULT: %d checks, %d failed"%[results.size(),failures])
	release()
	world.queue_free()
	await process_frame
	quit(1 if failures>0 else 0)
