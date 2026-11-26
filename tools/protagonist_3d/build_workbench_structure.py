"""Adapt the v14 VRoid copy to G01 and export the workbench walk and G02 controls.

Run Blender in background mode with the original v14 file and this script, then
pass the directory produced by export_character_structure_bike.gd after --.
"""
import hashlib
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


OUT = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
SOURCE = bpy.data.filepath
SCENE = bpy.context.scene
RIG = bpy.data.objects["Armature"]
BODY = bpy.data.objects["Body"]
MODEL = [o for o in SCENE.objects if o.type == "MESH"]
FPS = 24
STRIDE = .96
STANCE = .60
SPEED = STRIDE
SIZE = 512
ORTHO_SIZE = 2.8
CAMERA_RISE = .79
HEAD_LOWER = 1.18
CROWN = 1.60
WALK = "G01_walk_E_24"
STAND = "G01_stand"
RIDE = "G02_pedal_0"
REVERSE = "G02_pedal_pi"
UP = Vector((0, 0, 1))
FRONT = Vector((0, 1, 0))
IDENTITY = Matrix.Identity(3)


def update():
    bpy.context.view_layer.update()


def reset():
    for bone in RIG.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.matrix_basis = Matrix.Identity(4)
    update()


def center_bone(name):
    return RIG.pose.bones[f"J_Bip_C_{name}"]


def limb(side, part):
    return RIG.pose.bones[f"J_Bip_{side}_{part}"]


def remap(v):
    # Landmarks are in old rig space and target Godot world units. The face
    # and cranium share one scale above the chin. Extra length goes to legs.
    heights = (
        (0., 0.), (.05147, .079), (.25879, .439), (.43489, .778),
        (.45486, .808), (.63656, 1.095), (.72249, HEAD_LOWER),
        (1.10551, CROWN),
    )
    end = next((i for i in range(1, len(heights)) if v.z <= heights[i][0]), len(heights) - 1)
    old_a, new_a = heights[end - 1]
    old_b, new_b = heights[end]
    z = new_a + (v.z - old_a) * (new_b - new_a) / (old_b - old_a)
    head_weight = min(1., max(0., (v.z - .655) / .09))
    x = abs(v.x) * 1.45 + max(0., abs(v.x) - .089) * .48
    x = math.copysign(x * (1 - head_weight) + abs(v.x) * 1.13 * head_weight, v.x)
    return Vector((x, v.y * (1.37 - .24 * head_weight), z))


def adapt_bind(transform=remap):
    RIG.animation_data.action = None
    reset()
    for action in bpy.data.actions:
        action.use_fake_user = True
        action.name = f"v14_reference_{action.name}"

    # The VRoid face's active morphs contain the old head reshape and eye
    # positioning. Bake only their neutral result into this copy.
    face = bpy.data.objects["Face"]
    evaluated = face.evaluated_get(bpy.context.evaluated_depsgraph_get())
    neutral = [vert.co.copy() for vert in evaluated.data.vertices]
    face.shape_key_clear()
    for vert, co in zip(face.data.vertices, neutral, strict=True):
        vert.co = co

    hat_pivot = Vector((0, 0, 1.07))
    cant = Matrix.Rotation(math.radians(-20), 3, "Y")
    rear_slope = Matrix.Rotation(math.radians(13), 3, "X")
    original_hair = bpy.data.objects["Hair001"].data
    hair_surface = BVHTree.FromPolygons(
        [v.co.copy() for v in original_hair.vertices],
        [p.vertices[:] for p in original_hair.polygons],
    )
    for obj in MODEL:
        keys = obj.data.shape_keys
        if keys and keys.animation_data:
            keys.animation_data_clear()
        vertex_sets = [key.data for key in keys.key_blocks] if keys else [obj.data.vertices]
        for vertices in vertex_sets:
            for vert in vertices:
                co = vert.co.copy()
                if obj.name.startswith("beret "):
                    delta = co - hat_pivot
                    delta.x *= 1.09
                    delta.y *= 1.08
                    co = hat_pivot + cant @ rear_slope @ delta
                    co += Vector((-.035, -.032, .018))
                elif obj.name == "left hairpin":
                    along = co.x + .095
                    y = .090 + .91*along
                    z = .984 + .36*along
                    hit, _, _, _ = hair_surface.ray_cast(Vector((-.5, y, z)), Vector((1, 0, 0)))
                    x = (hit.x if hit is not None else -.15) - .006
                    co = Vector((x - (co.y - .178)*.26, y, z + (co.z - .985)*.52))
                elif obj.name == "Hair001" and co.x > 0:
                    # Open the near temple slightly on the right profile, so
                    # the G01 nose/eye silhouette reads in the game camera.
                    side = min(1., max(0., (co.x - .06)/.08))
                    front = min(1., max(0., (co.y - .035)/.09))
                    band = math.exp(-((co.z - .86)/.10)**4)
                    co.y -= .036*side*front*band
                vert.co = transform(co)
        if keys:
            for key in keys.key_blocks:
                key.value = 0
        obj.data.update()

    bpy.context.view_layer.objects.active = RIG
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in RIG.data.edit_bones:
        old_direction = bone.tail - bone.head
        head = transform(bone.head)
        length = (transform(bone.tail) - head).length
        bone.head = head
        # Imported tails are display axes. Preserve them and their roll;
        # segment lengths will be computed from actual child heads.
        bone.tail = head + old_direction.normalized() * max(length, .001)
    bpy.ops.object.mode_set(mode="OBJECT")
    reset()


