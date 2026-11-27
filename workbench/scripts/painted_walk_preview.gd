extends "res://scripts/g01_preview.gd"
## E-facing painted sprite and authored root curves for the optional art review.

const BUNDLE := "res://../output/asset-production/g01-painted-walk-E"
const REFINED_BUNDLE := "res://../output/asset-production/g01-refined-walk-E"
const DIRECTIONAL_BUNDLE := "res://../output/asset-production/g01-eight-way-walk"
const CLEARANCE_BUNDLE := "res://../output/asset-production/g01-walk-clearance"
const BICYCLE_BUNDLE := "res://../output/asset-production/g01-bicycle"
const DEPTH_OFFSET := .16
const STEP_EPSILON := .00002
const HEADINGS := ["S", "SE", "E", "NE", "N", "NW", "W", "SW"]
const EAST_HEADING := 2
const SPEED_STEP := .10
const MIN_RATE := .60
const MAX_RATE := 1.60
enum Clip { STAND, START, WALK, STOP }

var clip: Clip = Clip.STAND
var frame_index: int = 0
var active_stop_index: int = 0
var clip_time: float = 0.
var clip_travel: float = 0.
var expected_step: float = 0.
var finished_stop_this_tick: bool = false
var stride: float
var speed: float
var transition_time: float
var fps: float
var distance_per_frame: float
var playback_rate: float = 1.
var heading: int = EAST_HEADING
var walk_direction: Vector3 = Vector3.RIGHT
var directional_textures: Dictionary[int, Dictionary] = {}
var bicycle_textures: Dictionary[int, Dictionary] = {}
var bicycle_frames: int
var bicycle_mount_steps: int
var bicycle_frame_file: String = ""
var bicycle_heading: int = -1
var walking_card: QuadMesh
var bicycle_card: QuadMesh
var using_directional_walk: bool = false
var baseline_basis: Basis
var stand_frame: Dictionary
var start_clip: Dictionary
var walk_frames: Array
var stop_clips: Array
var textures: Dictionary[String, Texture2D] = {}
var baseline_textures: Dictionary[String, Texture2D]
var refined_textures: Dictionary[String, Texture2D]
var idle_overlay: Dictionary
var idle_textures: Dictionary[String, Texture2D]
var idle_time: float = 0.
var idle_index: int = 0
var start_idle_index: int = 0
var showing_refined: bool = false
var sprite: MeshInstance3D
var sprite_material: StandardMaterial3D
var review_hud: PanelContainer
var bundle_valid: bool = false


