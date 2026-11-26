"""Build a static G01 model comparison from the accepted-motion Blender file."""

import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_painted_walk import clamp, color, smooth


OUT = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
SCENE = bpy.context.scene
RIG = bpy.data.objects["Armature"]
HEAD_BONE = "J_Bip_C_Head"
STAND = "G01_painted_stand_E"


def hash_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def action_hash():
    data = []
    for action in sorted(bpy.data.actions, key=lambda a: a.name):
        curves = [
            (curve.data_path, curve.array_index,
             [(list(key.co), list(key.handle_left), list(key.handle_right), key.interpolation)
              for key in curve.keyframe_points])
            for layer in action.layers for strip in layer.strips for bag in strip.channelbags
            for curve in bag.fcurves
        ]
        data.append((action.name, len(action.slots), curves))
    return hashlib.sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()


def look_signature():
    return {
        "camera_transform": [list(row) for row in SCENE.camera.matrix_world],
        "ortho_scale": SCENE.camera.data.ortho_scale,
        "lens": SCENE.camera.data.lens,
        "canvas": [SCENE.render.resolution_x, SCENE.render.resolution_y],
        "view_transform": SCENE.view_settings.view_transform,
        "world_color": list(SCENE.world.color),
        "lights": [(obj.name, [list(row) for row in obj.matrix_world], obj.data.energy,
                    list(obj.data.color), obj.data.size)
                   for obj in SCENE.objects if obj.type == "LIGHT"],
        "pose": [list(row) for bone in RIG.pose.bones for row in bone.matrix],
    }


def render(filename):
    path = OUT / filename
    SCENE.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return {"file": filename, "sha256": hash_file(path)}


def material_vertices(mesh, index):
    return {i for face in mesh.polygons if face.material_index == index for i in face.vertices}


def tint(base, name, multiplier):
    material = base.copy()
    material.name = name
    tree = material.node_tree
    emission = next(node for node in tree.nodes if node.type == "EMISSION")
    original = emission.inputs["Color"].links[0].from_socket
    node = tree.nodes.new("ShaderNodeMixRGB")
    node.blend_type = "MULTIPLY"
    node.inputs[0].default_value = 1.
    node.inputs[2].default_value = (*multiplier, 1.)
    node.location = (emission.location.x - 18, emission.location.y - 410)
    tree.links.new(original, node.inputs[1])
    tree.links.new(node.outputs[0], emission.inputs["Color"])
    return material