def set_rotation(bone, rotation, head=None):
    origin = bone.head.copy() if head is None else head
    bone.matrix = Matrix.Translation(origin) @ (rotation @ bone.bone.matrix_local.to_3x3()).to_4x4()
    update()


def aim(bone, child, point):
    rest_axis = child.bone.head_local - bone.bone.head_local
    direction = point - bone.head
    set_rotation(bone, rest_axis.rotation_difference(direction).to_matrix())


def solve_limb(upper, lower, end, target, pole):
    a = (lower.bone.head_local - upper.bone.head_local).length
    b = (end.bone.head_local - lower.bone.head_local).length
    offset = target - upper.head
    axis = offset.normalized()
    d = min(a + b - .00006, max(abs(a - b) + .00006, offset.length))
    bend = (pole - axis * pole.dot(axis)).normalized()
    along = (a*a - b*b + d*d) / (2*d)
    across = math.sqrt(max(0, a*a - along*along))
    aim(upper, lower, upper.head + axis*along + bend*across)
    aim(lower, end, upper.head + axis*d)


def swing_track(phase):
    p = phase % 1.0
    reach = STRIDE * STANCE / 2
    if p < STANCE:
        return reach - p * STRIDE, 0., 0.
    t = (p - STANCE) / (1 - STANCE)
    # Match the backwards relative velocity at both floor contacts so that
    # the planted foot and its support transfer have no world-speed jump.
    smooth = t*t*(3 - 2*t)
    tangent = -STRIDE * (1 - STANCE)
    y = -reach + 2*reach*smooth + tangent*(2*t**3 - 3*t*t + t)
    z = .086 * math.sin(math.pi*t)**2
    pitch = -.22 * math.sin(2*math.pi*t) * math.sin(math.pi*t)
    return y, z, pitch


def walking(phase=None):
    hips = center_bone("Hips")
    bob = 0. if phase is None else .015 * math.sin(2*math.pi*phase)**2
    drop = -.002 if phase is None else -.074 + bob
    set_rotation(hips, IDENTITY, hips.bone.head_local + UP * drop)
    set_rotation(center_bone("Spine"), Matrix.Rotation(-.025, 3, "X"))
    set_rotation(center_bone("Head"), IDENTITY)
    for side, offset, sign in (("L", 0., -1.), ("R", .5, 1.)):
        thigh, shin, foot = (limb(side, k) for k in ("UpperLeg", "LowerLeg", "Foot"))
        upper, lower, hand = (limb(side, k) for k in ("UpperArm", "LowerArm", "Hand"))
        p = None if phase is None else phase + offset
        advance, lift, pitch = (0., 0., 0.) if p is None else swing_track(p)
        rest = foot.bone.head_local
        foot_rotation = Matrix.Rotation(pitch, 3, "X")
        target = rest + Vector((sign*.025, advance, lift))
        solve_limb(thigh, shin, foot, target, FRONT + Vector((sign*.10, 0., 0.)))
        set_rotation(foot, foot_rotation)
        sway = 0. if p is None else -math.cos(2*math.pi*p)
        wrist = upper.head + Vector((sign*.049, .125*sway, -.417 + .022*sway*sway))
        solve_limb(upper, lower, hand, wrist, Vector((sign*.24, -1, 0)))
        palm_down = Matrix.Rotation(sign*math.pi/2 + .20*sway, 3, "Y")
        set_rotation(hand, palm_down)