func _ready() -> void:
	super._ready()
	baseline_basis = scene.gameplay_camera_basis
	var root: String = ProjectSettings.globalize_path(BUNDLE)
	var manifest: Variant = JSON.parse_string(FileAccess.get_file_as_string(root.path_join("manifest.json")))
	if not manifest is Dictionary or manifest.get("version") != 1:
		push_error("The painted walk asset bundle is missing or incompatible.")
		return
	stand_frame = manifest["stand"]
	start_clip = manifest["start"]
	walk_frames = manifest["walk"]
	stop_clips = manifest["stops"]
	stride = manifest["stride_world"]
	transition_time = manifest["transition_seconds"]
	speed = stride / float(manifest["cycle_seconds"])
	fps = manifest["fps"]
	if walk_frames.size() != 12 or stop_clips.size() != walk_frames.size() or start_clip["frames"].size() != 4:
		push_error("The painted walk bundle has an incomplete animation.")
		return
	distance_per_frame = stride / float(walk_frames.size())
	var frames: Array = [stand_frame]
	frames.append_array(start_clip["frames"])
	frames.append_array(walk_frames)
	for stop: Dictionary in stop_clips:
		if stop["frames"].size() != 4:
			push_error("A painted stop animation is incomplete.")
			return
		frames.append_array(stop["frames"])
	baseline_textures = _load_textures(root, frames)
	if baseline_textures.is_empty():
		return
	textures = baseline_textures
	if "--refined-walk" in OS.get_cmdline_user_args():
		var refined_root: String = ProjectSettings.globalize_path(REFINED_BUNDLE)
		var candidate: Variant = JSON.parse_string(FileAccess.get_file_as_string(refined_root.path_join("manifest.json")))
		if _compatible_appearance(manifest, candidate):
			refined_textures = _load_textures(refined_root, frames)
			if not refined_textures.is_empty():
				showing_refined = true
				textures = refined_textures
				_load_refined_idle(refined_root.path_join("idle-integration"))
				if "--eight-way" in OS.get_cmdline_user_args():
					if not _load_eight_way(refined_root.path_join("idle-integration/manifest.json")):
						push_error("Unable to load the eight-way G01 bundle.")
					else:
						playback_rate = 1.20
						# The close review already follows the sampled sprite in _process.
						scene.camera.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
						_load_clearance(refined_root.path_join("idle-integration/manifest.json"))
						_load_bicycle(refined_root.path_join("idle-integration/manifest.json"))
		else:
			push_error("The refined appearance is missing or uses different walk settings.")
	_configure_sprite(manifest["camera"])
	scene.player.walk_driver = self
	review_hud = controls.get_parent().get_parent()
	_update_controls()
	bundle_valid = true
	if "--sample=bike" in OS.get_cmdline_user_args():
		focus_bicycle_sample()


func _compatible_appearance(baseline: Dictionary, candidate: Variant) -> bool:
	if not candidate is Dictionary:
		return false
	for key: String in ["version", "fps", "cycle_seconds", "stride_world", "transition_seconds", "camera"]:
		if baseline[key] != candidate.get(key):
			return false
	return true


func _load_textures(root: String, frames: Array) -> Dictionary[String, Texture2D]:
	var loaded: Dictionary[String, Texture2D] = {}
	for frame: Dictionary in frames:
		var file: String = frame["file"]
		if loaded.has(file):
			continue
		var png := Image.load_from_file(root.path_join(file))
		if png == null or png.is_empty():
			push_error("Unable to load painted frame " + file)
			return {}
		png.fix_alpha_edges()
		png.generate_mipmaps()
		loaded[file] = ImageTexture.create_from_image(png)
	return loaded


func _load_refined_idle(path: String) -> void:
	var manifest_path: String = path.path_join("manifest.json")
	if not FileAccess.file_exists(manifest_path):
		return
	var candidate: Variant = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
	if (not candidate is Dictionary or candidate.get("version") != 1
		or candidate.get("fps") != fps or candidate["idle"].size() != 30
		or candidate["start"].size() != start_clip["frames"].size()
		or candidate["stops"].size() != stop_clips.size()):
		push_error("The refined idle assets do not match the walk clips.")
		return
	var frames: Array = candidate["idle"].duplicate()
	frames.append_array(candidate["start"].slice(1))
	var walk_override: Array = candidate.get("walk", [])
	if not walk_override.is_empty():
		if walk_override.size() != walk_frames.size():
			push_error("The refined arm pass is missing walk poses.")
			return
		for i: int in range(walk_frames.size()):
			if walk_override[i]["file"] != walk_frames[i]["file"]:
				push_error("The refined arm pass does not match the walk phases.")
				return
		frames.append_array(walk_override)
	for i: int in range(stop_clips.size()):
		var stop: Array = candidate["stops"][i]
		if stop.size() != stop_clips[i]["frames"].size():
			push_error("A refined idle exit clip is incomplete.")
			return
		frames.append_array(stop.slice(1))
	idle_textures = _load_textures(path, frames)
	if not idle_textures.is_empty():
		idle_overlay = candidate
		for frame: Dictionary in walk_override:
			var file: String = frame["file"]
			refined_textures[file] = idle_textures[file]


