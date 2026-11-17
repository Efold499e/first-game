extends Node3D

const PlayerScript = preload("res://scripts/player.gd")
const DoorScript = preload("res://scripts/sample_door.gd")
const SIDEWALK: float = 0.12
const INTERIOR: float = 0.36
var player: CharacterBody3D
var camera: Camera3D
var left_door: Node3D
var right_door: Node3D
var lift_door: Node3D
var doors: Array[Node3D] = []
var front_meshes: Array[MeshInstance3D] = []
var status: Label
var prompt: Label
var menu: PanelContainer
var message: String = "从左侧公交站沿人行道走向实验楼"
var message_left: float = 7.0
var materials: Dictionary[String, StandardMaterial3D] = {}
var capture_frames: int = 0
var chinese_font: SystemFont

func p(x: float, depth: float, height: float = 0.0) -> Vector3:
	return Vector3(x, height, -depth)

func _ready() -> void:
	chinese_font = SystemFont.new()
	chinese_font.font_names = PackedStringArray(["Microsoft YaHei", "Noto Sans CJK SC"])
	_setup_inputs()
	_setup_camera()
	_build_outside()
	_build_building()
	player = PlayerScript.new()
	player.name = "Player"
	player.camera = camera
	add_child(player)
	player.reset_at(p(7.5, 5.7, SIDEWALK + 0.03))
	_build_ui()

func _setup_inputs() -> void:
	var bindings: Dictionary = {"move_left":[KEY_A, KEY_LEFT], "move_right":[KEY_D, KEY_RIGHT], "move_up":[KEY_W, KEY_UP], "move_down":[KEY_S, KEY_DOWN], "run":[KEY_SHIFT], "interact":[KEY_E], "reset":[KEY_F5], "menu":[KEY_ESCAPE], "colliders":[KEY_F1]}
	for action: String in bindings:
		InputMap.add_action(action)
		for key: int in bindings[action]:
			var event := InputEventKey.new()
			event.physical_keycode = key
			InputMap.action_add_event(action, event)

func material(code: String) -> StandardMaterial3D:
	if not materials.has(code):
		var result := StandardMaterial3D.new()
		result.albedo_color = Color(code)
		result.roughness = 1.0
		materials[code] = result
	return materials[code]

func block(title: String, at: Vector3, size: Vector3, code: String, solid: bool = true) -> MeshInstance3D:
	var visual := MeshInstance3D.new()
	visual.name = title
	var mesh := BoxMesh.new()
	mesh.size = size
	visual.mesh = mesh
	visual.material_override = material(code)
	visual.position = at
	add_child(visual)
	if solid:
		var body := StaticBody3D.new()
		body.name = title + "Collision"
		body.position = at
		var shape := BoxShape3D.new()
		shape.size = size
		var collision := CollisionShape3D.new()
		collision.shape = shape
		body.add_child(collision)
		add_child(body)
	return visual

func floor_box(title: String, x: float, z: float, w: float, d: float, top: float, code: String) -> void:
	block(title, p(x + w / 2.0, z + d / 2.0, top - 0.10), Vector3(w, 0.20, d), code)

func wall(title: String, x: float, z: float, w: float, d: float, h: float = 2.4, front: bool = false) -> void:
	var visual: MeshInstance3D = block(title, p(x + w / 2.0, z + d / 2.0, INTERIOR + h / 2.0), Vector3(w, h, d), "b4b8b2")
	if front:
		front_meshes.append(visual)

func ramp(title: String, x: float, z: float, w: float, d: float, base: float, rise: float, steps: int) -> void:
	# A convex wedge is the physics surface; visible stair treads have no colliders.
	var body := StaticBody3D.new()
	body.name = title + "RampCollision"
	var shape := ConvexPolygonShape3D.new()
	shape.points = PackedVector3Array([p(x,z,base-.15),p(x+w,z,base-.15),p(x,z+d,base-.15),p(x+w,z+d,base-.15),p(x,z,base),p(x+w,z,base),p(x,z+d,base+rise),p(x+w,z+d,base+rise)])
	var collider := CollisionShape3D.new()
	collider.shape = shape
	body.add_child(collider)
	add_child(body)
	for index: int in range(steps):
		var height: float = rise * (index + 1.0) / steps
		block(title + "Tread", p(x+w/2.0,z+d*(index+.5)/steps,base+height/2.0),Vector3(w,height,d/steps),"c7c2b1",false)

func text_label(words: String, x: float, z: float, height: float = 0.03) -> void:
	var label := Label3D.new()
	label.text = words
	label.font = chinese_font
	label.font_size = 60
	label.pixel_size = 0.007
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.no_depth_test = false
	label.modulate = Color("e8ece7")
	label.outline_size = 4
	label.position = p(x,z,height)
	add_child(label)