def godot_bike_to_blender(p):
    x, y, z = p
    return Vector((-x, z, y))


def blender_to_godot_east(p):
    x, y, z = p
    return [y, z, x]


def ride_pose(data):
    # Godot's placeholder label "left" is the -X marker in +Z-forward
    # coordinates. The anatomical left side of our +Y rig maps to +X there.
    anchors = {name: godot_bike_to_blender(value) for name, value in data["anchors"].items()}
    hips = center_bone("Hips")
    pelvis = anchors["saddle"] + Vector((0, .133, .040))
    set_rotation(hips, Matrix.Rotation(-.23, 3, "X"), pelvis)
    set_rotation(center_bone("Spine"), Matrix.Rotation(-1.08, 3, "X"))
    set_rotation(center_bone("Head"), Matrix.Rotation(-.13, 3, "X"))
    actual = {"saddle": pelvis - UP * .075 - FRONT * .010}
    expected = {"saddle": anchors["saddle_surface"] + FRONT * .123}
    for side, prop_side, sign in (("L", "right", -1.), ("R", "left", 1.)):
        thigh, shin, foot = (limb(side, k) for k in ("UpperLeg", "LowerLeg", "Foot"))
        upper, lower, hand = (limb(side, k) for k in ("UpperArm", "LowerArm", "Hand"))
        pedal = anchors[f"pedal_{prop_side}"] + UP * .0225
        grip = anchors[f"grip_{prop_side}"] + UP*.011
        # Skeletal contact offsets are in the original mesh's neutral shoe
        # and palm. Use the top of the pedal and the bar center for targets.
        sole = Vector((0., .071, -foot.bone.head_local.z))
        wrist_to_palm = Vector((0., .069, -.015))
        solve_limb(thigh, shin, foot, pedal - sole, FRONT + Vector((sign*.95, 0., 0.)))
        set_rotation(foot, IDENTITY)
        solve_limb(upper, lower, hand, grip - wrist_to_palm, Vector((sign*.40, 0., -1.)))
        hand_rotation = Matrix.Rotation(sign*math.pi/2, 3, "Z")
        set_rotation(hand, hand_rotation)
        for finger in ("Index", "Middle", "Ring", "Little"):
            for number in range(1, 4):
                name = f"J_Bip_{side}_{finger}{number}"
                if name not in RIG.pose.bones:
                    continue
                bone = RIG.pose.bones[name]
                local_axis = bone.matrix.to_3x3().inverted() @ Vector((1., 0., 0.))
                bone.rotation_quaternion = Matrix.Rotation(-.43, 3, local_axis).to_quaternion()
                update()
        actual[f"sole_{side}"] = foot.head + sole
        actual[f"palm_{side}"] = hand.head + wrist_to_palm
        expected[f"sole_{side}"] = pedal
        expected[f"palm_{side}"] = grip
    return actual, expected


def key_action(name, count, make_pose, extra_joints=()):
    RIG.animation_data.action = None
    joints = [RIG.pose.bones["Root"], *(
        center_bone(n) for n in ("Hips", "Spine", "Head")
    )]
    joints += [
        bone for bone in RIG.pose.bones if bone.name.startswith(("J_Bip_L_", "J_Bip_R_"))
    ]
    joints.extend(extra_joints)
    previous = {}
    for i in range(count):
        frame = i + 1
        SCENE.frame_set(frame)
        reset()
        make_pose(i)
        for bone in joints:
            rotation = bone.rotation_quaternion.copy()
            if bone.name in previous:
                rotation.make_compatible(previous[bone.name])
            bone.rotation_quaternion = rotation
            previous[bone.name] = rotation.copy()
            bone.keyframe_insert("rotation_quaternion", frame=frame, group=bone.name)
            bone.keyframe_insert("location", frame=frame, group=bone.name)
    action = RIG.animation_data.action
    action.name = name
    action.use_fake_user = True
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = "LINEAR"
    return action


