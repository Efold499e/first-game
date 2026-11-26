"""Render the G01 E-facing painted walk from the original v14 Blender file."""

import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_workbench_structure as rig


FPS = 12
TRANSITION_FRAMES = 4
TRANSITION_TIME = TRANSITION_FRAMES / FPS
SIZE = 416
STRIDE = rig.STRIDE
SPEED = STRIDE
START_TRAVEL = STRIDE * (0.5 - rig.STANCE / 2)
RIG = rig.RIG
BODY = rig.BODY
SCENE = rig.SCENE
SIDES = ("L", "R")
PROJECT = Path(__file__).resolve().parents[2]
GEOMETRY = PROJECT / "output/asset-production/character-structure/bicycle-geometry.json"
BOARD = PROJECT / "workbench/assets/character-preview/g01-attempt-05.png"

# Palette stops come from the warm shadows, midtones and lights of G01 v5.
PALETTES = {
    "skin": ("b2807c", "e5b7ac", "f7ddd5"),
    "blouse": ("968089", "d9c5c8", "fff1ee"),
    "skirt": ("917a84", "d5bfc4", "f7e8e7"),
    "shoes": ("a68e92", "d9c6c8", "f2e4e2"),
    "hat": ("9b828f", "dcc5cb", "fbefed"),
    "hair": ("282126", "503a3b", "7c5e5d"),
    "seams": ("89747b", "c1aaae", "ead6d6"),
    "pin": ("b19a9f", "e5d1d1", "fff1ef"),
}


def smooth(t):
    return t*t*(3 - 2*t)


def blend(a, b, t):
    return a + (b - a)*t


def clamp(t):
    return min(1.0, max(0.0, t))


def proportion_transform(ratio):
    old_top = 1.599
    old_chin = old_top*(1 - 1/3.80635)
    chin_shift = old_top/3.80635 - (old_top-.012)/ratio
    landmarks = ((0., 0.), (.079, 0.), (.439, .70), (.778, 1.20),
                 (.808, 1.18), (1.095, .82), (old_chin, 1.0), (old_top, 0.0))

    def transform(point):
        co = rig.remap(point)
        i = next((i for i in range(1, len(landmarks)) if co.z <= landmarks[i][0]), len(landmarks) - 1)
        a, wa = landmarks[i-1]
        b, wb = landmarks[i]
        head = smooth(clamp((co.z - 1.03)/(old_chin - 1.03)))
        width = blend(1., 1. - .47*(1. - 3.80635/ratio), head)
        return Vector((co.x*width, co.y*width, co.z + chin_shift*blend(wa, wb, (co.z-a)/(b-a))))

    return transform


def accessory_controls():
    bpy.context.view_layer.objects.active = RIG
    bpy.ops.object.mode_set(mode="EDIT")
    bones = RIG.data.edit_bones
    head = bones["J_Bip_C_Head"]
    for label, prefix, length in (("Beret", "beret", .055), ("Ponytail", "half ponytail strand", .08)):
        vertices = [v.co for ob in rig.MODEL if ob.name.startswith(prefix) for v in ob.data.vertices]
        xs = [v.x for v in vertices]
        ys = [v.y for v in vertices]
        zs = [v.z for v in vertices]
        if label == "Beret":
            pivot = Vector(((min(xs)+max(xs))*.5, (min(ys)+max(ys))*.5, min(zs)+.035))
            axis = Vector((0, 0, 1))
        else:
            pivot = Vector(((min(xs)+max(xs))*.5, max(ys)-.035, max(zs)-.014))
            axis = Vector((0, -.55, -.83)).normalized()
        attach = bones.new("G01_" + label)
        attach.head, attach.tail, attach.parent = pivot, pivot + axis*length, head
        tip = bones.new("G01_" + label + "Tip")
        tip.head, tip.tail, tip.parent = attach.tail, attach.tail + axis*length*.7, attach
    bpy.ops.object.mode_set(mode="OBJECT")

    for obj in rig.MODEL:
        if obj.name.startswith("beret"):
            label = "Beret"
        elif obj.name.startswith(("half ponytail strand", "ponytail fine strand")):
            label = "Ponytail"
        else:
            continue
        main = RIG.data.bones["G01_" + label]
        axis = (main.tail_local-main.head_local).normalized()
        for modifier in obj.modifiers:
            if modifier.type == "ARMATURE":
                modifier.object = RIG
        for group in list(obj.vertex_groups):
            obj.vertex_groups.remove(group)
        base = obj.vertex_groups.new(name=main.name)
        tip = obj.vertex_groups.new(name=main.name + "Tip")
        for vert in obj.data.vertices:
            weight = .75*smooth(clamp((vert.co-main.head_local).dot(axis)/main.length))
            base.add([vert.index], 1-weight, "REPLACE")
            if weight > 0:
                tip.add([vert.index], weight, "REPLACE")
    rig.update()