func _setup_camera() -> void:
	camera = Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = 23.0
	camera.position = p(15.5, -19.0, 23.0)
	add_child(camera)
	camera.look_at(p(15.5,9.0,0.0))
	camera.current = true
	var environment_node := WorldEnvironment.new()
	var environment := Environment.new()
	environment.background_mode = Environment.BG_COLOR
	environment.background_color = Color("303a40")
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color("e2e5e2")
	environment.ambient_light_energy = 0.40
	environment_node.environment = environment
	add_child(environment_node)
	var light := DirectionalLight3D.new()
	light.rotation_degrees = Vector3(-58,-26,0)
	light.light_energy = 0.6
	light.shadow_enabled = true
	add_child(light)

func _build_outside() -> void:
	floor_box("Road",0,0,31,3.5,0,"555f65")
	floor_box("Sidewalk",0,3.5,31,5.5,SIDEWALK,"999d94")
	# A curb with one broad crossing; no bus traffic or boarding system in P0.
	block("CurbLeft",p(7.5,3.5,0.06),Vector3(15,.16,.18),"c6c5b9")
	block("CurbRight",p(24.6,3.5,.06),Vector3(12.8,.16,.18),"c6c5b9")
	ramp("CurbRamp",15,3.1,3.2,.4,0,.12,1)
	for index: int in range(12):
		block("RoadMark",p(1.4+index*2.5,1.7,.012),Vector3(1.3,.012,.05),"c9c7ae",false)
	# Station posts, canopy and bench are distinct collision/occlusion objects.
	block("StationBench",p(5,5.1,.45),Vector3(3.4,.55,.55),"8a9a92")
	for x: float in [2.5,7.7]:
		block("StationPost",p(x,4.85,1.45),Vector3(.12,2.65,.12),"7c908e")
	block("StationCanopy",p(5.1,4.85,2.85),Vector3(5.7,.16,1.8),"8d9f95",false)
	block("StationSign",p(1.6,4.8,1.2),Vector3(.14,2.2,.14),"b7bcb6")
	block("StationBoard",p(1.6,4.8,2.1),Vector3(.7,.8,.13),"849a9b")
	text_label("公交站",4.8,5.2,3.2)
	# Diagnostic bicycle proxies; final bicycles require their own painted models.
	for index: int in range(4):
		var x: float = 10.8 + index * .8
		block("BicycleRack",p(x,7.1,.45),Vector3(.06,.65,1.25),"7e8f91")
		block("BicycleProxy",p(x+.20,7.1,.58),Vector3(.30,.75,1.45),"82919b")
	text_label("自行车停放点",12.1,7.2,1.8)
	block("FlowerBed",p(23.1,7.1,.35),Vector3(3.0,.46,1.4),"a59a84")
	block("PlantMass",p(23.1,7.1,.80),Vector3(2.75,.48,1.15),"81947d",false)
	text_label("小花坛",23.1,7.1,1.5)
	text_label("公交车道",9.0,1.5,.22)
	text_label("人行道",8.3,6.0,.20)
	# Visible sample edges, not an invisible blocker across the middle of the road.
	block("WestEdge",p(-.15,9,.3),Vector3(.3,.8,18),"747f7d")
	block("EastEdge",p(31.15,9,.3),Vector3(.3,.8,18),"747f7d")
	block("SouthEdge",p(15.5,-.15,.25),Vector3(31,.8,.3),"747f7d")
	block("NorthEdge",p(15.5,18.2,.25),Vector3(31,.8,.3),"747f7d")

func _make_door(title: String, x: float, z: float, width: float, slide: bool = false) -> Node3D:
	var door: Node3D = DoorScript.new()
	door.name = title
	door.title = title
	door.width = width
	door.sliding = slide
	door.position = p(x,z,INTERIOR)
	door.interaction_point = p(x if slide else x+width/2.0,z,INTERIOR)
	add_child(door)
	doors.append(door)
	return door

func _build_building() -> void:
	floor_box("LeftHallFloor",12,9,12,8,INTERIOR,"bbbdb2")
	floor_box("StairHallFloor",24,9,5,8,INTERIOR,"aaaFA7")
	wall("WestWall",12,9,.18,8)
	wall("EastWall",28.82,9,.18,8)
	wall("BackWall",12,16.82,17,.18,1.0)
	wall("SeparationWall",23.9,9,.2,8,1.25)
	wall("FrontLeft",12,8.95,3.8,.18,2.4,true)
	wall("FrontMiddle",17.6,8.95,8.4,.18,2.4,true)
	wall("FrontRight",27.8,8.95,1.2,.18,2.4,true)
	# The unmodelled rear part of the west wing is physically closed.
	wall("HallNorthLimit",12.18,13.2,11.72,.18,1.3)
	wall("LiftLeft",19.35,9.13,.15,2.1,1.3)
	wall("LiftRight",21.9,9.13,.15,2.1,1.3)
	wall("LiftFrontLeft",19.35,11.1,.55,.15,1.3)
	wall("LiftFrontRight",21.5,11.1,.55,.15,1.3)
	left_door = _make_door("左入口门",15.8,9,1.8)
	right_door = _make_door("右入口门",26,9,1.8)
	lift_door = _make_door("电梯门",20.7,11.2,1.6,true)
	ramp("LeftEntrySteps",15.8,8.2,1.8,.8,SIDEWALK,.24,2)
	ramp("RightEntrySteps",26,8.2,1.8,.8,SIDEWALK,.24,2)
	# Side guards prevent approaching the raised doorway from arbitrary platform edges.
	for x: float in [15.65,17.75,25.85,27.95]:
		block("EntrySideGuard",p(x,8.6,.40),Vector3(.12,.55,.8),"aeb1a6")
	ramp("StairFlight",26,11,1.8,4,INTERIOR,1.6,10)
	floor_box("StairLanding",26,15,1.8,1.2,INTERIOR+1.6,"c7c2b1")
	for x: float in [25.85,27.95]:
		block("StairSide",p(x,13.6,1.7),Vector3(.12,2.7,5.2),"8d9b96")
	block("LandingEnd",p(26.9,16.25,2.25),Vector3(2.2,.7,.13),"8d9b96")
	text_label("实验楼 · 一层",19,16.8,3.0)
	text_label("左门",16.7,8.9,2.9)
	text_label("右门",26.9,8.9,2.9)
	text_label("电梯",20.7,10.1,2.3)
	text_label("楼梯",26.9,13,3.4)
	text_label("两个入口内部不连通",19,13.3,1.9)

