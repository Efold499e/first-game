extends SceneTree
## Zero-generation-cost structural references. Never a final character/style master.
## Run in a graphical renderer; test-only setup uses explicit position fixtures and E.

const CLASSIFICATION: String = "diagnostic_geometry_not_final_character_or_art"
const EXPORT_VERSION: String = "lab-reference-v1"
const FRAME_SIZE := Vector2i(960,600)
var world: Node3D
var folder: String
var normal_camera_transform: Transform3D
var normal_camera_size: float
var checks: Array[Dictionary] = []
var shots: Array[Dictionary] = []
var geometry: Dictionary = {}
var failed: int = 0

func _initialize() -> void:
	call_deferred("run")

func check(label: String, passed: bool, detail: String = "") -> void:
	checks.append({"name":label,"passed":passed,"detail":detail})
	if not passed:
		failed += 1
	print(("PASS " if passed else "FAIL ")+label+" "+detail)

func tick(seconds: float) -> void:
	var stop: int = Engine.get_physics_frames()+maxi(1,roundi(seconds*Engine.physics_ticks_per_second))
	while Engine.get_physics_frames()<stop:
		await physics_frame
	await process_frame

func key(code: int, pressed: bool) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.physical_keycode = code
	event.pressed = pressed
	Input.parse_input_event(event)

func pulse_interact() -> void:
	key(KEY_E,true)
	await tick(.035)
	key(KEY_E,false)

func hide_text(node: Node) -> void:
	if node is Control:
		node.visible = false
	if node is Label3D:
		node.visible = false
	for child: Node in node.get_children():
		hide_text(child)

func fresh_world() -> void:
	key(KEY_E,false)
	if is_instance_valid(world):
		world.queue_free()
		await process_frame
	world = load("res://main.tscn").instantiate()
	root.add_child(world)
	# Export setup is explicit and independent of native-window focus timing.
	world.player.input_suspended = false
	world.player.control_enabled = true
	hide_text(world)
	await tick(.25)
	if normal_camera_size==0:
		normal_camera_transform = world.camera.global_transform
		normal_camera_size = world.camera.size

func inspection_camera(focus: Vector3, size: float, yaw_degrees: float = 0.0) -> void:
	# A separately versioned oblique inspection exposes contact geometry and bike wheels.
	# Keep the ordinary layout camera untouched; these are not sprite-sheet frames.
	world.camera.size = size
	var basis: Basis = normal_camera_transform.basis.rotated(Vector3.UP,deg_to_rad(yaw_degrees))
	world.camera.global_transform = Transform3D(basis,focus+basis.z*14.0)
	world.camera.reset_physics_interpolation()

func wait_state(expected: String, seconds: float = 3.0) -> bool:
	var stop: int = Engine.get_physics_frames()+roundi(seconds*Engine.physics_ticks_per_second)
	while world.interactions.state!=expected and Engine.get_physics_frames()<stop:
		await physics_frame
	await tick(.06)
	return world.interactions.state==expected

func vector(v: Vector3) -> Array[float]:
	return [v.x,v.y,v.z]

func point_record(point: Vector3) -> Dictionary:
	var pixel: Vector2 = world.camera.unproject_position(point)
	return {"world":vector(point),"pixel":[pixel.x,pixel.y],"in_front_of_camera":not world.camera.is_position_behind(point)}

func transform_record(value: Transform3D) -> Dictionary:
	return {"origin":vector(value.origin),"basis_columns":[vector(value.basis.x),vector(value.basis.y),vector(value.basis.z)]}

func camera_record(profile: String, focus: Vector3) -> Dictionary:
	var cam: Camera3D = world.camera
	var projection: Projection = cam.get_camera_projection()
	var origin_px: Vector2 = cam.unproject_position(focus)
	var units: Dictionary = {}
	for axis: String in ["x","y","z"]:
		var direction: Vector3 = Vector3.RIGHT if axis=="x" else (Vector3.UP if axis=="y" else Vector3.BACK)
		var delta: Vector2 = cam.unproject_position(focus+direction)-origin_px
		units[axis] = [delta.x,delta.y]
	return {
		"profile_id":profile,"projection":"orthographic","projection_enum":cam.projection,
		"keep_aspect_enum":cam.keep_aspect,"size_world_units":cam.size,
		"transform":transform_record(cam.global_transform),"rotation_radians":vector(cam.global_rotation),
		"near":cam.near,"far":cam.far,"focus_world":vector(focus),
		"viewport_pixels":[FRAME_SIZE.x,FRAME_SIZE.y],"projected_world_unit_vectors_px":units,
		"projection_matrix_columns":[[projection.x.x,projection.x.y,projection.x.z,projection.x.w],[projection.y.x,projection.y.y,projection.y.z,projection.y.w],[projection.z.x,projection.z.y,projection.z.z,projection.z.w],[projection.w.x,projection.w.y,projection.w.z,projection.w.w]],
		"compatibility_note":"Only main-normal-v1 matches the ordinary layout camera. Inspection profiles have independent recorded orientations and orthographic sizes; do not compare raw pixel dimensions across profiles."
	}