def refine_silhouette():
    hair = bpy.data.objects["Hair001"]
    for vert in hair.data.vertices:
        co = vert.co
        # Expose the profile eye under the near temple while keeping the fringe.
        side = smooth(clamp((co.x-.045)/.075))
        fringe = smooth(clamp((co.y-.026)/.090))
        co.y -= .051*side*fringe*math.exp(-((co.z-1.41)/.115)**4)
    for name in ("beret brim", "beret crown"):
        mesh = bpy.data.objects[name].data
        center = sum((v.co for v in mesh.vertices), Vector())/len(mesh.vertices)
        for vert in mesh.vertices:
            vec = vert.co-center
            angle = math.atan2(vec.y, vec.x)
            radius = clamp(vec.xy.length/.16)
            top = smooth(clamp((vec.z+.028)/.075))
            vert.co.z += (math.sin(3*angle+.7)*.009 + math.sin(5*angle)*.005)*radius*top
        mesh.update()
    hair.data.update()


def color(hex_value):
    rgb = [int(hex_value[i:i+2], 16)/255 for i in (0, 2, 4)]
    return (*(x/12.92 if x < .04045 else ((x+.055)/1.055)**2.4 for x in rgb), 1.)


def ramp(nodes, colors, positions):
    node = nodes.new("ShaderNodeValToRGB")
    node.color_ramp.interpolation = "EASE"
    for index, (value, position) in enumerate(zip(colors, positions, strict=True)):
        element = node.color_ramp.elements[index] if index < 2 else node.color_ramp.elements.new(position)
        element.position = position
        element.color = color(value)
    return node