def display_action(action, time=1.):
    RIG.animation_data.action = action
    RIG.animation_data.action_slot = action.slots[0]
    frame = math.floor(time)
    SCENE.frame_set(frame, subframe=time - frame)
    update()


def foot_vertices(side):
    group = BODY.vertex_groups[limb(side, "Foot").name].index
    shoe = {
        i for poly in BODY.data.polygons if poly.material_index == 4 for i in poly.vertices
    }
    return [
        vert.index for vert in BODY.data.vertices
        if vert.index in shoe and any(link.group == group and link.weight > .7 for link in vert.groups)
    ]


def verify_walk(action, feet):
    starts = {}
    drift = []
    ground = []
    min_height = float("inf")
    for i in range(241):
        phase = i / 240
        display_action(action, 1 + FPS*phase)
        body = BODY.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        ground.append({})
        for side, offset in (("L", 0.), ("R", .5)):
            sole = min(body.vertices[v].co.z for v in feet[side])
            min_height = min(min_height, sole)
            local = (phase + offset) % 1.
            if local >= STANCE:
                starts.pop(side, None)
                continue
            ground[-1][side] = sole
            world = limb(side, "Foot").head + FRONT * STRIDE * phase
            start = starts.setdefault(side, world.copy())
            drift.append((world - start).length)
    display_action(action, 1)
    start = {b.name: b.matrix.copy() for b in RIG.pose.bones}
    display_action(action, FPS + 1)
    seam = max(abs(b.matrix[i][j] - start[b.name][i][j])
               for b in RIG.pose.bones for i in range(4) for j in range(4))
    return {
        "evaluated_samples": len(ground),
        "max_support_world_drift": max(drift),
        "max_support_shoe_height_error": max(abs(h) for frame in ground for h in frame.values()),
        "minimum_swing_or_support_shoe_height": min_height,
        "frames_without_support_interval": sum(not frame for frame in ground),
        "endpoint_max_bone_matrix_delta": seam,
    }


def setup_camera():
    cam = bpy.data.objects["CharacterCamera"]
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ORTHO_SIZE
    SCENE.camera = cam
    SCENE.render.engine = "CYCLES"
    SCENE.cycles.samples = 12
    SCENE.cycles.use_denoising = True
    fill = bpy.data.lights.new("Profile fill", type="AREA")
    fill.energy = 155
    fill.shape = "DISK"
    fill.size = 3.6
    light = bpy.data.objects.new("Profile fill", fill)
    SCENE.collection.objects.link(light)
    light.location = (3.2, -.9, 3.6)
    light.rotation_euler = (Vector((0., 0., .85)) - light.location).to_track_quat("-Z", "Y").to_euler()
    SCENE.render.fps = FPS
    SCENE.render.resolution_x = SIZE
    SCENE.render.resolution_y = SIZE
    SCENE.render.resolution_percentage = 100
    SCENE.render.film_transparent = True
    SCENE.render.image_settings.file_format = "PNG"
    SCENE.render.image_settings.color_mode = "RGBA"
    return cam


def set_view(cam, camera_basis, turn=0.0):
    # Godot's E view uses camera-right +X in world and model-forward +Y
    # in Blender. This inverse, cyclic axis permutation preserves handedness.
    axes = [Vector((z, x, y)) for x, y, z in camera_basis]
    rotation = Matrix.Rotation(turn, 3, "Z")
    right, up, back = [rotation @ axis for axis in axes]
    position = back*10 + up*CAMERA_RISE
    cam.matrix_world = Matrix((right, up, back)).transposed().to_4x4()
    cam.location = position
    update()


def pixel(cam, co):
    uv = world_to_camera_view(SCENE, cam, co)
    return [SIZE*uv.x, SIZE*(1 - uv.y)]


def point(cam, co):
    return {"blender": list(co), "godot_east_from_root": blender_to_godot_east(co), "pixel": pixel(cam, co)}


@lru_cache
def prop_material(hex_code):
    material = bpy.data.materials.new(f"Workbench {hex_code}")
    srgb = [int(hex_code[i:i+2], 16)/255 for i in (0, 2, 4)]
    color = [(x/12.92 if x < .04045 else ((x + .055)/1.055)**2.4) for x in srgb] + [1.]
    material.diffuse_color = color
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = .84
    return material