func anchors_record(data: Dictionary) -> Dictionary:
	var result: Dictionary = {}
	var prop: Node3D = data["root"]
	for title: String in data["anchors"]:
		var anchor: Marker3D = data["anchors"][title]
		var record: Dictionary = point_record(anchor.global_position)
		record["local_to_prop_root"] = vector(prop.to_local(anchor.global_position))
		record["node_path"] = str(anchor.get_path())
		result[title] = record
	return result

func props_record() -> Dictionary:
	var bench: Dictionary = world.interactions.bench_data
	var bike: Dictionary = world.interactions.bike_data
	var door_records: Dictionary = {}
	for door: Node3D in world.doors:
		var panels: Array[Dictionary] = []
		for body: AnimatableBody3D in door.panels:
			var shape: BoxShape3D = body.get_child(0).shape
			panels.append({"transform":transform_record(body.global_transform),"collision_size":vector(shape.size)})
		door_records[door.name] = {"classification":CLASSIFICATION,"transform":transform_record(door.global_transform),"mechanism":"sliding_pair" if door.sliding else "hinged_leaf","opening_width":door.width,"panel_height":2.15,"panel_thickness":.10,"fraction_open":door.fraction,"interaction_anchor":point_record(door.interaction_point),"panels":panels}
	return {
		"bench":{"classification":CLASSIFICATION,"transform":transform_record(bench["root"].global_transform),"dimensions":vector(bench["dimensions"]),"metadata":json_value(bench["metadata"]),"anchors":anchors_record(bench)},
		"bicycle":{"classification":CLASSIFICATION,"transform":transform_record(bike["root"].global_transform),"dimensions":vector(bike["dimensions"]),"collision_size":vector(bike["collision_size"]),"collision_offset":vector(bike["collision_offset"]),"metadata":json_value(bike["metadata"]),"anchors":anchors_record(bike)},
		"doors":door_records,"lift_button":point_record(world.interactions.lift_button.global_position)
	}

func json_value(value: Variant) -> Variant:
	if value is Vector3:
		return vector(value)
	if value is Dictionary:
		var result: Dictionary = {}
		for key_name: Variant in value:
			result[str(key_name)] = json_value(value[key_name])
		return result
	if value is Array:
		var result: Array = []
		for item: Variant in value:
			result.append(json_value(item))
		return result
	return value

func take_shot(title: String, profile: String, focus: Vector3, actor_included: bool) -> void:
	world.process_mode = Node.PROCESS_MODE_DISABLED
	world.reset_physics_interpolation()
	hide_text(world)
	await process_frame
	await RenderingServer.frame_post_draw
	var image: Image = root.get_texture().get_image()
	var filename: String = title+".png"
	var error: Error = image.save_png(folder.path_join(filename))
	check(title+"_saved",error==OK)
	check(title+"_pixel_dimensions",image.get_size()==FRAME_SIZE,str(image.get_size()))
	var sampled: Dictionary = {}
	for y: int in range(10):
		for x: int in range(16):
			var color: Color = image.get_pixel(mini(image.get_width()-1,30+x*58),mini(image.get_height()-1,25+y*56))
			sampled[color.to_html(false)] = true
	check(title+"_nonblank",sampled.size()>8,"sample_colors=%d"%sampled.size())
	var joints: Dictionary = {}
	if actor_included:
		for name: String in world.player.avatar.joints:
			joints[name] = point_record(world.player.avatar.joints[name])
	shots.append({"file":filename,"sha256":FileAccess.get_sha256(folder.path_join(filename)),"classification":CLASSIFICATION,"camera":camera_record(profile,focus),"interaction_state":world.interactions.state,"phase":world.interactions.state_progress,"actor_included":actor_included,"actor_reference_status":"diagnostic_articulated_stick_figure_not_approved_character_master","source_geometry":props_record(),"observed_diagnostic_joints":joints,"setup":"Explicit test-only scene/position setup; interaction pose reached by injected E, not a claim of human playtesting."})

