extends Node3D
## Fixed-length articulated diagnostic actor, not the approved painted character.
## World-space endpoints expose measured contacts to tests and later sprite export.

var joints: Dictionary[String, Vector3] = {}
var pose_override: Dictionary = {}
var facing_angle: float = 0.0
var gait_phase: float = 0.0
var gait_strength: float = 0.0
var pieces: Dictionary[String, MeshInstance3D] = {}
var limbs: Dictionary[String, Vector3] = {}
var pose_name: String = "standing"
const ARM: float = .32
const LEG: float = .42

func _ready() -> void:
	process_physics_priority = 30
	for title: String in ["torso","upper_arm_left","lower_arm_left","upper_arm_right","lower_arm_right","thigh_left","shin_left","thigh_right","shin_right"]:
		var mesh := CylinderMesh.new()
		mesh.top_radius = .075 if title == "torso" else .045
		mesh.bottom_radius = .13 if title == "torso" else .045
		mesh.height = 1.0
		mesh.radial_segments = 12
		pieces[title] = _piece(mesh,"a8c7ca")
	for title: String in ["head","pelvis","hand_left","hand_right","foot_left","foot_right","nose"]:
		var mesh := SphereMesh.new()
		mesh.radius = .17 if title=="head" else (.10 if title=="pelvis" else .055)
		mesh.height = mesh.radius*2.0
		pieces[title] = _piece(mesh,"dce4da" if title=="head" else ("d3a46b" if title=="nose" else "9eb7b7"))
	update_pose()

func _piece(mesh: Mesh, code: String) -> MeshInstance3D:
	var visual := MeshInstance3D.new()
	visual.mesh = mesh
	var surface := StandardMaterial3D.new()
	surface.albedo_color = Color(code)
	surface.roughness = 1.0
	visual.material_override = surface
	add_child(visual)
	return visual

func _physics_process(_delta: float) -> void:
	update_pose()

func _rotated(v: Vector3) -> Vector3:
	return Basis(Vector3.UP,facing_angle)*v

func standing_pose() -> Dictionary:
	var origin: Vector3 = global_position
	var stride: float = sin(gait_phase*TAU)*.19*gait_strength
	return {
		"pelvis":origin+Vector3.UP*.84,
		"lean":0.0,
		"hand_left":origin+_rotated(Vector3(-.23,.78,-stride)),
		"hand_right":origin+_rotated(Vector3(.23,.78,stride)),
		"foot_left":origin+_rotated(Vector3(-.14,.025+maxf(0,sin(gait_phase*TAU))*.09*gait_strength,stride)),
		"foot_right":origin+_rotated(Vector3(.14,.025+maxf(0,-sin(gait_phase*TAU))*.09*gait_strength,-stride))
	}

func _solve_joint(start: Vector3, target: Vector3, pole: Vector3, length: float) -> Array[Vector3]:
	var delta: Vector3 = target-start
	var direction: Vector3 = delta.normalized() if delta.length()>.0001 else Vector3.DOWN
	var distance: float = clampf(delta.length(),.001,length*2.0-.0001)
	var end: Vector3 = start+direction*distance
	var bend: Vector3 = pole-direction*pole.dot(direction)
	if bend.length()<.001:
		bend = Vector3.RIGHT.cross(direction)
	if bend.length()<.001:
		bend = Vector3.FORWARD
	var joint: Vector3 = start+direction*(distance*.5)+bend.normalized()*sqrt(maxf(0,length*length-distance*distance*.25))
	return [joint,end]

func _bar(title: String, a: Vector3, b: Vector3) -> void:
	var visual: MeshInstance3D = pieces[title]
	var direction: Vector3 = b-a
	visual.global_position = (a+b)*.5
	visual.global_basis = Basis(Quaternion(Vector3.UP,direction.normalized())).scaled_local(Vector3(1,direction.length(),1))

func update_pose() -> void:
	if pieces.is_empty():
		return
	var pose: Dictionary = standing_pose()
	for key: String in pose_override:
		var value: Variant = pose_override[key]
		pose[key] = value.global_position if value is Marker3D else value
	if pose.has("facing_source"):
		facing_angle = pose["facing_source"].global_rotation.y
	var pelvis: Vector3 = pose["pelvis"]
	var lean: float = pose.get("lean",0.0)
	var forward: Vector3 = _rotated(Vector3.BACK)
	var right: Vector3 = _rotated(Vector3.RIGHT)
	var chest: Vector3 = pelvis+Vector3.UP*(cos(lean)*.40)+forward*(sin(lean)*.40)
	joints["pelvis"] = pelvis
	joints["chest"] = chest
	joints["head"] = chest+Vector3.UP*.21
	_bar("torso",pelvis,chest)
	for side: String in ["left","right"]:
		var sign_x: float = -1.0 if side=="left" else 1.0
		var shoulder: Vector3 = chest+right*(sign_x*.18)
		var hand: Vector3 = pose["hand_"+side]
		var arm: Array[Vector3] = _solve_joint(shoulder,hand,Vector3.DOWN-forward*.45+right*sign_x*.20,ARM)
		joints["shoulder_"+side] = shoulder
		joints["elbow_"+side] = arm[0]
		joints["hand_"+side] = arm[1]
		_bar("upper_arm_"+side,shoulder,arm[0])
		_bar("lower_arm_"+side,arm[0],arm[1])
		var hip: Vector3 = pelvis+right*(sign_x*.12)
		var foot: Vector3 = pose["foot_"+side]
		var leg: Array[Vector3] = _solve_joint(hip,foot,forward,LEG)
		joints["hip_"+side] = hip
		joints["knee_"+side] = leg[0]
		joints["foot_"+side] = leg[1]
		_bar("thigh_"+side,hip,leg[0])
		_bar("shin_"+side,leg[0],leg[1])
	for title: String in ["head","pelvis","hand_left","hand_right","foot_left","foot_right"]:
		pieces[title].global_position = joints[title]
	pieces["nose"].global_position = joints["head"]+forward*.16