def painted_material(material, palette, texture=None):
    tree = material.node_tree
    nodes, links = tree.nodes, tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (900, 120)
    diffuse = nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs["Color"].default_value = (1., 1., 1., 1.)
    diffuse.location = (-850, 280)
    lighting = nodes.new("ShaderNodeShaderToRGB")
    lighting.location = (-650, 280)
    links.new(diffuse.outputs[0], lighting.inputs[0])
    tones = ramp(nodes, PALETTES[palette], (.035, .54, 1.))
    tones.label = "G01 v5 warm light / midtone / shadow"
    tones.location = (-430, 280)
    links.new(lighting.outputs["Color"], tones.inputs[0])
    surface_color = tones.outputs[0]

    if texture:
        image = nodes.new("ShaderNodeTexImage")
        image.image, image.location = texture, (-680, -170)
        detail = nodes.new("ShaderNodeMixRGB")
        detail.blend_type, detail.location = "MULTIPLY", (-145, 220)
        detail.label = "Existing brush and UV detail"
        detail.inputs[0].default_value = .32 if palette == "hair" else .19
        links.new(surface_color, detail.inputs[1])
        links.new(image.outputs["Color"], detail.inputs[2])
        surface_color = detail.outputs[0]

    if palette in ("hair", "blouse", "skirt", "hat"):
        coords = nodes.new("ShaderNodeTexCoord")
        coords.location = (-885, -430)
        direction = nodes.new("ShaderNodeVectorMath")
        direction.operation, direction.location = "MULTIPLY", (-685, -435)
        direction.inputs[1].default_value = (5.6, 4.2, .47) if palette == "hair" else (2.1, 2.4, 1.0)
        links.new(coords.outputs["Object"], direction.inputs[0])
        texture_noise = nodes.new("ShaderNodeTexNoise")
        texture_noise.location = (-450, -580)
        texture_noise.inputs["Scale"].default_value = 17.0
        texture_noise.inputs["Detail"].default_value = 2.0
        links.new(direction.outputs[0], texture_noise.inputs["Vector"])
        grain = nodes.new("ShaderNodeMixRGB")
        grain.blend_type, grain.location = "MULTIPLY", (-125, 45)
        grain.label = "Subtle directional pigment variation"
        grain.inputs[0].default_value = .19 if palette == "hair" else .105
        links.new(surface_color, grain.inputs[1])
        links.new(texture_noise.outputs["Fac"], grain.inputs[2])
        surface_color = grain.outputs[0]

    if palette == "skirt":
        pleat = nodes.new("ShaderNodeAttribute")
        pleat.attribute_name = "G01_pleat_shadow"
        pleat.location = (-450, -800)
        folds = nodes.new("ShaderNodeMixRGB")
        folds.blend_type, folds.location = "MULTIPLY", (-85, -10)
        folds.label = "Painted cloth-fold shadow"
        folds.inputs[2].default_value = (.78, .73, .76, 1.)
        links.new(pleat.outputs["Fac"], folds.inputs[0])
        links.new(surface_color, folds.inputs[1])
        surface_color = folds.outputs[0]

    far = nodes.new("ShaderNodeAttribute")
    far.attribute_name = "G01_far_limb"
    far.location = (-430, -410)
    shadow = nodes.new("ShaderNodeMixRGB")
    shadow.blend_type, shadow.location = "MULTIPLY", (65, 220)
    shadow.label = "Far arm and leg, about 10% lower display luminance"
    shadow.inputs[2].default_value = (.79, .77, .78, 1)
    links.new(far.outputs["Fac"], shadow.inputs[0])
    links.new(surface_color, shadow.inputs[1])

    fresnel = nodes.new("ShaderNodeFresnel")
    fresnel.location = (-120, -190)
    fresnel.inputs["IOR"].default_value = 1.20
    edge = nodes.new("ShaderNodeMapRange")
    edge.location = (65, -125)
    edge.inputs["From Min"].default_value = .52
    edge.inputs["To Max"].default_value = .60
    links.new(fresnel.outputs[0], edge.inputs["Value"])
    ink = nodes.new("ShaderNodeMixRGB")
    ink.location = (285, 225)
    ink.label = "Soft, narrow warm-brown edge"
    ink.inputs[2].default_value = color("715453" if palette != "hair" else "302428")
    links.new(edge.outputs[0], ink.inputs[0])
    links.new(shadow.outputs[0], ink.inputs[1])
    emission = nodes.new("ShaderNodeEmission")
    emission.location = (505, 220)
    links.new(ink.outputs[0], emission.inputs[0])
    if texture:
        alpha = nodes.new("ShaderNodeMixShader")
        alpha.location = (705, 120)
        clear = nodes.new("ShaderNodeBsdfTransparent")
        clear.location = (500, -10)
        links.new(image.outputs["Alpha"], alpha.inputs[0])
        links.new(clear.outputs[0], alpha.inputs[1])
        links.new(emission.outputs[0], alpha.inputs[2])
        links.new(alpha.outputs[0], output.inputs[0])
    else:
        links.new(emission.outputs[0], output.inputs[0])


def style_character():
    far_groups = {g.index for g in BODY.vertex_groups if g.name.startswith("J_Bip_L_")
                  and any(n in g.name for n in ("Leg", "Foot", "Toe", "Arm", "Hand", "Finger"))}
    attribute = BODY.data.attributes.new("G01_far_limb", "FLOAT", "POINT")
    limb_attribute = BODY.data.attributes.new("G01_limb_weight", "FLOAT", "POINT")
    folds = BODY.data.attributes.new("G01_pleat_shadow", "FLOAT", "POINT")
    near_names = {BODY.vertex_groups[i].name.replace("_L_", "_R_") for i in far_groups}
    near_groups = {g.index for g in BODY.vertex_groups if g.name in near_names}
    for vert in BODY.data.vertices:
        influence = sum(link.weight for link in vert.groups if link.group in far_groups)
        attribute.data[vert.index].value = smooth(clamp(influence))
        limb_attribute.data[vert.index].value = smooth(clamp(
            influence + sum(link.weight for link in vert.groups if link.group in near_groups)))
        angle = math.atan2(vert.co.y, vert.co.x)
        hem = smooth(clamp((.92-vert.co.z)/.23))
        folds.data[vert.index].value = hem*(.5+.5*math.cos(16*angle+.9))**2
    groups = {
        "00_SKIN": "skin", "Tops": "blouse", "Bottoms": "skirt", "Shoes": "shoes",
        "AccessoryNeck": "blouse", "_HAIR": "hair", "Ponytail": "hair", "Hair tie": "hair",
        "Beret": "hat", "stitch": "seams", "hairpin": "pin",
    }
    for material in {m for obj in rig.MODEL for m in obj.data.materials}:
        palette = next((group for key, group in groups.items() if key in material.name), None)
        if palette:
            texture = next((n.image for n in material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image), None)
            painted_material(material, palette, texture)
            material["g01_palette"] = palette