func _update_controls() -> void:
	controls.text = "G01 三渲二 · D 起步和行走，松键收步 · F9 比较诊断人物 · F10 近景 · F5 复位"
	if not refined_textures.is_empty():
		var version: String = "C 版精修" if showing_refined else "A 版原模型"
		controls.text = "G01 %s · D 起步和行走，松键收步 · F10 近景 · F11 切换外观 · F5 复位" % version
	if not directional_textures.is_empty():
		controls.text = "G01 八方向 · WASD 走 · [ / ] 步速 %.0f%% · F10 近景 · F5 复位" % (playback_rate * 100.)
		if not bicycle_textures.is_empty():
			controls.text += " · F7/E 骑车"


func _load_eight_way(approved_manifest: String) -> bool:
	var root: String = ProjectSettings.globalize_path(DIRECTIONAL_BUNDLE)
	var index: Variant = JSON.parse_string(FileAccess.get_file_as_string(root.path_join("manifest.json")))
	if (not index is Dictionary or index.get("version") != 1
		or index.get("source_sha256") != FileAccess.get_sha256(approved_manifest)
		or idle_textures.is_empty()):
		return false
	var entries: Array = []
	for file: String in idle_textures:
		entries.append({"file": file})
	var loaded: Dictionary[int, Dictionary] = {}
	for direction_index: int in range(HEADINGS.size()):
		if direction_index == EAST_HEADING:
			continue
		var suffix: String = HEADINGS[direction_index]
		var catalog: Dictionary = index["directions"].get(suffix, {}).get("frames", {})
		if catalog.size() != entries.size() or not idle_textures.keys().all(
			func(file: String) -> bool: return catalog.has(file)):
			return false
		var direction_assets := _load_textures(root.path_join(suffix), entries)
		if direction_assets.is_empty():
			return false
		loaded[direction_index] = direction_assets
	directional_textures = loaded
	return true


func _load_clearance(source_manifest: String) -> void:
	var root: String = ProjectSettings.globalize_path(CLEARANCE_BUNDLE)
	var path: String = root.path_join("manifest.json")
	if not FileAccess.file_exists(path):
		return
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not data is Dictionary or data.get("source_sha256") != FileAccess.get_sha256(source_manifest):
		push_error("The skirt clearance overlays are for a different motion bundle.")
		return
	for i: int in range(HEADINGS.size()):
		var name: String = HEADINGS[i]
		var files: Dictionary[String, Texture2D] = _load_textures(root.path_join(name), _file_entries(data["directions"][name]))
		var target: Dictionary = directional_textures.get(i, idle_textures)
		for file: String in files:
			target[file] = files[file]
			if i == EAST_HEADING and file.begins_with("walk/"):
				refined_textures[file] = files[file]


func _file_entries(files: Dictionary) -> Array:
	var items: Array = []
	for file: String in files:
		items.append({"file": file})
	return items


func _load_bicycle(source_manifest: String) -> void:
	var root: String = ProjectSettings.globalize_path(BICYCLE_BUNDLE)
	var path: String = root.path_join("manifest.json")
	if not FileAccess.file_exists(path):
		return
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not data is Dictionary or data.get("source_sha256") != FileAccess.get_sha256(source_manifest):
		push_error("The bicycle bundle is for a different character source.")
		return
	var loaded: Dictionary[int, Dictionary] = {}
	bicycle_frames = data["ride_frames"]
	bicycle_mount_steps = data["mount_steps"]
	for i: int in range(HEADINGS.size()):
		var name: String = HEADINGS[i]
		var files: Dictionary = data["directions"].get(name, {})
		if files.size() != bicycle_frames+2*bicycle_mount_steps:
			push_error("The bicycle bundle is missing frames for " + name)
			return
		var images: Dictionary[String, Texture2D] = _load_textures(root.path_join(name), _file_entries(files))
		if images.is_empty():
			return
		loaded[i] = images
	bicycle_textures = loaded
	bicycle_card = _make_card(data["camera"])
	scene.interactions.bike.painted_motion = true


