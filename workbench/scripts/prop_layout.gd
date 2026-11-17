extends RefCounted
## Diagnostic prop geometry and shared contact markers for the P0 interaction samples.
## These meshes establish dimensions and clearance; they are not final painted assets.

const BENCH_SEAT_HEIGHT: float = 0.50
const BICYCLE_WHEEL_RADIUS: float = 0.30

func _material(color: String) -> StandardMaterial3D:
	var result := StandardMaterial3D.new()
	result.albedo_color = Color(color)
	result.roughness = 1.0
	return result

func _marker(parent: Node3D, title: String, at: Vector3) -> Marker3D:
	var marker := Marker3D.new()
	marker.name = title
	marker.position = at
	parent.add_child(marker)
	return marker

func _box(parent: Node3D, title: String, at: Vector3, size: Vector3, color: String, body: StaticBody3D = null) -> MeshInstance3D:
	var visual := MeshInstance3D.new()
	visual.name = title
	var mesh := BoxMesh.new()
	mesh.size = size
	visual.mesh = mesh
	visual.material_override = _material(color)
	visual.position = at
	parent.add_child(visual)
	if body:
		var shape := BoxShape3D.new()
		shape.size = size
		var collision := CollisionShape3D.new()
		collision.shape = shape
		collision.position = at
		body.add_child(collision)
	return visual

func _bar(parent: Node3D, title: String, a: Vector3, b: Vector3, radius: float, color: String) -> MeshInstance3D:
	var visual := MeshInstance3D.new()
	visual.name = title
	var mesh := CylinderMesh.new()
	mesh.top_radius = radius
	mesh.bottom_radius = radius
	mesh.height = a.distance_to(b)
	mesh.radial_segments = 12
	visual.mesh = mesh
	visual.material_override = _material(color)
	visual.position = (a+b)*0.5
	visual.quaternion = Quaternion(Vector3.UP,(b-a).normalized())
	parent.add_child(visual)
	return visual

func build_bench(parent: Node3D, origin: Vector3) -> Dictionary:
	var root := Node3D.new()
	root.name = "InteractiveBench"
	root.position = origin
	parent.add_child(root)
	var body := StaticBody3D.new()
	body.name = "BenchCollision"
	root.add_child(body)
	_box(root,"SeatDeck",Vector3(0,.44,0),Vector3(3.4,.12,.55),"8a9a92",body)
	_box(root,"BackRest",Vector3(0,.81,-.26),Vector3(3.4,.56,.10),"91a098",body)
	for x: float in [-1.30,1.30]:
		for z: float in [-.18,.18]:
			_box(root,"BenchLeg",Vector3(x,.20,z),Vector3(.10,.40,.10),"768781",body)
	# The seat faces local/world +Z, toward the road in the current site layout.
	# The pelvis sits slightly above the deck; feet rest forward, on the sidewalk.
	var anchors: Dictionary[String, Marker3D] = {
		"seat":_marker(root,"SeatPelvis",Vector3(0,.59,0)),
		"seat_surface":_marker(root,"SeatSurface",Vector3(0,BENCH_SEAT_HEIGHT,0)),
		"foot_left":_marker(root,"SeatedFootLeft",Vector3(-.14,.025,.45)),
		"foot_right":_marker(root,"SeatedFootRight",Vector3(.14,.025,.45)),
		"approach":_marker(root,"SeatApproach",Vector3(0,.015,.96)),
		"stand_exit":_marker(root,"StandExit",Vector3(0,.015,.96)),
		"stand_exit_left":_marker(root,"StandExitLeft",Vector3(-.85,.015,.96)),
		"stand_exit_right":_marker(root,"StandExitRight",Vector3(.85,.015,.96))
	}
	anchors["pelvis"] = anchors["seat"]
	return {"kind":"bench","root":root,"anchors":anchors,"collision_body":body,"facing":Vector3.BACK,"dimensions":Vector3(3.4,1.09,.585),"seat_height":BENCH_SEAT_HEIGHT,"metadata":{"purpose":"diagnostic_geometry_not_final_art","origin":"sidewalk_contact_point","forward_axis":"+Z","world_units_per_character_height":1.6,"seat_surface_above_origin":BENCH_SEAT_HEIGHT,"pelvis_above_seat_surface":.09,"bounds_min":Vector3(-1.7,0,-.31),"bounds_max":Vector3(1.7,1.09,.275)}}

func _wheel(parent: Node3D, title: String, at: Vector3) -> Node3D:
	var wheel := Node3D.new()
	wheel.name = title
	wheel.position = at
	parent.add_child(wheel)
	var tire := MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = BICYCLE_WHEEL_RADIUS-.045
	torus.outer_radius = BICYCLE_WHEEL_RADIUS
	torus.rings = 32
	torus.ring_segments = 8
	tire.mesh = torus
	tire.rotation.z = PI/2.0
	tire.material_override = _material("52615f")
	wheel.add_child(tire)
	for index: int in range(4):
		var angle: float = index*PI/4.0
		var offset := Vector3(0,cos(angle),sin(angle))*(BICYCLE_WHEEL_RADIUS-.035)
		_bar(wheel,"Spoke",-offset,offset,.009,"b3bdb7")
	_bar(wheel,"Axle",Vector3(-.12,0,0),Vector3(.12,0,0),.03,"8e9c98")
	return wheel

