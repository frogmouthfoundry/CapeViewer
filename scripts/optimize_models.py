#!/usr/bin/env python3
"""
Optimize the 4 raw 3D models from _refs/3Dmodels/ into lightweight, real-world-scaled,
1024x1024-textured GLB assets in assets/models/ for Blender, RealityKit (USDZ), and Three.js (GLB):
  1. bathroom_sink.glb  (~5k tris, 1024x1024 textures, 0.52m wide, back wall plate at y=0, facing -Y)
  2. toilet.glb         (~4k tris, 1024x1024 textures, 0.38m W x 0.65m D x 0.50m H, back at y=0, facing -Y)
  3. ceiling_lamp.glb   (~3k tris, 1024x1024 textures, flipped bulb-down, 0.40m diam + 35cm black cord, origin at ceiling mount)
  4. kitchen_faucet.glb (cleanly modeled topology ~2.5k tris, smooth brushed chrome arched spring-hose faucet, 0.42m tall, pointing +X)

Run with Blender:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python scripts/optimize_models.py
"""

import math
import os
import subprocess
import tempfile
import bpy
import bmesh
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(ROOT, "_refs", "3Dmodels")
OUT_DIR = os.path.join(ROOT, "assets", "models")
TEX_SIZE = 1024


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def compress_all_images(prefix: str):
    """Resize and JPEG-compress all loaded images in bpy.data.images to <= 1024x1024."""
    os.makedirs(OUT_DIR, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpd:
        for idx, img in enumerate(list(bpy.data.images)):
            if img.size[0] == 0 or img.size[1] == 0:
                continue
            src_png = os.path.join(tmpd, f"{prefix}_{idx}_src.png")
            out_jpg = os.path.join(tmpd, f"{prefix}_{idx}_1024.jpg")
            img.filepath_raw = src_png
            img.file_format = "PNG"
            img.save()
            # Keep normal maps higher quality and PNG-free? JPEG q=90 at 1024x1024 is crisp and tiny!
            is_noncolor = img.colorspace_settings.name != "sRGB"
            q = "92" if is_noncolor else "85"
            subprocess.run(
                [
                    "magick",
                    src_png,
                    "-resize",
                    f"{TEX_SIZE}x{TEX_SIZE}>",
                    "-strip",
                    "-quality",
                    q,
                    out_jpg,
                ],
                check=True,
            )
            # Reload compressed image bytes back into Blender image datablock
            new_img = bpy.data.images.load(out_jpg)
            new_img.colorspace_settings.name = img.colorspace_settings.name
            new_img.pack()
            # Swap references in all material nodes
            for mat in bpy.data.materials:
                if not mat.node_tree:
                    continue
                for node in mat.node_tree.nodes:
                    if node.type == "TEX_IMAGE" and node.image == img:
                        node.image = new_img
            bpy.data.images.remove(img)


def get_world_bounds(objs):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for v in o.bound_box:
            w = o.matrix_world @ Vector(v)
            mins.x = min(mins.x, w.x)
            mins.y = min(mins.y, w.y)
            mins.z = min(mins.z, w.z)
            maxs.x = max(maxs.x, w.x)
            maxs.y = max(maxs.y, w.y)
            maxs.z = max(maxs.z, w.z)
    return mins, maxs


def join_and_decimate(name: str, target_tris: int, smooth: bool = True):
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert objs, f"No mesh objects found for {name}"
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name

    # Remove degenerate doubles & decimate to target triangle budget
    orig_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if orig_tris > target_tris:
        ratio = max(0.02, min(1.0, target_tris / float(orig_tris)))
        mod = obj.modifiers.new("Decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod.name)

    if smooth:
        bpy.ops.object.shade_smooth()
    else:
        bpy.ops.object.shade_flat()

    final_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"  {name}: {orig_tris:,} -> {final_tris:,} tris")
    return obj


def export_glb(objs, out_name: str):
    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, out_name)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
    )
    sz = os.path.getsize(out_path) / 1024.0
    print(f"  Saved {out_path} ({sz:.0f} KB)")