def build_bike(phase):
    collection = bpy.data.collections.new(f"Bicycle {phase['phase_radians']:.5f} rad")
    SCENE.collection.children.link(collection)
    parts = []
    for data in phase["meshes"]:
        vertices = [godot_bike_to_blender(v) for v in data["vertices"]]
        index = data["triangles"]
        faces = [(index[i], index[i+2], index[i+1]) for i in range(0, len(index), 3)]
        mesh = bpy.data.meshes.new(data["name"])
        mesh.from_pydata(vertices, [], faces)
        mesh.materials.append(prop_material(data["color"]))
        obj = bpy.data.objects.new(data["name"], mesh)
        collection.objects.link(obj)
        parts.append(obj)
    return parts


def render(name, enabled_model=True, bike=(), holdout=()):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    for obj in MODEL:
        obj.hide_render = not enabled_model
    for obj in (o for group in BIKES for o in group):
        obj.hide_render = obj not in bike
    for obj in (*MODEL, *bike):
        obj.is_holdout = obj in holdout
    SCENE.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def mesh_contacts(targets, feet):
    """Closest visible mesh surface to each target, independently of IK markers."""
    mesh = BODY.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    vertices = [vert.co.copy() for vert in mesh.vertices]
    hand_groups = {}
    for side in ("L", "R"):
        prefixes = ("Hand", "Thumb", "Index", "Middle", "Ring", "Little")
        hand_groups[side] = {
            group.index for group in BODY.vertex_groups
            if group.name.startswith(f"J_Bip_{side}_")
            and group.name.removeprefix(f"J_Bip_{side}_").startswith(prefixes)
        }
    hands = {
        side: {
            vert.index for vert in BODY.data.vertices
            if any(link.group in hand_groups[side] and link.weight >= .5 for link in vert.groups)
        }
        for side in ("L", "R")
    }
    result = {}
    for name, target in targets.items():
        kind, _, side = name.partition("_")
        if kind == "saddle":
            faces = [poly.vertices[:] for poly in mesh.polygons if poly.material_index == 0]
        else:
            part = set(feet[side]) if kind == "sole" else hands[side]
            faces = [poly.vertices[:] for poly in mesh.polygons if all(index in part for index in poly.vertices)]
        surface = BVHTree.FromPolygons(vertices, faces)
        co, _, _, distance = surface.find_nearest(target)
        result[name] = (co, distance)
    return result