func build_bicycle(parent: Node3D, origin: Vector3) -> Dictionary:
	var root := Node3D.new()
	root.name = "RideableBicycle"
	root.position = origin
	parent.add_child(root)
	# Bike forward is +Z; origin is the wheel contact plane, not a wheel center.
	# Physical ownership belongs to the caller's single CharacterBody3D.
	var rear := Vector3(0,BICYCLE_WHEEL_RADIUS,-.65)
	var front := Vector3(0,BICYCLE_WHEEL_RADIUS,.65)
	var crank_at := Vector3(0,.43,-.02)
	var saddle_post := Vector3(0,.86,-.20)
	var head_bottom := Vector3(0,.67,.51)
	var head_top := Vector3(0,.98,.61)
	var rear_wheel: Node3D = _wheel(root,"RearWheel",rear)
	var front_wheel: Node3D = _wheel(root,"FrontWheel",front)
	for pair: Array in [[rear,crank_at],[crank_at,saddle_post],[saddle_post,rear],[saddle_post,head_top],[head_bottom,crank_at],[head_bottom,head_top],[head_bottom,front]]:
		_bar(root,"FrameTube",pair[0],pair[1],.035,"7e9b9c")
	_box(root,"Saddle",Vector3(0,.92,-.20),Vector3(.29,.09,.36),"5e726f")
	var steering := Node3D.new()
	steering.name = "Handlebar"
	steering.position = Vector3(0,1.06,.65)
	root.add_child(steering)
	_bar(root,"HandleStem",head_top,steering.position,.03,"7e9b9c")
	_bar(steering,"HandlebarCross",Vector3(-.27,0,0),Vector3(.27,0,0),.026,"596f6d")
	var crank := Node3D.new()
	crank.name = "Crank"
	crank.position = crank_at
	root.add_child(crank)
	_bar(crank,"LeftCrankArm",Vector3(-.12,0,0),Vector3(-.12,-.16,0),.018,"9aa8a1")
	_bar(crank,"RightCrankArm",Vector3(.12,0,0),Vector3(.12,.16,0),.018,"9aa8a1")
	_box(crank,"LeftPedal",Vector3(-.20,-.16,0),Vector3(.18,.045,.10),"657875")
	_box(crank,"RightPedal",Vector3(.20,.16,0),Vector3(.18,.045,.10),"657875")
	var anchors: Dictionary[String, Marker3D] = {
		"saddle":_marker(root,"SaddlePelvis",Vector3(0,1.00,-.20)),
		"saddle_surface":_marker(root,"SaddleSurface",Vector3(0,.965,-.20)),
		"grip_left":_marker(steering,"GripLeft",Vector3(-.24,0,0)),
		"grip_right":_marker(steering,"GripRight",Vector3(.24,0,0)),
		"pedal_left":_marker(crank,"PedalLeft",Vector3(-.20,-.16,0)),
		"pedal_right":_marker(crank,"PedalRight",Vector3(.20,.16,0)),
		"approach":_marker(root,"BikeApproach",Vector3(.90,.015,-.10)),
		"mount_left":_marker(root,"MountLeft",Vector3(-.90,.015,-.10)),
		"mount_right":_marker(root,"MountRight",Vector3(.90,.015,-.10)),
		"exit_left":_marker(root,"BikeExitLeft",Vector3(-.90,.015,-.10)),
		"exit_right":_marker(root,"BikeExitRight",Vector3(.90,.015,-.10))
	}
	return {"kind":"bicycle","root":root,"anchors":anchors,"collision_size":Vector3(.48,1.12,1.90),"collision_offset":Vector3(0,.56,0),"front_wheel":front_wheel,"rear_wheel":rear_wheel,"wheel_nodes":[front_wheel,rear_wheel],"crank":crank,"steering":steering,"wheel_radius":BICYCLE_WHEEL_RADIUS,"forward":Vector3.BACK,"dimensions":Vector3(.58,1.10,1.90),"metadata":{"purpose":"diagnostic_geometry_not_final_art","origin":"wheel_contact_plane","forward_axis":"+Z","axle_axis":"X","wheelbase":1.30,"wheel_radius":BICYCLE_WHEEL_RADIUS,"saddle_surface_above_origin":.965,"pelvis_above_saddle_surface":.035,"crank_radius":.16,"phase_units":"radians"}}

func set_bicycle_phase(bike: Dictionary, pedal_angle: float, wheel_angle: float) -> void:
	var crank: Node3D = bike["crank"]
	crank.rotation.x = pedal_angle
	for wheel: Node3D in bike["wheel_nodes"]:
		wheel.rotation.x = wheel_angle