func _unhandled_key_input(event: InputEvent) -> void:
	if (event is InputEventKey and event.pressed and not event.echo
		and not directional_textures.is_empty()
		and event.physical_keycode in [KEY_BRACKETLEFT, KEY_BRACKETRIGHT]):
		var step: float = SPEED_STEP if event.physical_keycode == KEY_BRACKETRIGHT else -SPEED_STEP
		playback_rate = clampf(playback_rate+step, MIN_RATE, MAX_RATE)
		_update_controls()
		get_viewport().set_input_as_handled()
		return
	if (event is InputEventKey and event.pressed and not event.echo
		and event.physical_keycode == KEY_F11 and not refined_textures.is_empty()
		and directional_textures.is_empty()):
		showing_refined = not showing_refined
		textures = refined_textures if showing_refined else baseline_textures
		_update_controls()
		get_viewport().set_input_as_handled()
		return
	super._unhandled_key_input(event)


func _make_card(camera_data: Dictionary) -> QuadMesh:
	var canvas := Vector2(float(camera_data["canvas"][0]), float(camera_data["canvas"][1]))
	var root := Vector2(float(camera_data["ground_root_pixel"][0]), float(camera_data["ground_root_pixel"][1]))
	var world_per_pixel: float = camera_data["vertical_span_world"] / canvas.y
	var card := QuadMesh.new()
	card.size = canvas * world_per_pixel
	card.center_offset = Vector3(canvas.x*.5-root.x, root.y-canvas.y*.5, 0.) * world_per_pixel
	return card


func _configure_sprite(camera_data: Dictionary) -> void:
	walking_card = _make_card(camera_data)
	sprite_material = StandardMaterial3D.new()
	sprite_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	sprite_material.transparency = (BaseMaterial3D.TRANSPARENCY_ALPHA if directional_textures.is_empty()
		else BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS)
	sprite_material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	sprite = MeshInstance3D.new()
	sprite.mesh = walking_card
	sprite.material_override = sprite_material
	sprite.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	sprite.hide()
	add_child(sprite)


func reset_motion() -> void:
	_enter(Clip.STAND)
	active_stop_index = 0
	expected_step = 0.
	finished_stop_this_tick = false


func _enter(next: Clip) -> void:
	if next == Clip.START:
		start_idle_index = idle_index
	elif next == Clip.STAND:
		idle_time = 0.
		idle_index = 0
	clip = next
	clip_time = 0.
	clip_travel = 0.
	frame_index = 0


func _in_review_lane() -> bool:
	var actor: CharacterBody3D = scene.player
	return ((not directional_textures.is_empty() or actor.facing.x > .995)
		and scene.interactions.state == "walking"
		and scene.camera.global_basis.is_equal_approx(baseline_basis))


func _face(direction: Vector3) -> void:
	if directional_textures.is_empty():
		return
	heading = posmod(roundi(atan2(direction.x, direction.z) / (PI/4.)), HEADINGS.size())
	var angle: float = heading * (PI/4.)
	walk_direction = Vector3(snappedf(sin(angle), .0000001), 0., snappedf(cos(angle), .0000001))