func run() -> void:
	if DisplayServer.get_name()=="headless":
		push_error("Asset reference PNG export requires a graphical renderer. Use --windowed --resolution 960x600 --position 20,40.")
		quit(2)
		return
	create_timer(35).timeout.connect(func() -> void: quit(2))
	root.content_scale_size = FRAME_SIZE
	folder = ProjectSettings.globalize_path("res://../output/asset-production/reference")
	DirAccess.make_dir_recursive_absolute(folder)
	await fresh_world()
	world.player.avatar.visible = false
	geometry = props_record()
	await take_shot("exterior-normal","main-normal-v1",world.p(15.5,9,0),false)
	await fresh_world()
	world.select_sample("bench")
	world.player.input_suspended = false
	await tick(.15)
	inspection_camera(world.p(5,5,.85),5.4,35.0)
	await pulse_interact()
	check("bench_reached_seated",await wait_state("seated"))
	await take_shot("bench-seated-inspection","inspection-oblique-bench-v1",world.p(5,5,.85),true)
	await fresh_world()
	world.select_sample("bike")
	world.player.input_suspended = false
	await tick(.15)
	inspection_camera(world.interactions.bike.position+Vector3.UP*.85,4.5,60.0)
	await pulse_interact()
	check("bike_reached_riding",await wait_state("riding"))
	await take_shot("bike-mounted-inspection","inspection-oblique-bike-v1",world.interactions.bike.position+Vector3.UP*.85,true)
	await fresh_world()
	world.select_sample("lift")
	world.player.input_suspended = false
	await tick(.15)
	inspection_camera(world.p(20.9,11.25,1.0),4.6,35.0)
	await pulse_interact()
	var deadline: int = Engine.get_physics_frames()+roundi(3*Engine.physics_ticks_per_second)
	while Engine.get_physics_frames()<deadline:
		if world.interactions.state=="button_press" and world.interactions.aligned and world.interactions.state_elapsed>=.29:
			break
		await physics_frame
	check("lift_button_contact_phase",world.interactions.state=="button_press" and world.interactions.state_elapsed>=.29 and world.interactions.state_elapsed<.34)
	await take_shot("lift-button-inspection","inspection-oblique-lift-v1",world.p(20.9,11.25,1.0),true)
	var sources: Dictionary = {}
	for path: String in ["res://main.tscn","res://scripts/lab_sample.gd","res://scripts/prop_layout.gd","res://scripts/interaction_controller.gd","res://scripts/interaction_actor.gd","res://tests/export_asset_reference.gd"]:
		sources[path] = FileAccess.get_sha256(path)
	var manifest := FileAccess.open(folder.path_join("scene_geometry.json"),FileAccess.WRITE)
	manifest.store_string(JSON.stringify({"schema_version":1,"exporter_version":EXPORT_VERSION,"classification":CLASSIFICATION,"engine":Engine.get_version_info()["string"],"coordinate_system":{"x":"right","y":"up","z":"toward_road","site_depth":"-world_z","unit":"shared_scene_unit_not_claimed_real_survey_meter"},"render":{"pixels":[FRAME_SIZE.x,FRAME_SIZE.y],"hud_hidden":true,"scene_labels_hidden":true,"background":"opaque_current_diagnostic_scene"},"normal_camera":{"profile_id":"main-normal-v1","transform":transform_record(normal_camera_transform),"orthographic_size":normal_camera_size},"scene_geometry":geometry,"shots":shots,"source_sha256":sources,"limitations":["All geometry, colors and articulated actor are diagnostic placeholders, not final character, proportions, costume or painted art.","Do not treat the stick figure as an approved character master.","Different camera profiles use different orthographic sizes; use world coordinates and the per-shot camera projection to compare dimensions.","These PNGs are clean rendered structural references, not transparent sprites, depth maps, semantic masks or finished animation.","The normal exterior keeps current cutaway/simplified building geometry; it is not a surveyed real building.","This export does not call image generation or consume generation credits."]},"\t"))
	manifest.close()
	check("scene_geometry_json_decodes",JSON.parse_string(FileAccess.get_file_as_string(folder.path_join("scene_geometry.json"))) is Dictionary)
	check("four_reference_images",shots.size()==4)
	var report := FileAccess.open(folder.path_join("export_checks.json"),FileAccess.WRITE)
	report.store_string(JSON.stringify({"classification":CLASSIFICATION,"checks":checks,"failed":failed,"scope":"Render export structure and reached diagnostic poses only; not final character/style/animation acceptance."},"\t"))
	report.close()
	print("REFERENCE EXPORT: %d checks, %d failed; %s"%[checks.size(),failed,folder])
	key(KEY_E,false)
	world.queue_free()
	await process_frame
	quit(1 if failed>0 else 0)