def add_light(name, location, energy, radius, tint):
    light = bpy.data.lights.new(name, "AREA")
    light.energy, light.shape, light.size, light.color = energy, "DISK", radius, tint
    obj = bpy.data.objects.new(name, light)
    SCENE.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (Vector((0, 0, .85))-obj.location).to_track_quat("-Z", "Y").to_euler()


def configure_camera(geometry):
    camera = bpy.data.objects["CharacterCamera"]
    SCENE.camera = camera
    camera.data.type, camera.data.ortho_scale = "ORTHO", rig.ORTHO_SIZE
    for obj in list(SCENE.objects):
        if obj.type == "LIGHT":
            bpy.data.objects.remove(obj, do_unlink=True)
    add_light("Large warm key", (3.1, 2.1, 4.8), 315, 4.0, (1., .88, .84))
    add_light("Warm bounce", (2.3, -3.1, 1.9), 88, 3.6, (1., .92, .91))
    add_light("Soft back light", (-3.3, -.8, 3.7), 170, 3.3, (1., .95, .94))
    SCENE.render.engine = "BLENDER_EEVEE"
    SCENE.eevee.taa_render_samples = 24
    SCENE.view_settings.view_transform = "Standard"
    SCENE.view_settings.look = "None"
    SCENE.render.resolution_x = SCENE.render.resolution_y = SIZE
    SCENE.render.resolution_percentage = 100
    SCENE.render.film_transparent = True
    SCENE.render.image_settings.file_format = "PNG"
    SCENE.render.image_settings.color_mode = "RGBA"
    SCENE.render.fps = FPS
    rig.SIZE = SIZE
    rig.set_view(camera, geometry["camera_basis_godot"])
    return camera


def foot_track(phase, side):
    offset = 0. if side == "L" else .5
    p = (phase + offset) % 1
    y, lift, pitch = rig.swing_track(p)
    return y, lift, .73*pitch, p < rig.STANCE


def start_pose(t):
    distance = START_TRAVEL*smooth(t) - SPEED*TRANSITION_TIME*t*t*(1-t)
    reach = START_TRAVEL + foot_track(0., "L")[0]
    feet = {
        "L": (reach*smooth(t)-distance, .080*math.sin(math.pi*t)**2, 0., t == 0. or t == 1.),
        "R": (-distance, 0., 0., True),
    }
    return feet, distance, 0., smooth(t)


def stop_plan(phase):
    initial = {side: foot_track(phase, side) for side in SIDES}
    support = max((s for s in SIDES if initial[s][3]), key=lambda s: initial[s][0])
    other = next(side for side in SIDES if side != support)
    if initial[support][0] >= .108:
        return initial, support, other, initial[support][0], 0.
    return initial, other, support, .164, .46


def stop_pose(phase, t):
    initial, front, back, travel, contact = stop_plan(phase)
    distance = travel*(1-(1-t)**(SPEED*TRANSITION_TIME/travel))
    feet = {}
    for side, begins, ends in ((front, 0., contact), (back, max(.12 if initial[back][3] else 0., contact), 1.)):
        y, lift, pitch, _ = initial[side]
        u = clamp((t-begins)/(ends-begins)) if ends > begins else 1.
        additional_lift = .060 if side == back else .042
        feet[side] = (blend(y, travel, smooth(u))-distance,
                      lift*(1-smooth(u)) + additional_lift*math.sin(math.pi*u)**2,
                      pitch*(1-smooth(u)), (u == 1. or (u == 0. and initial[side][3])))
    return feet, distance, phase, 1-smooth(t)


def walk_pose(phase):
    return {s: foot_track(phase, s) for s in SIDES}, STRIDE*phase, phase, 1.


