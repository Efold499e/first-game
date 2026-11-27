"""Render material-only style candidates on the same G01 poses and cameras."""

import json
import math
import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_painted_walk import color
from connect_refined_idle import WALK_SOURCE, image, rig
from render_eight_way_walk import configure_view, prepare_action


CEL = {
    "skin": ("a87385", "e7a68f", "ffe1c9"),
    "blouse": ("72708d", "ddd5dc", "fff4ed"),
    "skirt": ("605873", "b1909f", "ebbac1"),
    "shoes": ("735567", "b88b95", "e9b1a9"),
    "hat": ("766b82", "e0ccd3", "fff1de"),
    "hair": ("282032", "5b3942", "a26657"),
    "seams": ("574b64", "a17d91", "ce9a9d"),
    "pin": ("9e6b58", "deb58f", "fee6ba"),
}
PAINT = {
    "skin": ("ad6f5c", "df9f85", "faedde"),
    "blouse": ("87716b", "ddc9b9", "fff3dd"),
    "skirt": ("89636e", "c3938c", "efdac6"),
    "shoes": ("82645d", "c69c89", "edd4be"),
    "hat": ("8c726d", "d6b3a1", "ffeece"),
    "hair": ("291f25", "573434", "a46c56"),
    "seams": ("805850", "ba8976", "eac8ae"),
    "pin": ("a66c51", "dcaa75", "ffe9bd"),
}


def edit_materials(palette, cel):
    for material in bpy.data.materials:
        role = material.get("g01_palette")
        if role not in palette:
            continue
        nodes = material.node_tree.nodes
        tones = next(node for node in nodes if node.type == "VALTORGB" and node.label.startswith("G01 v5"))
        stops = tones.color_ramp
        while len(stops.elements) > 2:
            stops.elements.remove(stops.elements[1])
        shadow, mid, light = palette[role]
        stops.elements[0].position = .10 if cel else .06
        stops.elements[0].color = color(shadow)
        stops.elements[1].position = .73 if cel else 1.
        stops.elements[1].color = color(light)
        stops.elements.new(.40 if cel else .62).color = color(mid)
        stops.interpolation = "CONSTANT" if cel else "EASE"
        ink = next(node for node in nodes if node.label == "Soft, narrow warm-brown edge")
        ink.inputs[2].default_value = color(
            ("39272e" if role == "hair" else "604353") if cel else
            ("533631" if role == "hair" else "a57567"))
        edge = ink.inputs[0].links[0].from_node
        edge.inputs["From Min"].default_value = .40 if cel else .54
        edge.inputs["To Max"].default_value = .52 if cel else .70
        for grain in (node for node in nodes if node.label == "Subtle directional pigment variation"):
            grain.inputs[0].default_value = .08 if cel else (.34 if role == "hair" else .23)


def main():
    motion_file = WALK_SOURCE/"idle-integration/manifest.json"
    motion = json.loads(motion_file.read_text(encoding="utf-8"))
    assert rig.sha(bpy.data.filepath) == motion["blend_sha256"]
    camera = rig.SCENE.camera
    east = camera.matrix_world.copy()
    lights = [(o, o.matrix_world.copy()) for o in rig.SCENE.objects if o.type == "LIGHT"]
    old = [v.value for v in rig.BODY.data.attributes["G01_far_limb"].data]
    limbs = [v.value for v in rig.BODY.data.attributes["G01_limb_weight"].data]
    variants = {}
    for style, palette in (("current", None), ("cel", CEL), ("warm-paint", PAINT)):
        if palette:
            edit_materials(palette, style == "cel")
        variants[style] = []
        for heading, angle in (("SE", math.pi/4), ("E", 0.)):
            configure_view(camera, east, lights, old, limbs, angle)
            rig.display_action(prepare_action("G01_Idle_Relaxed_Adapted"), 1)
            variants[style].append(image(f"{style}/{heading}/idle.png"))
            if heading == "E":
                action = prepare_action("G01_Walk_ACCAD_Arms")
                for frame in range(12):
                    rig.display_action(action, frame+1)
                    variants[style].append(image(f"{style}/{heading}/walk-{frame:02}.png"))
    (rig.OUT/"manifest.json").write_text(json.dumps({"source": rig.sha(motion_file), "samples": variants}, indent=2),
                                       encoding="utf-8")


if __name__ == "__main__":
    main()