func _build_ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var column := VBoxContainer.new()
	var theme := Theme.new()
	theme.default_font = chinese_font
	theme.default_font_size = 17
	column.theme = theme
	column.position = Vector2(18,14)
	layer.add_child(column)
	var title := Label.new()
	title.text = "实验楼一层 · P0 空间与控制试验（几何占位，非正式美术）"
	title.add_theme_font_size_override("font_size",20)
	column.add_child(title)
	var controls := Label.new()
	controls.text = "WASD / 方向键移动 · Shift 跑 · E 开关门 · F5 回起点 · Esc 暂停 · F1 碰撞"
	column.add_child(controls)
	status = Label.new()
	column.add_child(status)
	prompt = Label.new()
	column.add_child(prompt)
	menu = PanelContainer.new()
	menu.theme = theme
	menu.position = Vector2(330,300)
	menu.visible = false
	var explanation := Label.new()
	explanation.text = "  已暂停移动输入  \n  Esc 返回试验  \n  电梯仅开门与进出；楼梯只到首个平台  "
	menu.add_child(explanation)
	layer.add_child(menu)

func nearest_door() -> Node3D:
	var chosen: Node3D = null
	var best: float = 1.9
	for door: Node3D in doors:
		var offset: Vector3 = door.interaction_point - player.global_position
		var horizontal := Vector2(offset.x,offset.z)
		var distance: float = horizontal.length()
		if distance < best and (distance < .55 or player.facing.dot(horizontal.normalized()) > .15):
			# Interaction must not work through the wall or around the closed rear of the lift.
			var query := PhysicsRayQueryParameters3D.create(player.global_position+Vector3.UP*.9,door.interaction_point+Vector3.UP*.9)
			query.exclude = [player.get_rid()]
			var hit: Dictionary = get_world_3d().direct_space_state.intersect_ray(query)
			if not hit.is_empty() and not door.is_ancestor_of(hit["collider"]):
				continue
			chosen = door
			best = distance
	return chosen

func _physics_process(delta: float) -> void:
	if not is_instance_valid(player):
		return
	if Input.is_action_just_pressed("menu"):
		menu.visible = not menu.visible
		player.control_enabled = not menu.visible
	if Input.is_action_just_pressed("reset"):
		player.reset_at(p(7.5,5.7,SIDEWALK+.03))
	if Input.is_action_just_pressed("colliders"):
		get_tree().debug_collisions_hint = not get_tree().debug_collisions_hint
	var door: Node3D = nearest_door() if player.control_enabled else null
	if door and Input.is_action_just_pressed("interact"):
		message = door.request_toggle(player.global_position)
		message_left = 3.0
	message_left = maxf(0,message_left-delta)
	var inside: bool = player.position.x > 12 and player.position.x < 29 and -player.position.z > 9.2
	for visual: MeshInstance3D in front_meshes:
		visual.visible = not inside
	# The lift's near-side panels can otherwise conceal the actor in the corridor.
	lift_door.set_visual_fade(player.position.x>19.3 and player.position.x<22.1 and -player.position.z>11.3)
	status.text = "位置 %.2f, %.2f · 脚点高 %.2f · 实速 %.2f · %s" % [player.position.x,-player.position.z,player.position.y,player.actual_speed,player.motion_state]
	prompt.text = ("E · " + door.title) if door else (message if message_left > 0 else "左门 → 向里走 → 右转 → 右手侧电梯；右门 → 楼梯")
	if player.position.y < -3:
		player.reset_at(p(7.5,5.7,SIDEWALK+.03))

func _process(_delta: float) -> void:
	# Reproducible visual evidence only: no scene teleport or input is hidden in capture mode.
	if "--capture" in OS.get_cmdline_user_args():
		capture_frames += 1
		if capture_frames == 8:
			await RenderingServer.frame_post_draw
			var output: String = ProjectSettings.globalize_path("res://../output/workbench")
			DirAccess.make_dir_recursive_absolute(output)
			get_viewport().get_texture().get_image().save_png(output.path_join("lab-p0-overview.png"))
			get_tree().quit()