def secondary_motion(phase, amount, secondary):
    for bone in secondary:
        name = bone.name
        if "Skirt" in name:
            side = 0. if "_L_" in name else .5
            sway = math.sin(math.tau*(phase+side-1.25/FPS))
            flare = math.sin(2*math.tau*(phase-1.6/FPS))
            if name.endswith("_end"):
                bone.rotation_quaternion = Matrix.Rotation(.038*flare*amount, 3, "X").to_quaternion()
                continue
            lift = -.10 if "Front" in name else .075 if "Back" in name else 0.
            orient = Matrix.Rotation((lift + .15*sway)*amount, 3, "X")
            # Keep the waist anchored to the pelvis as the legs drive the pleats below it.
            hips = rig.center_bone("Hips")
            rest_delta = bone.bone.head_local - hips.bone.head_local
            rig.set_rotation(bone, orient, hips.head + rest_delta)
        else:
            delay = 1.7/FPS if name.endswith("Tip") or bone.parent.name.startswith("HairJoint") else 1.1/FPS
            wave = math.sin(2*math.tau*(phase-delay))
            amplitude = .018 if "Beret" in name else .073 if "Ponytail" in name else .040
            axis_local = bone.bone.matrix_local.to_3x3().inverted() @ Vector((1, 0, 0))
            bone.rotation_quaternion = Matrix.Rotation(amount*amplitude*wave, 3, axis_local).to_quaternion()
    rig.update()


def apply_pose(record, sole_offsets, secondary):
    tracks, _, phase, amount = record
    hips = rig.center_bone("Hips")
    # Two low contact positions and two higher passing positions per cycle.
    drop = blend(-.012, -.084 + .036*math.sin(math.tau*phase)**2, amount)
    rig.set_rotation(hips, rig.IDENTITY, hips.bone.head_local + rig.UP*drop)
    rig.set_rotation(rig.center_bone("Spine"), Matrix.Rotation(-.055*amount, 3, "X"))
    rig.set_rotation(rig.center_bone("Head"), Matrix.Rotation(.021*amount*math.cos(2*math.tau*phase), 3, "X"))
    for side, offset, sign in (("L", 0., -1.), ("R", .5, 1.)):
        thigh, shin, foot = (rig.limb(side, k) for k in ("UpperLeg", "LowerLeg", "Foot"))
        upper, lower, hand = (rig.limb(side, k) for k in ("UpperArm", "LowerArm", "Hand"))
        advance, lift, pitch, _ = tracks[side]
        foot_rotation = Matrix.Rotation(pitch, 3, "X")
        shoe_floor = min((foot_rotation @ vertex).z for vertex in sole_offsets[side])
        shoe_zero = foot.bone.head_local.z + shoe_floor
        target = foot.bone.head_local + Vector((sign*.025, advance, lift - shoe_zero + .0014))
        rig.solve_limb(thigh, shin, foot, target, rig.FRONT + Vector((sign*.10, 0, 0)))
        rig.set_rotation(foot, foot_rotation)
        sway = -math.cos(math.tau*(phase+offset))*amount
        reach = (hand.bone.head_local - upper.bone.head_local).length
        wrist = upper.head + Vector((sign*(.039+.010*amount), .132*sway, -reach*.91 + .031*sway*sway))
        rig.solve_limb(upper, lower, hand, wrist, Vector((sign*.28, -1, 0)))
        rig.set_rotation(hand, Matrix.Rotation(sign*math.pi*.37 + .18*sway, 3, "Y"))
    secondary_motion(phase, amount, secondary)


def neutral_pose():
    return {s: (0., 0., 0., True) for s in SIDES}, 0., 0., 0.


def frame_info(path, camera, pose):
    tracks, distance, _, _ = pose
    result = {"file": path, "sha256": rig.sha(rig.OUT/path), "root_world_x": distance,
              "duration_seconds": 1/FPS, "feet": {}}
    for side in SIDES:
        ankle = rig.limb(side, "Foot").head.copy()
        result["feet"][side] = {"supported": tracks[side][3], "ankle_pixel": rig.pixel(camera, ankle),
                                "ankle_world": list(ankle + rig.FRONT*distance)}
    return result


def write_frame(path):
    target = rig.OUT/path
    target.parent.mkdir(parents=True, exist_ok=True)
    SCENE.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)