def optimize_bathroom_sink():
    print("Optimizing bathroom-sink.glb...")
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(RAW_DIR, "bathroom-sink.glb"))
    obj = join_and_decimate("BathroomSink_Mesh", target_tris=5500, smooth=True)
    compress_all_images("bsink")

    # Inspect orientation: from our render, raw_bbox=(1.161 X, 0.648 Y, 0.697 Z)
    # Wall-mounted faucet plate is on the +Y (back) side, bowl opens toward -Y (front)!
    mins, maxs = get_world_bounds([obj])
    size = maxs - mins
    # Scale uniformly so bowl width (X) = 0.52m (gives depth ~0.29m, height ~0.31m)
    s = 0.52 / size.x
    obj.scale = (s, s, s)
    bpy.context.view_layer.update()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Shift so X is centered at 0, back wall plate (max Y) sits at y = 0.0, bottom of bowl (min Z) sits at z = 0.0
    mins, maxs = get_world_bounds([obj])
    obj.location = (-(mins.x + maxs.x) * 0.5, -maxs.y, -mins.z)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    mins, maxs = get_world_bounds([obj])
    print(f"  BathroomSink final bounds: min={tuple(round(v,3) for v in mins)} max={tuple(round(v,3) for v in maxs)}")
    export_glb([obj], "bathroom_sink.glb")


def optimize_toilet():
    print("Optimizing toilet.glb...")
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(RAW_DIR, "toilet.glb"))
    obj = join_and_decimate("Toilet_Mesh", target_tris=4000, smooth=True)
    compress_all_images("toilet")

    # Raw bbox: X=0.854 (front-to-back length!), Y=0.485 (width!), Z=0.918 (height)
    # Rotate +90 deg around Z so front-to-back runs along Y (back at +Y=0, front at -Y) and width along X!
    # Check which end of X is the flat back vs curved front by sampling vertex X spread near top (z > 0.7)
    verts = [v.co for v in obj.data.vertices]
    # Rotate -90 deg so +X -> -Y (let's check front/back by comparing Y-width at min X vs max X)
    mins, maxs = get_world_bounds([obj])
    x_lo_w = max(v.y for v in verts if v.x < mins.x + 0.15) - min(v.y for v in verts if v.x < mins.x + 0.15)
    x_hi_w = max(v.y for v in verts if v.x > maxs.x - 0.15) - min(v.y for v in verts if v.x > maxs.x - 0.15)
    # Back of toilet is wider/flatter than rounded front nose!
    # We want the wider back at +Y (y=0) and front pointing toward -Y!
    if x_hi_w >= x_lo_w:
        # +X is back -> rotate +90 deg around Z maps +X to +Y!
        obj.rotation_euler = (0.0, 0.0, math.pi * 0.5)
    else:
        # -X is back -> rotate -90 deg around Z maps -X to +Y!
        obj.rotation_euler = (0.0, 0.0, -math.pi * 0.5)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    mins, maxs = get_world_bounds([obj])
    size = maxs - mins
    # Real-world modern sleek tankless toilet: 0.38m wide (X) x 0.65m deep (Y) x 0.48m tall (Z)
    obj.scale = (0.38 / size.x, 0.65 / size.y, 0.48 / size.z)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    mins, maxs = get_world_bounds([obj])
    # Center X=0, back flush at Y=0, floor base at Z=0
    obj.location = (-(mins.x + maxs.x) * 0.5, -maxs.y, -mins.z)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    mins, maxs = get_world_bounds([obj])
    print(f"  Toilet final bounds: min={tuple(round(v,3) for v in mins)} max={tuple(round(v,3) for v in maxs)}")
    export_glb([obj], "toilet.glb")