func plan_horizontal_velocity(direction: Vector3, fallback: Vector3, running: bool, delta: float) -> Vector3:
	expected_step = 0.
	finished_stop_this_tick = false
	using_directional_walk = false
	var actor: CharacterBody3D = scene.player
	if (running or not _in_review_lane() or actor.locomotion_locked or not actor.is_on_floor()
		or not actor.control_enabled or actor.input_suspended):
		reset_motion()
		return fallback
	using_directional_walk = not directional_textures.is_empty() and actor.scripted_velocity.is_zero_approx()
	var wants_walk: bool = (direction.length_squared() > .1
		if not directional_textures.is_empty() else direction.x > .995)
	if wants_walk and clip != Clip.STOP:
		_face(direction)
	match clip:
		Clip.STAND:
			if not wants_walk:
				return Vector3.ZERO
			_enter(Clip.START)
		Clip.WALK:
			if wants_walk:
				expected_step = speed*playback_rate*delta
				return walk_direction*(speed*playback_rate)
			var next_step: int = ceili((clip_travel-STEP_EPSILON)/distance_per_frame)
			var remaining: float = next_step*distance_per_frame - clip_travel
			if remaining > STEP_EPSILON:
				expected_step = minf(speed*playback_rate*delta, remaining)
				return walk_direction*(expected_step/delta)
			active_stop_index = posmod(next_step, walk_frames.size())
			_enter(Clip.STOP)
	var end_distance: float = _transition_distance(minf(clip_time+delta*playback_rate, transition_time))
	expected_step = maxf(0., end_distance-clip_travel)
	return walk_direction*(expected_step/delta)


func _transition_distance(at_time: float) -> float:
	var t: float = at_time/transition_time
	var ease: float = t*t*(3.-2.*t)
	if clip == Clip.START:
		return start_clip["distance"]*ease - speed*transition_time*t*t*(1.-t)
	var travel: float = stop_clips[active_stop_index]["distance"]
	return travel*(1.-pow(1.-t, speed*transition_time/travel))


func record_motion(movement: Vector2, delta: float) -> void:
	if clip == Clip.STAND:
		return
	var moved: float = movement.dot(Vector2(walk_direction.x, walk_direction.z))
	if expected_step > .0004 and moved < expected_step*.45:
		reset_motion()
		return
	clip_travel += maxf(0., moved)
	if clip == Clip.WALK:
		clip_travel = fposmod(clip_travel, stride)
		return
	clip_time += delta*playback_rate
	if clip_time >= transition_time-STEP_EPSILON:
		finished_stop_this_tick = clip == Clip.STOP
		_enter(Clip.WALK if clip == Clip.START else Clip.STAND)


func _refined_idle_texture(delta: float, source: Dictionary) -> Texture2D:
	if not showing_refined or idle_overlay.is_empty():
		return null
	var frame: Dictionary = {}
	match clip:
		Clip.STAND:
			var frames: Array = idle_overlay["idle"]
			idle_index = mini(floori(idle_time*fps), frames.size()-1)
			frame = frames[idle_index]
			idle_time = fposmod(idle_time+delta, frames.size()/fps)
		Clip.START:
			frame = (idle_overlay["idle"][start_idle_index] if frame_index == 0
				else idle_overlay["start"][frame_index])
		Clip.STOP:
			frame = idle_overlay["stops"][active_stop_index][frame_index]
	if frame.is_empty():
		return null
	return source[frame["file"]]


func _draw_at(anchor: Vector3) -> void:
	var camera: Camera3D = scene.camera
	sprite.global_transform = Transform3D(camera.global_basis, anchor+camera.global_basis.z*DEPTH_OFFSET)
	art.hide()
	scene.player.avatar.hide()
	if close_view and camera.global_transform.is_equal_approx(view_camera_at_close):
		camera.global_position = anchor + Vector3.UP*.78 + camera.global_basis.z*18.
		view_camera_at_close = camera.global_transform


func focus_bicycle_sample() -> bool:
	if bicycle_textures.is_empty():
		return false
	var camera: Camera3D = scene.camera
	saved_camera = camera.global_transform
	saved_size = camera.size
	var target: Vector3 = scene.interactions.bike.global_position + Vector3.UP*.78
	camera.global_transform = Transform3D(baseline_basis, target + baseline_basis.z*18.)
	camera.size = 4.8
	close_view = true
	view_camera_at_close = camera.global_transform
	return true