def render_visible_layers(path):
    """Encode visible skirt, near limb and far limb coverage in RGB, respectively."""
    originals = []
    replacements = {}
    try:
        for obj in rig.MODEL:
            for slot in obj.material_slots:
                material = slot.material
                if material not in replacements:
                    mask = material.copy()
                    replacements[material] = mask
                    mask.name = "Visible layer " + material.name
                    nodes, links = mask.node_tree.nodes, mask.node_tree.links
                    colored = next((n for n in nodes if n.type == "EMISSION"), None)
                    palette = mask.get("g01_palette", "")
                    if colored is None:
                        surface = next(n for n in nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"]
                        image = next((n for n in nodes if n.type == "TEX_IMAGE"), None)
                        colored = nodes.new("ShaderNodeEmission")
                        if image is None:
                            links.new(colored.outputs[0], surface)
                        else:
                            cutout = nodes.new("ShaderNodeMixShader")
                            clear = nodes.new("ShaderNodeBsdfTransparent")
                            links.new(image.outputs["Alpha"], cutout.inputs[0])
                            links.new(clear.outputs[0], cutout.inputs[1])
                            links.new(colored.outputs[0], cutout.inputs[2])
                            links.new(cutout.outputs[0], surface)
                    destination = colored.inputs[0]
                    for old in list(destination.links):
                        links.remove(old)
                    if palette in ("skirt", "seams"):
                        destination.default_value = (1., 0., 0., 1.)
                    elif palette in ("skin", "shoes", "blouse"):
                        far = nodes.new("ShaderNodeAttribute")
                        far.attribute_name = "G01_far_limb"
                        limb = nodes.new("ShaderNodeAttribute")
                        limb.attribute_name = "G01_limb_weight"
                        subtract = nodes.new("ShaderNodeMath")
                        subtract.operation = "SUBTRACT"
                        subtract.use_clamp = True
                        links.new(limb.outputs["Fac"], subtract.inputs[0])
                        links.new(far.outputs["Fac"], subtract.inputs[1])
                        channels = nodes.new("ShaderNodeCombineColor")
                        links.new(subtract.outputs[0], channels.inputs["Green"])
                        links.new(far.outputs["Fac"], channels.inputs["Blue"])
                        links.new(channels.outputs[0], destination)
                    else:
                        destination.default_value = (0., 0., 0., 1.)
                originals.append((slot, material))
                slot.material = replacements[material]
        write_frame(path)
    finally:
        for slot, material in originals:
            slot.material = material
        for material in replacements.values():
            bpy.data.materials.remove(material)


def position_stats(camera):
    face = bpy.data.objects["Face"].evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    top = max(v.co.z for v in face.vertices)
    chin = min(v.co.z for v in face.vertices)
    top_pixel = rig.pixel(camera, Vector((0, 0, top)))[1]
    ground_pixel = rig.pixel(camera, Vector())[1]
    return {"head_ratio": top/(top-chin), "standing_top_world": top,
            "normal_reference_height_px": (ground_pixel-top_pixel)/SIZE*rig.ORTHO_SIZE*600/23}


def audit_clip(poses, solver, shoe_vertices, samples):
    previous = {}
    max_drift = max_height = 0.
    lowest = math.inf
    for index in range(samples+1):
        pose = poses(index/samples)
        solver(pose)
        tracks, move, _, _ = pose
        mesh = BODY.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        for side in SIDES:
            shoe = min(mesh.vertices[i].co.z for i in shoe_vertices[side])
            lowest = min(lowest, shoe)
            if tracks[side][3]:
                foot = rig.limb(side, "Foot").head.copy() + rig.FRONT*move
                max_drift = max(max_drift, (foot - previous.setdefault(side, foot)).length)
                max_height = max(max_height, abs(shoe))
            else:
                previous.pop(side, None)
    return {"support_max_drift_world": max_drift, "support_max_sole_height_world": max_height,
            "minimum_shoe_height_world": lowest, "evaluated_samples": samples+1}


def render_clip(name, count, path, poses, solver, camera, secondary, first_frame=None):
    action = rig.key_action(name, count+1, lambda i: solver(poses(i/count)), secondary)
    frames = []
    for index in range(count):
        rig.display_action(action, 1+index)
        file = f"{path}/{index:02}.png"
        if index == 0 and first_frame:
            file = first_frame["file"]
        else:
            write_frame(file)
        frames.append(frame_info(file, camera, poses(index/count)))
    return action, frames


def main():
    args = sys.argv[sys.argv.index("--")+1:]
    ratio = float(args[args.index("--ratio")+1]) if "--ratio" in args else 4.65
    preview = "--preview" in args
    rig.OUT.mkdir(parents=True, exist_ok=True)
    geometry = json.loads(GEOMETRY.read_text(encoding="utf-8"))
    rig.adapt_bind(proportion_transform(ratio))
    refine_silhouette()
    accessory_controls()
    style_character()
    camera = configure_camera(geometry)
    shoe_vertices = {side: rig.foot_vertices(side) for side in SIDES}
    sole_offsets = {side: [BODY.data.vertices[i].co - rig.limb(side, "Foot").bone.head_local
                           for i in shoe_vertices[side]] for side in SIDES}
    secondary = [b for b in RIG.pose.bones if b.name.startswith(("HairJoint", "G01_")) or "Skirt" in b.name]

    def solver(record):
        rig.reset()
        apply_pose(record, sole_offsets, secondary)

    solver(neutral_pose())
    standing = position_stats(camera)
    print("PROPORTIONS", standing, flush=True)
    write_frame("stand.png")
    solver(walk_pose(4/FPS))
    write_frame("passing.png")
    if preview:
        return
    render_visible_layers("review/visible-layers.png")

    manifest = {
        "version": 1, "direction": "E", "fps": FPS, "stride_world": STRIDE, "cycle_seconds": 1.,
        "speed_world_per_second": SPEED, "transition_seconds": TRANSITION_TIME,
        "camera": {"canvas": [SIZE, SIZE], "ground_root_pixel": rig.pixel(camera, Vector()),
                   "vertical_span_world": rig.ORTHO_SIZE, "normal_camera_world_height": geometry["camera_size"]},
        "standing": standing,
        "source_sha256": rig.sha(rig.SOURCE), "g01_reference_sha256": rig.sha(BOARD),
        "layer_review": {"file": "review/visible-layers.png", "red": "skirt and seams",
                         "green": "near limbs", "blue": "far limbs", "walk_frame": 4},
        "stand": {}, "start": {}, "walk": [], "stops": [], "contact_audit": {},
    }
    stand = rig.key_action("G01_painted_stand_E", 1, lambda _: solver(neutral_pose()), secondary)
    rig.display_action(stand)
    manifest["stand"] = frame_info("stand.png", camera, neutral_pose())
    walk, manifest["walk"] = render_clip("G01_painted_walk_E", FPS, "walk", walk_pose, solver, camera, secondary)
    _, start = render_clip("G01_painted_start_E", TRANSITION_FRAMES, "start", start_pose, solver, camera,
                           secondary, manifest["stand"])
    manifest["start"] = {"distance": START_TRAVEL, "frames": start}
    for index, frame in enumerate(manifest["walk"]):
        phase = index/FPS
        poses = lambda t: stop_pose(phase, t)
        _, stop = render_clip(f"G01_painted_stop_E_{index:02}", TRANSITION_FRAMES, f"stops/{index:02}",
                              poses, solver, camera, secondary, frame)
        _, _, _, distance, _ = stop_plan(phase)
        manifest["stops"].append({"entry_frame": index, "distance": distance, "frames": stop})

    RIG.animation_data.action = None
    manifest["contact_audit"]["walk"] = audit_clip(walk_pose, solver, shoe_vertices, 120)
    manifest["contact_audit"]["start"] = audit_clip(start_pose, solver, shoe_vertices, 40)
    manifest["contact_audit"]["stops"] = [
        audit_clip(lambda t: stop_pose(i/FPS, t), solver, shoe_vertices, 40) for i in range(FPS)
    ]
    print("CONTACTS", manifest["contact_audit"], flush=True)
    rig.display_action(walk)
    SCENE.frame_start, SCENE.frame_end = 1, FPS
    SCENE.render.filepath = "//walk/"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(rig.OUT/"g01-painted-walk-E.blend"))
    manifest["blend_sha256"] = rig.sha(rig.OUT/"g01-painted-walk-E.blend")
    (rig.OUT/"manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