def optimize_ceiling_lamp():
    print("Optimizing ceilinglamp.glb...")
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(RAW_DIR, "ceilinglamp.glb"))
    # Preserve crisp faceted geometric shade look with flat shading!
    lamp = join_and_decimate("CeilingLamp_Shade", target_tris=3200, smooth=False)
    compress_all_images("lamp")

    # Flip 180 deg around X so the open bulb side faces DOWN (-Z)
    lamp.rotation_euler = (math.pi, 0.0, 0.0)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Scale uniformly to 40 cm (0.40 m) diameter
    mins, maxs = get_world_bounds([lamp])
    size = maxs - mins
    s = 0.40 / max(size.x, size.y)
    lamp.scale = (s, s, s)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Position so top of shade hangs 35 cm (0.35 m) below ceiling mount origin (z = 0)!
    mins, maxs = get_world_bounds([lamp])
    cord_len = 0.35
    lamp.location = (-(mins.x + maxs.x) * 0.5, -(mins.y + maxs.y) * 0.5, -cord_len - maxs.z)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    shade_mins, shade_maxs = get_world_bounds([lamp])

    # Create black matte material for 35cm cord + ceiling canopy + warm emissive bulb inside
    mat_black = bpy.data.materials.new("Mat_LampCordBlack")
    mat_black.use_nodes = True
    bsdf_b = mat_black.node_tree.nodes.get("Principled BSDF")
    bsdf_b.inputs["Base Color"].default_value = (0.04, 0.04, 0.045, 1.0)
    bsdf_b.inputs["Roughness"].default_value = 0.55

    mat_bulb = bpy.data.materials.new("Mat_LampBulbWarm")
    mat_bulb.use_nodes = True
    bsdf_e = mat_bulb.node_tree.nodes.get("Principled BSDF")
    bsdf_e.inputs["Base Color"].default_value = (1.0, 0.94, 0.80, 1.0)
    bsdf_e.inputs["Roughness"].default_value = 0.15
    if "Emission Color" in bsdf_e.inputs:
        bsdf_e.inputs["Emission Color"].default_value = (1.0, 0.90, 0.70, 1.0)
        bsdf_e.inputs["Emission Strength"].default_value = 4.5

    # Black ceiling canopy + 35cm black wire cord (z = 0 down to z = -0.35 - 0.02 inside shade)
    bm = bmesh.new()
    # Canopy disc at ceiling (radius 5cm, height 2.5cm)
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=24, radius1=0.05, radius2=0.05, depth=0.025,
        matrix=Matrix.Translation((0.0, 0.0, -0.0125)),
    )
    # 35cm black wire cord (radius 4mm)
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=12, radius1=0.004, radius2=0.004, depth=cord_len + 0.03,
        matrix=Matrix.Translation((0.0, 0.0, -(cord_len + 0.03) * 0.5)),
    )
    # Socket collar where cord enters shade
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=16, radius1=0.018, radius2=0.014, depth=0.03,
        matrix=Matrix.Translation((0.0, 0.0, -cord_len + 0.01)),
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cord_mesh = bpy.data.meshes.new("CeilingLamp_Cord")
    bm.to_mesh(cord_mesh)
    bm.free()
    cord_obj = bpy.data.objects.new("CeilingLamp_Cord", cord_mesh)
    cord_obj.data.materials.append(mat_black)
    bpy.context.scene.collection.objects.link(cord_obj)

    # Warm glowing bulb nestled inside the downward-facing shade opening
    bm2 = bmesh.new()
    bulb_z = (shade_mins.z + shade_maxs.z) * 0.5 + 0.01
    bmesh.ops.create_uvsphere(bm2, u_segments=16, v_segments=12, radius=0.038, matrix=Matrix.Translation((0.0, 0.0, bulb_z)))
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    bulb_mesh = bpy.data.meshes.new("CeilingLamp_Bulb")
    bm2.to_mesh(bulb_mesh)
    bm2.free()
    bulb_obj = bpy.data.objects.new("CeilingLamp_Bulb", bulb_mesh)
    bulb_obj.data.materials.append(mat_bulb)
    bpy.context.scene.collection.objects.link(bulb_obj)

    print(f"  CeilingLamp shade bounds: min={tuple(round(v,3) for v in shade_mins)} max={tuple(round(v,3) for v in shade_maxs)}")
    export_glb([lamp, cord_obj, bulb_obj], "ceiling_lamp.glb")


