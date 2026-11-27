extends SceneTree
## Exports the actual workbench bicycle and its marker frame for the Blender control drawings.

const OUTPUT := "res://../output/asset-production/character-structure"

func _initialize() -> void:
	call_deferred("run")

func vector(point: Vector3) -> Array[float]:
	return [point.x, point.y, point.z]

func collect_meshes(node: Node3D, origin: Node3D, result: Array[Dictionary]) -> void:
	if node is MeshInstance3D:
		var mesh: Mesh = node.mesh
		var transform_in_bike: Transform3D = origin.global_transform.affine_inverse() * node.global_transform
		for surface: int in range(mesh.get_surface_count()):
			var data: Array = mesh.surface_get_arrays(surface)
			var points: Array = []
			for point: Vector3 in data[Mesh.ARRAY_VERTEX]:
				points.append(vector(transform_in_bike * point))
			var indices: PackedInt32Array = data[Mesh.ARRAY_INDEX]
			var material: StandardMaterial3D = node.get_active_material(surface)
			result.append({"name": node.name, "vertices": points, "triangles": Array(indices), "color": material.albedo_color.to_html(false)})
	for child: Node in node.get_children():
		if child is Node3D:
			collect_meshes(child, origin, result)

func run() -> void:
	var scene: Node3D = load("res://main.tscn").instantiate()
	root.add_child(scene)
	var bike: Dictionary = scene.interactions.bike_data
	var origin: Node3D = bike["root"]
	var phases: Array[Dictionary] = []
	var phase_count := 2
	var output: String = ProjectSettings.globalize_path(OUTPUT)
	for option: String in OS.get_cmdline_user_args():
		if option.begins_with("--bike-output="):
			output = option.trim_prefix("--bike-output=")
		elif option.begins_with("--bike-phases="):
			phase_count = maxi(2, option.trim_prefix("--bike-phases=").to_int())
	for index: int in range(phase_count):
		var phase: float = index * TAU / phase_count
		scene.interactions.factory.set_bicycle_phase(bike, phase, phase*2. if phase_count > 2 else 0.)
		var meshes: Array[Dictionary] = []
		collect_meshes(origin, origin, meshes)
		var anchors: Dictionary = {}
		var marker_names := ["saddle", "saddle_surface", "grip_left", "grip_right", "pedal_left", "pedal_right"]
		if phase_count > 2:
			marker_names.append_array(["mount_left", "mount_right", "exit_left", "exit_right"])
		for key: String in marker_names:
			anchors[key] = vector(origin.to_local(bike["anchors"][key].global_position))
		phases.append({"phase_radians": phase, "anchors": anchors, "meshes": meshes})
	var camera: Camera3D = scene.camera
	var basis: Basis = camera.global_basis
	DirAccess.make_dir_recursive_absolute(output)
	var file := FileAccess.open(output.path_join("bicycle-geometry.json"), FileAccess.WRITE)
	if file == null:
		push_error("Could not write character structure geometry")
		quit(1)
		return
	file.store_string(JSON.stringify({
		"camera_basis_godot": [vector(basis.x), vector(basis.y), vector(basis.z)],
		"camera_world": vector(camera.global_position),
		"camera_size": camera.size,
		"bike_world": vector(scene.interactions.bike.global_position),
		"prop_source_sha256": FileAccess.get_sha256("res://scripts/prop_layout.gd"),
		"phases": phases,
	}))
	file.close()
	scene.queue_free()
	await process_frame
	quit()