func _paint_bicycle() -> bool:
	if bicycle_textures.is_empty():
		return false
	var interaction: Node3D = scene.interactions
	var bike: CharacterBody3D = interaction.bike
	var state: String = interaction.state
	var show: bool = (enabled and state in ["mount", "riding", "dismount"]
		and scene.camera.global_basis.is_equal_approx(baseline_basis))
	interaction.bike_data["root"].visible = not show
	sprite.mesh = bicycle_card if show else walking_card
	bicycle_frame_file = ""
	bicycle_heading = -1
	if not show:
		return false
	bicycle_heading = posmod(roundi(bike.rotation.y/(PI/4.)), HEADINGS.size())
	var frame := 0
	var action := "ride"
	if state == "riding":
		frame = posmod(roundi(bike.pedal_angle/TAU*bicycle_frames), bicycle_frames)
	else:
		var progress: float = (1.-interaction.state_progress if state == "dismount" else
			lerpf(interaction.bicycle_mount_from, 1., interaction.state_progress))
		var transition_frame: int = clampi(roundi(progress*bicycle_mount_steps), 0, bicycle_mount_steps)
		if transition_frame < bicycle_mount_steps:
			action = interaction.bicycle_side
			frame = transition_frame
	bicycle_frame_file = "%s/%02d.png" % [action, frame]
	sprite_material.albedo_texture = bicycle_textures[bicycle_heading][bicycle_frame_file]
	sprite.show()
	_draw_at(bike.get_global_transform_interpolated().origin)
	return true


func _process(delta: float) -> void:
	super._process(delta)
	if not bundle_valid:
		return
	review_hud.visible = not close_view
	if _paint_bicycle():
		return
	var actor: CharacterBody3D = scene.player
	var aligning: bool = not bicycle_textures.is_empty() and scene.interactions.state == "align_bike"
	if aligning or (not bicycle_textures.is_empty() and scene.interactions.state == "walking"
		and clip == Clip.STAND and actor.actual_speed < .025):
		_face(Vector3(actor.facing.x, 0., actor.facing.y))
	# On the terminal stop tick, actual_speed still includes the final bit of travel.
	sprite.visible = (enabled and (_in_review_lane() or aligning) and (actor.is_on_floor() or aligning)
		and (clip != Clip.STAND or finished_stop_this_tick or using_directional_walk or aligning or actor.actual_speed < .025))
	if not sprite.visible:
		return
	var frame: Dictionary = stand_frame
	frame_index = 0
	match clip:
		Clip.START, Clip.STOP:
			var frames: Array = start_clip["frames"] if clip == Clip.START else stop_clips[active_stop_index]["frames"]
			frame_index = mini(floori(clip_time*fps+STEP_EPSILON), frames.size()-1)
			frame = frames[frame_index]
		Clip.WALK:
			frame_index = mini(floori((clip_travel+STEP_EPSILON)/distance_per_frame), walk_frames.size()-1)
			frame = walk_frames[frame_index]
	var anchor: Vector3 = actor.get_global_transform_interpolated().origin
	# Snap the sprite to the sampled root while physics continues smoothly.
	# The support foot therefore stays fixed during a held 12 fps drawing.
	if clip != Clip.STAND:
		var progress: float = walk_direction.dot(actor.global_position-anchor)
		anchor += walk_direction*(progress + float(frame["root_world_x"])-clip_travel)
	var view: Dictionary = directional_textures.get(heading, idle_textures)
	var refined_idle: Texture2D = _refined_idle_texture(delta, view)
	var fallback_view: Dictionary = directional_textures.get(heading, textures)
	sprite_material.albedo_texture = refined_idle if refined_idle else fallback_view[frame["file"]]
	if aligning and actor.actual_speed > .05:
		var index: int = floori(fposmod(actor.travelled, stride)/distance_per_frame)
		sprite_material.albedo_texture = fallback_view[walk_frames[index]["file"]]
	_draw_at(anchor)