def build_clean_kitchen_faucet():
    """
    Cleanly modeled, smooth-topology brushed chrome pull-down arched spring-hose kitchen faucet
    inspired by _refs/3Dmodels/kitchen-sink.glb (replacing jagged AI mesh with crisp ~2.5k-tri geometry).
    Origin at bottom center of mounting base; spout points toward +X (into basin), height = 0.42m.
    """
    print("Building clean-topology kitchen_faucet.glb...")
    clear_scene()

    mat_chrome = bpy.data.materials.new("Mat_KitchenFaucetChrome")
    mat_chrome.use_nodes = True
    bsdf = mat_chrome.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.78, 0.78, 0.79, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Roughness"].default_value = 0.16

    mat_dark = bpy.data.materials.new("Mat_KitchenFaucetAccent")
    mat_dark.use_nodes = True
    bsdf2 = mat_dark.node_tree.nodes.get("Principled BSDF")
    bsdf2.inputs["Base Color"].default_value = (0.18, 0.18, 0.19, 1.0)
    bsdf2.inputs["Metallic"].default_value = 0.85
    bsdf2.inputs["Roughness"].default_value = 0.35

    def sweep_tube(bm, points, radius, segs=16, cap=True):
        rings = []
        n = len(points)
        for i, pt in enumerate(points):
            if i == 0:
                t = (points[1] - points[0]).normalized()
            elif i == n - 1:
                t = (points[-1] - points[-2]).normalized()
            else:
                t = (points[i + 1] - points[i - 1]).normalized()
            ref = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
            u = t.cross(ref).normalized()
            v = t.cross(u).normalized()
            ring = []
            for s in range(segs):
                ang = 2.0 * math.pi * s / segs
                co = pt + (u * math.cos(ang) + v * math.sin(ang)) * radius
                ring.append(bm.verts.new(co))
            rings.append(ring)
        for i in range(n - 1):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new([r0[s], r0[sn], r1[sn], r1[s]])
        if cap:
            bm.faces.new(list(reversed(rings[0])))
            bm.faces.new(rings[-1])

    bm = bmesh.new()

    # 1. Clean chamfered mounting base plinth at (0, 0, 0)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.028, radius2=0.025, depth=0.018, matrix=Matrix.Translation((0.0, 0.0, 0.009)))
    # Main vertical faucet riser column (z = 0.018..0.22)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.018, radius2=0.016, depth=0.20, matrix=Matrix.Translation((0.0, 0.0, 0.118)))

    # 2. High arched spring-hose gooseneck sweeping from top of column (0,0,0.20) up to z=0.42 and forward to +X=0.20, z=0.24
    arch_pts = []
    # Smooth cubic Bezier curve: P0=(0,0,0.20), P1=(0,0,0.47), P2=(0.21,0,0.47), P3=(0.20,0,0.24)
    p0 = Vector((0.0, 0.0, 0.20))
    p1 = Vector((0.0, 0.0, 0.47))
    p2 = Vector((0.21, 0.0, 0.47))
    p3 = Vector((0.20, 0.0, 0.24))
    steps = 28
    for i in range(steps + 1):
        t = i / float(steps)
        mt = 1.0 - t
        pt = (mt**3) * p0 + 3 * (mt**2) * t * p1 + 3 * mt * (t**2) * p2 + (t**3) * p3
        arch_pts.append(pt)
    sweep_tube(bm, arch_pts, radius=0.0095, segs=16)

    # 3. Clean cylindrical pull-down spray nozzle head at end of arch (x=0.20, z=0.175..0.245)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.015, radius2=0.012, depth=0.068, matrix=Matrix.Translation((0.20, 0.0, 0.206)))
    # Horizontal support bridge bar linking riser column to spray dock (z=0.23, x=0..0.19)
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=14, radius1=0.005, radius2=0.005, depth=0.185,
        matrix=Matrix.Translation((0.095, 0.0, 0.235)) @ Matrix.Rotation(math.pi * 0.5, 4, "Y"),
    )
    # Spray dock collar ring around nozzle
    bmesh.ops.create_cone(bm, cap_ends=True, segments=18, radius1=0.016, radius2=0.016, depth=0.016, matrix=Matrix.Translation((0.20, 0.0, 0.235)))

    # 4. Side mixer lever handle on +Y side (z = 0.085)
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=18, radius1=0.013, radius2=0.013, depth=0.036,
        matrix=Matrix.Translation((0.0, 0.025, 0.085)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"),
    )
    # Sleek tapered lever pin
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=14, radius1=0.0055, radius2=0.004, depth=0.085,
        matrix=Matrix.Translation((0.0, 0.042, 0.125)) @ Matrix.Rotation(math.radians(-10), 4, "X"),
    )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("KitchenFaucet_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("KitchenFaucet_Mesh", mesh)
    obj.data.materials.append(mat_chrome)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    mins, maxs = get_world_bounds([obj])
    print(f"  KitchenFaucet_Mesh: {tris:,} tris | bounds min={tuple(round(v,3) for v in mins)} max={tuple(round(v,3) for v in maxs)}")
    export_glb([obj], "kitchen_faucet.glb")


def optimize_kitchen_faucet_2():
    """
    Optimize _refs/3Dmodels/kitchen-sink-2.glb:
      - Decimate 49,648 -> ~5,000 tris with smooth shading
      - Compress all embedded 2048x2048 textures to 1024x1024
      - Rotate +90 deg Z so main spout (-Y natively) points +X (East into ks basin)
      - Scale uniformly to 0.46m tall, base bottom at z=0, centered at x=0, y=0
    """
    print("Optimizing kitchen-sink-2.glb...")
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(RAW_DIR, "kitchen-sink-2.glb"))
    obj = join_and_decimate("KitchenFaucet_Mesh", target_tris=5000, smooth=True)
    compress_all_images("kfaucet2")

    # Rotate +90 deg around Z so native -Y spout maps to +X (East into sink basin)
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = (0.0, 0.0, math.pi * 0.5)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    mins, maxs = get_world_bounds([obj])
    size = maxs - mins
    s = 0.46 / size.z
    obj.scale = (s, s, s)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Align mounting base (vertices near z < 0.04) horizontally to x=0, y=0, and bottom to z=0
    mins, maxs = get_world_bounds([obj])
    base_verts = [v.co for v in obj.data.vertices if v.co.z < mins.z + 0.03]
    if base_verts:
        bx = 0.5 * (min(v.x for v in base_verts) + max(v.x for v in base_verts))
        by = 0.5 * (min(v.y for v in base_verts) + max(v.y for v in base_verts))
    else:
        bx, by = 0.5 * (mins.x + maxs.x), 0.5 * (mins.y + maxs.y)
    obj.location = (-bx, -by, -mins.z)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    mins, maxs = get_world_bounds([obj])
    print(f"  KitchenFaucet2 final bounds: min={tuple(round(v,3) for v in mins)} max={tuple(round(v,3) for v in maxs)}")
    export_glb([obj], "kitchen_faucet.glb")


def main():
    import sys
    if "--only-ks2" in sys.argv:
        optimize_kitchen_faucet_2()
        return
    optimize_bathroom_sink()
    optimize_toilet()
    optimize_ceiling_lamp()
    optimize_kitchen_faucet_2()
    print("All 4 models optimized into:", OUT_DIR)


if __name__ == "__main__":
    main()