def rig_mesh(name, vertices, faces, materials, weight_at, indices=None, gradient=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    for material in materials:
        mesh.materials.append(material)
    for face in mesh.polygons:
        face.use_smooth = True
        if indices is not None:
            face.material_index = indices[face.index]
    obj = bpy.data.objects.new(name, mesh)
    SCENE.collection.objects.link(obj)
    deform = obj.modifiers.new("Existing G01 rig", "ARMATURE")
    deform.object = RIG
    weights = {}
    for i in range(len(vertices)):
        for bone, value in weight_at(i).items():
            if value > 0.:
                if bone not in weights:
                    weights[bone] = obj.vertex_groups.new(name=bone)
                weights[bone].add([i], value, "REPLACE")
    if gradient is not None:
        attribute = mesh.attributes.new("G01_hair_profile", "FLOAT", "POINT")
        for item, value in zip(attribute.data, gradient, strict=True):
            item.value = value
    return obj


def soft_beret():
    original = bpy.data.objects["beret crown"].data.materials[0]
    binding = tint(original, "G01 beret · warm inner band", (.82, .76, .79))
    felt = original.copy()
    felt.name = "G01 beret · soft folds"
    vertices, faces, indices, fold_shadows = [], [], [], []
    count = 72
    # Recover the wrapping silhouette from the reference in the existing head axes.
    # Front is +Y. The larger lobes and the low rear are sculpted into the rings.
    rings = ((.74, -.010), (.81, -.014), (.89, .003), (1.00, .025), (1.035, .047),
             (1.00, .066), (.88, .083), (.65, .091), (.34, .097), (.035, .099))
    for scale, rise in rings:
        for i in range(count):
            angle = math.tau*i/count
            sin, cos = math.sin(angle), math.cos(angle)
            soft_fold = .050*math.sin(3*angle+.5) + .028*math.sin(5*angle+1.1)
            x = scale*.206*(1.+soft_fold)*sin
            y = scale*.183*(1.+soft_fold)*cos
            tilt = y*math.tan(math.radians(21)) + .19*x
            easing = .012*scale**1.6*math.sin(3*angle-.3) + .009*scale*cos
            crown_dent = -.014*math.exp(-((x-.056)/.071)**2-((y+.047)/.082)**2)
            vertices.append((x-.039, y-.056, 1.562+rise+tilt+easing+crown_dent))
            fold = (.5+.5*math.sin(3*angle+4*scale+.60))**3
            rim = math.exp(-((scale-.84)/.24)**2)
            fold_shadows.append(.39*fold*rim+.16*rim*smooth(clamp((.06-rise)/.07)))
    for ring in range(len(rings)-1):
        for i in range(count):
            k = (i+1) % count
            faces.append((ring*count+i, (ring+1)*count+i, (ring+1)*count+k, ring*count+k))
            indices.append(1 if ring < 2 else 0)
    faces.extend((tuple(range(count)), tuple(reversed(range((len(rings)-1)*count, len(rings)*count)))))
    indices.extend((1, 0))

    def weights(index):
        ratio = .48*smooth(clamp((vertices[index][2]-1.61)/.14))
        return {"G01_Beret": 1.-ratio, "G01_BeretTip": ratio}

    beret = rig_mesh("G01 refined beret", vertices, faces, (felt, binding), weights, indices)
    shades = beret.data.attributes.new("G01_felt_folds", "FLOAT", "POINT")
    for item, shade in zip(shades.data, fold_shadows, strict=True):
        item.value = shade
    multiply_attribute(felt, shades.name, (.76, .66, .70), "Subtle felt fold shadows")
    for name in ("beret brim", "beret crown"):
        obj = bpy.data.objects[name]
        obj.hide_render = True
        obj.hide_set(True)
    return beret


def tuck_covered_hair(beret):
    crown = BVHTree.FromPolygons([v.co.copy() for v in beret.data.vertices],
                                 [list(face.vertices) for face in beret.data.polygons])
    hair = bpy.data.objects["Hair001"]
    tucked = 0
    for vertex in hair.data.vertices:
        co = vertex.co
        if co.z < 1.478:
            continue
        top, _, _, _ = crown.ray_cast(Vector((co.x, co.y, 1.90)), Vector((0, 0, -1)), .55)
        if top is not None and co.z > top.z-.010:
            co.z = top.z-.010
            tucked += 1
    hair.data.update()
    return tucked


def soften_profile():
    face = bpy.data.objects["Face"]
    mesh = face.data
    skin = material_vertices(mesh, 7)
    for index in skin:
        co = mesh.vertices[index].co
        front = smooth(clamp((co.y-.129)/.026))
        nose = math.exp(-((co.z-1.344)/.020)**2-((co.x-.0004)/.035)**2)
        chin = math.exp(-((co.z-1.276)/.021)**2-((co.x-.0004)/.074)**2)
        co.y += front*(-.0185*nose+.0035*chin)
        co.z -= .0025*front*nose
    mesh.update()
    normals = [vertex.normal.copy() for vertex in mesh.vertices]
    for i in skin:
        x, y, z = mesh.vertices[i].co
        influence = .56*math.exp(-((abs(x)-.109)/.082)**4-((z-1.349)/.099)**4)
        if y < .019:
            influence *= smooth(clamp((y+.020)/.039))
        ellipsoid = Vector(((x-.0004)/.142**2, (y-.011)/.149**2, (z-1.412)/.177**2)).normalized()
        normals[i] = normals[i].lerp(ellipsoid, influence).normalized()
    mesh.normals_split_custom_set_from_vertices(normals)

    for slot, rgb in ((2, "483135"), (3, "3b292d")):
        nodes = mesh.materials[slot].node_tree.nodes
        tree = mesh.materials[slot].node_tree
        emission = next(n for n in nodes if n.type == "EMISSION")
        emission.inputs["Color"].default_value = color(rgb)
        for link in list(emission.inputs["Color"].links):
            tree.links.remove(link)

    iris = mesh.materials[5].node_tree.nodes.get("Color Ramp")
    stops = iris.color_ramp.elements
    for index, element in enumerate(stops):
        element.color = color(("523a38", "9e7870", "d1a39a")[min(index, 2)])
    mesh.materials[6].node_tree.nodes.get("Emission").inputs["Strength"].default_value = 1.22
    eye_film = set().union(*(material_vertices(mesh, i) for i in (1, 2, 3, 5, 6))) - skin
    for index in eye_film:
        co = mesh.vertices[index].co
        co.x += math.copysign(.0045, co.x)
        co.y += .003
    mesh.update()

    hair = bpy.data.objects["Hair001"]
    for vert in hair.data.vertices:
        co = vert.co
        brow_window = math.exp(-((co.z-1.423)/.073)**4) * smooth(clamp((abs(co.x)-.045)/.058))
        edge = smooth(clamp((co.y-.060)/.072))
        co.y -= .038*brow_window*edge
    hair.data.update()


def cubic(points, t):
    a, b, c, d = map(Vector, points)
    k = 1.-t
    return a*k**3 + b*(3*k*k*t) + c*(3*k*t*t) + d*t**3


def hair_lock(name, controls, material, width, thickness, bone=HEAD_BONE, tip_bone=""):
    vertices, faces, profile = [], [], []
    length, rings = 24, 12
    for step in range(length+1):
        t = step/length
        center = cubic(controls, t)
        tangent = (cubic(controls, min(1., t+.004))-cubic(controls, max(0., t-.004))).normalized()
        face_axis = Vector((1, 0, 0))
        width_axis = tangent.cross(face_axis).normalized()
        outward = width_axis.cross(tangent).normalized()
        taper = max(.025, (.50+.72*math.sin(math.pi*t))*(1.-t**2.1)**.62)
        for i in range(rings):
            theta = math.tau*i/rings
            vertices.append(center+taper*(width_axis*(width*math.cos(theta))+outward*(thickness*math.sin(theta))))
            profile.append(t)
    for step in range(length):
        for i in range(rings):
            j = (i+1) % rings
            faces.append((step*rings+i, (step+1)*rings+i, (step+1)*rings+j, step*rings+j))
    faces.extend((tuple(range(rings)), tuple(reversed(range(length*rings, (length+1)*rings)))))

    def weights(index):
        weight = .70*smooth(clamp((profile[index]-.18)/.82)) if tip_bone else 0.
        return {bone: 1.-weight, **({tip_bone: weight} if tip_bone else {})}

    return rig_mesh(name, vertices, faces, (material,), weights, gradient=profile)


def temples():
    color_base = bpy.data.materials["Ponytail brown"]
    lock_color = tint(color_base, "G01 temple · warm dark", (.90, .86, .87))
    for side, sign in (("near", 1), ("far", -1)):
        points = ((.132, .061, 1.477), (.165, .058, 1.420),
                  (.173, .079, 1.322), (.132, .065, 1.262))
        hair_lock("G01 temple lock " + side, [(x*sign, y, z) for x, y, z in points],
                  lock_color, .020, .011)


def add_hair_gradient(material):
    tree = material.node_tree
    emission = next(n for n in tree.nodes if n.type == "EMISSION")
    existing = emission.inputs["Color"].links[0].from_socket
    attribute = tree.nodes.new("ShaderNodeAttribute")
    attribute.attribute_name = "G01_hair_profile"
    attribute.location = (-460, -960)
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.label = "Soft root, mids and translucent tip"
    ramp.location = (-240, -950)
    ramp.color_ramp.interpolation = "EASE"
    ramp.color_ramp.elements[0].color = (.71, .64, .66, 1.)
    ramp.color_ramp.elements[1].color = (1.04, .92, .89, 1.)
    ramp.color_ramp.elements.new(.54).color = (1.12, 1.04, 1.0, 1.)
    blend_node = tree.nodes.new("ShaderNodeMixRGB")
    blend_node.blend_type = "MULTIPLY"
    blend_node.inputs[0].default_value = 1.
    blend_node.location = (180, -610)
    tree.links.new(attribute.outputs["Fac"], ramp.inputs[0])
    tree.links.new(existing, blend_node.inputs[1])
    tree.links.new(ramp.outputs[0], blend_node.inputs[2])
    tree.links.new(blend_node.outputs[0], emission.inputs["Color"])


def refine_hair():
    base = bpy.data.objects["Hair001"]
    for vert in base.data.vertices:
        co = vert.co
        end = smooth(clamp((1.31-co.z)/.11))
        rear = smooth(clamp((.040-co.y)/.17))
        angle = math.atan2(co.y, co.x)
        lobe = math.sin(angle*11+.6)*.012+math.sin(angle*17)*.006
        co.z += end*rear*.75*lobe
        co.x *= 1.+end*rear*.038*math.sin(8*angle+.3)
    base.data.update()

    raw = bpy.data.materials["Ponytail brown"]
    strands = [
        ((.129, -.025, 1.531), (.173, -.031, 1.474), (.183, -.064, 1.337), (.150, -.045, 1.242)),
        ((.126, -.080, 1.516), (.173, -.096, 1.451), (.167, -.132, 1.337), (.130, -.137, 1.241)),
        ((.096, -.126, 1.501), (.145, -.157, 1.419), (.143, -.175, 1.334), (.100, -.185, 1.255)),
        ((.057, -.165, 1.497), (.082, -.195, 1.443), (.080, -.215, 1.333), (.067, -.215, 1.277)),
    ]
    new_materials = []
    hair_bones = [bone for bone in RIG.data.bones if bone.name.startswith("HairJoint") and bone.parent
                  and bone.head_local.z < 1.47]
    for index, points in enumerate(strands):
        value = (.93, 1.03, .86, .98)[index]
        material = tint(raw, f"G01 back lock {index+1} warm value", (value, value*.975, value*.978))
        new_materials.append(material)
        for side, sign in (("near", 1), ("far", -1)):
            shape = [(x*sign, y, z) for x, y, z in points]
            target = Vector(shape[2])
            follow = min(hair_bones, key=lambda b: (b.head_local-target).length).name
            hair_lock(f"G01 back lock {index+1} {side}", shape, material, .038-index*.004,
                      .009, HEAD_BONE, follow)

    for obj in SCENE.objects:
        if obj.name.startswith(("half ponytail strand", "ponytail fine strand")):
            for vert in obj.data.vertices:
                co = vert.co
                end = smooth(clamp((1.511-co.z)/.067))
                co.y += .015*end
                co.z -= .051*end
                co.x *= 1.+.30*end
            obj.data.update()

    gradient_objects = [base, *(obj for obj in SCENE.objects
                        if obj.name.startswith(("G01 temple lock", "half ponytail strand", "ponytail fine strand")))]
    affected_materials = set(new_materials)
    for obj in gradient_objects:
        if "G01_hair_profile" not in obj.data.attributes:
            attr = obj.data.attributes.new("G01_hair_profile", "FLOAT", "POINT")
            top = max(v.co.z for v in obj.data.vertices)
            bottom = min(v.co.z for v in obj.data.vertices)
            for v in obj.data.vertices:
                attr.data[v.index].value = (top-v.co.z)/(top-bottom)
        affected_materials.update(obj.data.materials)
    for material in affected_materials:
        add_hair_gradient(material)


def gaussian(value, center, width):
    return math.exp(-((value-center)/width)**2)


def multiply_attribute(material, attribute, multiplier, label):
    tree = material.node_tree
    emission = next(node for node in tree.nodes if node.type == "EMISSION")
    source = emission.inputs["Color"].links[0].from_socket
    data = tree.nodes.new("ShaderNodeAttribute")
    data.attribute_name = attribute
    data.location = (-130, -950)
    shade = tree.nodes.new("ShaderNodeMixRGB")
    shade.blend_type = "MULTIPLY"
    shade.label = label
    shade.inputs[2].default_value = (*multiplier, 1.)
    shade.location = (255, -375)
    tree.links.new(data.outputs["Fac"], shade.inputs[0])
    tree.links.new(source, shade.inputs[1])
    tree.links.new(shade.outputs[0], emission.inputs["Color"])


def bake_cloth_occlusion():
    body = bpy.data.objects["Body"]
    data = body.data
    posed = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    points = [v.co.copy() for v in posed.vertices]
    bvh = BVHTree.FromPolygons(points, [list(p.vertices) for p in posed.polygons])
    influence = [0. for point in points]
    for slot in (0, 1, 3, 4):
        for index in material_vertices(data, slot):
            x, y, z = points[index]
            if slot == 1:
                collar = gaussian(z, 1.211, .042)*(1.-smooth(clamp((abs(x)-.080)/.068)))
                cuff = gaussian(z, 1.030, .036)*smooth(clamp((abs(x)-.110)/.061))
                waist = gaussian(z, .912, .024)
                mask = max(collar*.89, cuff*.85, waist*.35)
            elif slot == 3:
                angle = math.atan2(y+.015, x)
                folds = (.5+.5*math.cos(16*angle+.8))**3
                mask = max(gaussian(z, .904, .030)*.89, folds*.48*smooth(clamp((.915-z)/.12)))
            elif slot == 4:
                mask = gaussian(z, .023, .011)*.60
            else:
                mask = gaussian(z, .144, .019)*.36 if abs(x) < .160 else 0.
            influence[index] = max(mask, influence[index])

    attr = data.attributes.new("G01_warm_contact_ao", "FLOAT", "POINT")
    active, samples = 0, 16
    for index, mask in enumerate(influence):
        if mask < .045:
            continue
        normal = posed.vertices[index].normal.normalized()
        tangent = normal.cross(Vector((0, 0, 1)))
        if tangent.length < .02:
            tangent = normal.cross(Vector((0, 1, 0)))
        tangent.normalize()
        bitangent = normal.cross(tangent).normalized()
        occluded = 0.
        for i in range(samples):
            t = (i+.5)/samples
            angle = i*math.pi*(3.-math.sqrt(5.))
            direction = normal*math.sqrt(1.-t) + math.sqrt(t)*(math.cos(angle)*tangent+math.sin(angle)*bitangent)
            _, _, _, distance = bvh.ray_cast(points[index]+normal*.0019, direction, .045)
            if distance is not None:
                occluded += 1.-distance/.045
        attr.data[index].value = mask*(.45+.55*occluded/samples)
        active += 1

    for slot in (0, 1, 3, 4):
        multiply_attribute(data.materials[slot], attr.name, (.56, .46, .49),
                           "Baked short-range occlusion and painted seam accents")
    return {"vertex_count": active, "rays_per_vertex": samples, "radius_world": .045}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    source = bpy.data.filepath
    standing = bpy.data.actions[STAND]
    RIG.animation_data.action = standing
    RIG.animation_data.action_slot = standing.slots[0]
    SCENE.frame_set(1)
    bpy.context.view_layer.update()
    base_signature = look_signature()
    baseline_actions = action_hash()
    before = render("A-original.png")

    beret = soft_beret()
    soften_profile()
    temples()
    tucked = tuck_covered_hair(beret)
    bpy.context.view_layer.update()
    head = render("B-head.png")
    if "--head-only" in sys.argv:
        return

    refine_hair()
    bpy.context.view_layer.update()
    ao = bake_cloth_occlusion()
    bpy.context.view_layer.update()
    full = render("C-head-hair-cloth.png")
    assert look_signature() == base_signature, "camera, light or stand pose drifted"
    assert action_hash() == baseline_actions, "a motion Action was modified"
    bpy.context.preferences.filepaths.save_version = 0
    SCENE.render.filepath = "//C-head-hair-cloth.png"
    target = OUT / "g01-refined-static.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(target))
    details = {
        "source_sha256": hash_file(source),
        "comparison_source_sha256": hash_file(target),
        "action_hash": baseline_actions,
        "locked": base_signature,
        "images": {"original": before, "head": head, "head_hair_cloth": full},
        "ambient_occlusion": ao,
        "hair_vertices_tucked_under_beret": tucked,
    }
    (OUT/"comparison.json").write_text(json.dumps(details, indent=2), encoding="utf-8")
    print(f"REFINED G01 | 3 static renders | {ao['vertex_count']} contact-baked vertices", flush=True)


if __name__ == "__main__":
    main()
