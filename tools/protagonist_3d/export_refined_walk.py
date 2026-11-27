"""Render the refined G01 appearance with the existing E-facing Actions."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_painted_walk import PROJECT, render_visible_layers, rig
from refine_painted_portrait import HEAD_BONE, OUT, RIG, SCENE, action_hash, hash_file, material_vertices, render


PRODUCTION = PROJECT / "output/asset-production"
BASELINE = PRODUCTION / "g01-painted-walk-E"
STATIC_REVIEW = PRODUCTION / "g01-refined-static"


def clip_frames(manifest):
    yield "G01_painted_stand_E", [manifest["stand"]]
    yield "G01_painted_walk_E", manifest["walk"]
    yield "G01_painted_start_E", manifest["start"]["frames"]
    for stop in manifest["stops"]:
        yield f"G01_painted_stop_E_{stop['entry_frame']:02}", stop["frames"]


def hat_protrusion(deps, hair_objects):
    mesh = bpy.data.objects["G01 refined beret"].evaluated_get(deps).data
    crown = BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices],
                                 [list(face.vertices) for face in mesh.polygons])
    count = 0
    maximum = 0.0
    for obj in hair_objects:
        for vertex in obj.evaluated_get(deps).data.vertices:
            p = vertex.co
            if p.z < 1.478:
                continue
            hit, _, _, _ = crown.ray_cast(Vector((p.x, p.y, 1.90)), Vector((0, 0, -1)), .50)
            if hit is not None:
                protrusion = p.z-hit.z
                maximum = max(maximum, protrusion)
                count += protrusion > .002
    return maximum, count


def temple_clearance(deps, face, iris_vertices):
    head = RIG.pose.bones[HEAD_BONE]
    inverse = (head.matrix @ head.bone.matrix_local.inverted()).inverted()
    eyes = face.evaluated_get(deps).data.vertices
    iris = [inverse @ eyes[i].co for i in iris_vertices]
    near = [v for v in iris if v.x > 0]
    z_min, z_max = min(v.z for v in near), max(v.z for v in near)
    strands = bpy.data.objects["G01 temple lock near"].evaluated_get(deps).data.vertices
    posed = [inverse @ v.co for v in strands]
    at_eye = [v.y for v in posed if z_min <= v.z <= z_max]
    return min(v.y for v in near) - max(at_eye)


def main():
    metadata = json.loads((STATIC_REVIEW/"comparison.json").read_text(encoding="utf-8"))
    assert hash_file(Path(bpy.data.filepath)) == metadata["comparison_source_sha256"]
    assert action_hash() == metadata["action_hash"]
    manifest = json.loads((BASELINE/"manifest.json").read_text(encoding="utf-8"))
    manifest["appearance"] = "C portrait with separated back locks and cloth occlusion"
    manifest["motion_manifest_sha256"] = hash_file(BASELINE/"manifest.json")
    manifest["source_sha256"] = metadata["comparison_source_sha256"]
    manifest["action_hash"] = metadata["action_hash"]
    rig.SIZE = manifest["camera"]["canvas"][0]
    camera = SCENE.camera
    assert math.dist(rig.pixel(camera, Vector()), manifest["camera"]["ground_root_pixel"]) < .001
    hair = [ob for ob in SCENE.objects if ob.name == "Hair001" or
            ob.name.startswith(("G01 back lock", "G01 temple lock", "half ponytail strand", "ponytail fine strand"))]
    face = bpy.data.objects["Face"]
    iris = material_vertices(face.data, 5)
    OUT.mkdir(parents=True, exist_ok=True)
    rendered = {}
    probe_rows = []
    max_ankle_error = 0.0
    for name, frames in clip_frames(manifest):
        action = bpy.data.actions[name]
        for index, frame in enumerate(frames):
            rig.display_action(action, 1+index)
            for side in ("L", "R"):
                actual = rig.pixel(camera, rig.limb(side, "Foot").head)
                max_ankle_error = max(max_ankle_error, math.dist(actual, frame["feet"][side]["ankle_pixel"]))
            file = frame["file"]
            if file in rendered:
                frame["sha256"] = rendered[file]
                continue
            (OUT/file).parent.mkdir(parents=True, exist_ok=True)
            rendered[file] = frame["sha256"] = render(file)["sha256"]
            # Sample between exported frames too, as the reopened Blender file is editable.
            peak, count, clearance = 0.0, 0, math.inf
            for offset in (0.0, .5):
                rig.display_action(action, 1+index+offset)
                deps = bpy.context.evaluated_depsgraph_get()
                overlap, vertices = hat_protrusion(deps, hair)
                peak = max(peak, overlap)
                count = max(count, vertices)
                clearance = min(clearance, temple_clearance(deps, face, iris))
            probe_rows.append({"file": file, "crown_vertical_protrusion_world": peak,
                               "hair_vertices_above_crown_by_2mm": count,
                               "temple_to_iris_forward_gap_world": clearance})

    assert max_ankle_error < .001, max_ankle_error
    assert all(row["hair_vertices_above_crown_by_2mm"] == 0 for row in probe_rows), probe_rows
    assert all(row["temple_to_iris_forward_gap_world"] > 0 for row in probe_rows), probe_rows
    (OUT/"review").mkdir(exist_ok=True)
    rig.display_action(bpy.data.actions["G01_painted_walk_E"], 5)
    render_visible_layers(manifest["layer_review"]["file"])
    rig.display_action(bpy.data.actions["G01_painted_walk_E"], 1)
    assert action_hash() == metadata["action_hash"]
    SCENE.render.filepath = "//walk/"
    bpy.context.preferences.filepaths.save_version = 0
    blend = OUT/"g01-refined-walk-E.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    manifest["blend_file"] = blend.name
    manifest["blend_sha256"] = hash_file(blend)
    manifest["appearance_checks"] = {
        "max_ankle_projection_delta_px": max_ankle_error,
        "tested_render_and_half_frames": len(probe_rows)*2,
        "per_frame": probe_rows,
    }
    (OUT/"manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"REFINED WALK | {len(rendered)} unique frames | maximum ankle delta {max_ankle_error:.6f} px", flush=True)


if __name__ == "__main__":
    main()
