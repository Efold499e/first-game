"""Deterministic cloth clearance for the G01 render poses."""

from collections import defaultdict

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from connect_refined_idle import rig


class SkirtClearance:
    def __init__(self):
        source = rig.BODY.data
        materials = {i: mat.get("g01_palette") for i, mat in enumerate(source.materials)}
        weights = {g.index for g in rig.BODY.vertex_groups
                   if g.name.startswith(("J_Bip_L_", "J_Bip_R_"))
                   and ("UpperLeg" in g.name or "LowerLeg" in g.name)}
        leg_vertices = {v.index for v in source.vertices
                        if sum(w.weight for w in v.groups if w.group in weights) > .18}
        self.shell = [tuple(p.vertices) for p in source.polygons if materials[p.material_index] == "skirt"]
        self.legs = [tuple(p.vertices) for p in source.polygons if materials[p.material_index] == "skin"
                     and any(i in leg_vertices for i in p.vertices)]
        self.adjacent = defaultdict(set)
        for face in self.shell:
            for index, other in zip(face, (*face[1:], face[0]), strict=True):
                self.adjacent[index].add(other)
                self.adjacent[other].add(index)
        # The waist is attached to the torso. Its overlapping inner faces do
        # not belong to the moving part of the skirt.
        self.lower_faces = [face for face in self.shell
                            if sum(source.vertices[i].co.z for i in face)/len(face) < .84]
        self.lower_vertices = {i for face in self.lower_faces for i in face
                               if source.vertices[i].co.z < .858}
        self.ob = bpy.data.objects.new("G01 Cloth Clearance", bpy.data.meshes.new("Cloth Frame"))
        rig.SCENE.collection.objects.link(self.ob)
        self.ob.matrix_world = rig.BODY.matrix_world.copy()
        self.ob.hide_render = True

    def pairs(self, coords, leg_tree):
        pairs = BVHTree.FromPolygons(coords, self.lower_faces).overlap(leg_tree)
        # The underskirt and waist can meet above the part that swings freely.
        limit = rig.center_bone("Hips").head.z-.115
        return [(a, b) for a, b in pairs
                if sum(coords[i].z for i in self.lower_faces[a])/len(self.lower_faces[a]) < limit]

    def solve(self, coords, leg_tree):
        pelvis = rig.center_bone("Hips").head.copy()
        directions = {}
        for i in self.lower_vertices:
            radial = coords[i]-pelvis
            radial.z = 0.
            directions[i] = radial.normalized()
        max_radius = {}
        for i, direction in directions.items():
            point = coords[i]
            # Sample along the cloth plane plus its immediate neighbours to
            # protect the edges of each low-poly panel.
            reached = 0.
            for height in (-.012, 0., .012):
                origin = Vector((pelvis.x, pelvis.y, point.z+height)) + direction*.80
                hit, _, _, _ = leg_tree.ray_cast(origin, -direction, .80)
                if hit is not None:
                    reached = max(reached, (hit-pelvis).dot(direction))
            radius = (point-pelvis).dot(direction)
            max_radius[i] = max(0., reached+.016-radius) if reached else 0.
        spread = max_radius.copy()
        for _ in range(3):
            spread = {i: max(max_radius[i], .76*max((spread.get(j, 0.) for j in self.adjacent[i]),
                                                  default=0.))
                      for i in self.lower_vertices}
        for i, push in spread.items():
            coords[i] += directions[i]*push
        for _ in range(5):
            overlapping = {face for face, _ in self.pairs(coords, leg_tree)}
            if not overlapping:
                break
            touched = {i for face in overlapping for i in self.lower_faces[face] if i in directions}
            for i in touched:
                coords[i] += directions[i]*.014
                spread[i] += .014
        return max(spread.values(), default=0.)

    def prepare(self):
        self.ob.hide_render = True
        rig.BODY.hide_render = False
        graph = bpy.context.evaluated_depsgraph_get()
        evaluated = rig.BODY.evaluated_get(graph)
        coords = [v.co.copy() for v in evaluated.data.vertices]
        tree = BVHTree.FromPolygons(coords, self.legs)
        before = len(self.pairs(coords, tree))
        if not before:
            return {"before": 0, "after": 0, "max_shift": 0.}
        maximum = self.solve(coords, tree)
        after = len(self.pairs(coords, tree))
        mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
        for i in self.lower_vertices:
            mesh.vertices[i].co = coords[i]
        mesh.update()
        old = self.ob.data
        self.ob.data = mesh
        if old is not None:
            bpy.data.meshes.remove(old)
        self.ob.hide_render = False
        rig.BODY.hide_render = True
        return {"before": before, "after": after, "max_shift": maximum}