def run():
    global BIKES
    geometry = json.loads((OUT / "bicycle-geometry.json").read_text(encoding="utf-8"))
    adapt_bind()
    stand = key_action(STAND, 1, lambda _: walking())
    walk = key_action(WALK, FPS + 1, lambda i: walking(i/FPS))
    phase_a, phase_b = geometry["phases"]
    riders = []
    for name, data in ((RIDE, phase_a), (REVERSE, phase_b)):
        pose = []
        action = key_action(name, 1, lambda _: pose.extend(ride_pose(data)))
        riders.append((action, pose))
    feet = {side: foot_vertices(side) for side in ("L", "R")}
    assert all(feet.values()), "Shoe geometry must be included in ground checks"
    metrics = verify_walk(walk, feet)
    print("WALK_TEST", metrics, flush=True)
    camera = setup_camera()
    set_view(camera, geometry["camera_basis_godot"])
    BIKES = [build_bike(data) for data in (phase_a, phase_b)]
    config = {
        "scope": "G01-based 3D pose and motion controls for 2D production",
        "source_v14_sha256": sha(SOURCE),
        "bicycle_geometry_sha256": sha(OUT / "bicycle-geometry.json"),
        "prop_source_sha256": geometry["prop_source_sha256"],
        "camera": {
            "profile": "main-normal-v1 orientation, recentered 512px control canvas",
            "canvas": [SIZE, SIZE],
            "vertical_span_world": ORTHO_SIZE,
            "pixels_per_world_unit": SIZE/ORTHO_SIZE,
            "ground_root_pixel": pixel(camera, Vector()),
            "godot_normal_projection_world_span": geometry["camera_size"],
            "godot_normal_pixels_per_unit_at_960x600": 600/geometry["camera_size"],
            "blender_to_godot_E": "B(x,y,z) -> G(y,z,x); add actor or bicycle global origin",
        },
        "walk": {
            "direction": "E", "action": WALK, "frame_count": FPS, "duration_seconds": STRIDE/SPEED,
            "reference_speed": SPEED, "stride_world": STRIDE, "stance_fraction": STANCE,
            "bare_head_standing_target": CROWN, "cranial_head_height_reference": CROWN - HEAD_LOWER,
            "metrics": metrics, "frames": [],
        },
        "stand": {},
        "riding": [],
    }
    for i, (action, (actual, expected)) in enumerate(riders):
        data = geometry["phases"][i]
        display_action(action)
        surfaces = mesh_contacts(expected, feet)
        contacts = {
            name: {
                "skeletal_contact": point(camera, actual[name]),
                "target": point(camera, target),
                "skeletal_world_error": (target - actual[name]).length,
                "nearest_visible_surface": point(camera, surfaces[name][0]),
                "target_to_surface_world_distance": surfaces[name][1],
            }
            for name, target in expected.items()
        }
        print("BIKE_BONE", i, {n: round(c["skeletal_world_error"], 5) for n, c in contacts.items()}, flush=True)
        print("BIKE_SURFACE", i, {n: round(c["target_to_surface_world_distance"], 5) for n, c in contacts.items()}, flush=True)
        config["riding"].append({
            "action": action.name, "direction": "E", "source_frame": 1,
            "phase_radians": data["phase_radians"], "contact_records": contacts,
            "saddle_contact_forward_offset_world": .123,
            "pelvis_forward_offset_world": .133,
            "bike_marker_to_anatomy": {"left": "R", "right": "L"},
            "files": {},
        })
    for obj in (o for group in BIKES for o in group):
        obj.hide_render = True
    display_action(walk)
    SCENE.frame_start = 1
    SCENE.frame_end = FPS
    SCENE.render.filepath = "//controls/"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "g01-workbench-structure.blend"))
    config["blend_sha256"] = sha(OUT / "g01-workbench-structure.blend")
    (OUT / "structure-manifest.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    if "--inspect" in sys.argv:
        return
    display_action(stand)
    face = bpy.data.objects["Face"].evaluated_get(bpy.context.evaluated_depsgraph_get())
    face_top = max(v.co.z for v in face.data.vertices)
    face_chin = min(v.co.z for v in face.data.vertices)
    brim = bpy.data.objects["beret brim"].data.vertices
    brim_left = [v.co.z for v in brim if v.co.x < -.13]
    brim_right = [v.co.z for v in brim if v.co.x > .13]
    config["standing_measurements"] = {
        "bare_top_world": face_top, "chin_world": face_chin,
        "measured_head_ratio": face_top/(face_top - face_chin),
        "rest_brim_left_avg_height": sum(brim_left)/len(brim_left),
        "rest_brim_right_avg_height": sum(brim_right)/len(brim_right),
    }
    for direction, angle in (("E", 0.), ("front", math.pi/2), ("front-oblique", math.pi/3), ("W", math.pi)):
        set_view(camera, geometry["camera_basis_godot"], angle)
        file = f"controls/stand-{direction}.png"
        config["stand"][direction] = {"file": file, "sha256": render(file)}
    set_view(camera, geometry["camera_basis_godot"])
    for i in (range(0, FPS, 6) if "--quick" in sys.argv else range(FPS)):
        display_action(walk, 1+i)
        file = f"controls/walk-E/{i:02}.png"
        config["walk"]["frames"].append({
            "file": file, "sha256": render(file), "source_frame": 1+i,
            "sample_seconds": i/FPS, "duration_seconds": 1/FPS,
            "ankle_L": point(camera, limb("L", "Foot").head),
            "ankle_R": point(camera, limb("R", "Foot").head),
        })
    for i, (action, _) in enumerate(riders):
        display_action(action)
        folder = f"controls/ride-{i}"
        for name, model, bicycle, holdout in (
            ("character", True, (), ()), ("bike", False, BIKES[i], ()),
            ("composite", True, BIKES[i], ()), ("character-visible", True, BIKES[i], BIKES[i]),
            ("bike-visible", True, BIKES[i], MODEL),
        ):
            file = f"{folder}/{name}.png"
            config["riding"][i]["files"][name] = {"file": file, "sha256": render(file, model, bicycle, holdout)}
    (OUT / "structure-manifest.json").write_text(json.dumps(config, indent=2), encoding="utf-8")


if __name__ == "__main__":
    run()
