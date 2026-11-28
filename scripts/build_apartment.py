#!/usr/bin/env python3
"""
Procedural Blender 5.1 architectural builder for The Cape (25 Amber Road)
Unit TYPE Cc1 (b) #13-08 (~969 sqft).

Designed for dual-target real-time visualization:
  - Apple Vision Pro (RealityKit / USDZ)
  - Web (Three.js / GLB)

All dimensions are in meters (1 Blender Unit = 1.0 m).
Zero coplanar overlapping faces (clean architectural joinery) for artifact-free
rendering in Cycles, RealityKit, and Three.js.
All materials use clean Principled BSDF + 1024x1024 image textures with real-world
UV scaling baked directly onto mesh UVs for 100% USDZ & GLB portability.

Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python scripts/build_apartment.py
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX_DIR = os.path.join(ROOT, "assets", "textures")
MOD_DIR = os.path.join(ROOT, "assets", "models")
OUT_BLEND = os.path.join(ROOT, "CapeViewer_2BR.blend")
RENDER_DIR = os.path.join(ROOT, "renders")

# ==============================================================================
# MASTER ARCHITECTURAL CONSTANTS (METERS)
# ==============================================================================
CEIL_1 = 2.70          # Standard ceiling height (Hall, Dining, Kitchen, Baths, WIC, HS, BW)
CEIL_2 = 3.35          # High ceiling height (Red boxes: Living, Study, Bed 2, Master)
SLAB_T = 0.18          # Floor/roof structural thickness
WALL_T = 0.11          # Standard interior wall thickness (11 cm)
EXT_T = 0.20           # Exterior perimeter & party wall thickness
HS_WALL_T = 0.25       # Household shelter (bomb shelter) blast wall thickness

TRIM_1 = 0.045         # Door casing/trim width (4.5 cm)
DOOR_W = 0.90          # Standard interior door width
DOOR_H = 2.40          # Standard interior door height
DOOR_T = 0.045         # Door leaf thickness
HANDLE_BOT_Z = 0.95    # Bottom of metallic door handle rosette (95 cm)

BW_H = 0.51            # Bay window ledge height (51 cm)
BW_D = 0.60            # Bay window ledge depth (60 cm)

RL_D = 0.06            # Balcony railing depth (6 cm)
RL_H = 1.70            # Balcony railing height (170 cm)

# Kitchen
KB_LEN = 2.45          # Kitchen counter length along Y
KB_DEPTH = 0.80        # Kitchen counter depth along X
KB_H = 0.90            # Kitchen counter height
KB_INSET = 0.15        # Entrance/dining side inset
KB_BORDER = 0.04       # Counter border / waterfall thickness
KS_W = 0.53            # Sink width (along Y)
KS_D = 0.40            # Sink depth (along X)
KS_H = 0.25            # Sink basin depth (25 cm into KB)
CB_D = 0.29            # Floor-to-ceiling entrance cabinet depth
TRIM_2 = 0.07          # Kitchen opposite section wood trim width (extending inward)
STOVE_W = 1.15         # Stove width along Y

# Bedroom 2 Loft (B2)
LOFT_BOT = 1.95        # Bottom of bed platform
LOFT_THICK = 0.10      # Bed platform thickness (top = 2.05m)
STAIR_W = 0.80         # Stair width
STAIR_COUNT = 6        # 6 steps (steps 1..5 climb, 6th step flush with loft platform!)
STAIR_TREAD = 0.23     # 23 cm tread depth

# Bathrooms
BATH_GAP = 0.30           # Floating counter bottom gap
BATH_COUNTER_TOP = 0.70   # Floating counter top height (30h gap -> 70h)
BATH2_LEDGE_D = 0.50      # Bath 2 floating counter depth
BATH1_LEDGE_D = 0.55      # Master Bath floating counter depth
MIRROR_D = 0.18           # Bathroom mirror cabinet depth
BATH2_BF_SHOWER_D = 0.50  # Bath 2 ledge/space before shower
BATH2_SHOWER_DOOR_W = 0.80  # Bath 2 inner frosted glass shower door width

# Real-world UV tile dimensions (meters per full 0..1 texture repeat)
# wavy.jpg contains 2 horizontal wave bands vertically -> 2 x 12.5cm = 0.25m vertical repeat
UV_SCALES = {
    "marble": (0.90, 0.90),
    "woodgrain1": (1.10, 0.30),
    "woodgrain2": (0.46, 0.68),
    "woodtrim": (0.80, 1.20),
    "walls": (2.00, 2.00),
    "kitchen_counter": (0.80, 0.80),
    "bathroom_counter": (1.00, 0.70),
    "bedroom_ledge_bw": (0.60, 0.60),
    "wavy": (0.45, 0.25),
}

# ==============================================================================
# PLAN COORDINATES (X: West->East, Y: South->North)
# ==============================================================================
X0 = 0.00
X_LIV_E = 3.65
X_STU_W = X_LIV_E + WALL_T        # 3.76
X_STU_E = 5.65
X_BED2_W = X_STU_E + WALL_T       # 5.76
X_BED2_E = 8.95
X_MB_W = X_BED2_E + WALL_T        # 9.06
X_MB_BW_IN = 11.75
X_EAST = 12.35

X_KIT_E = 4.65
X_B2_W = X_KIT_E + WALL_T         # 4.76
X_B2_E = 7.15
X_WIC_W = X_B2_E + WALL_T         # 7.26
X_WIC_E = 8.70
X_MBATH_W = X_WIC_E + WALL_T      # 8.81
X_MBATH_E = 11.45
X_AC_W = X_MBATH_E + WALL_T       # 11.56

X_HS_OUT_W = X_KIT_E              # 4.65
X_HS_OUT_E = 6.95
X_HS_IN_W = X_HS_OUT_W + HS_WALL_T  # 4.90
X_HS_IN_E = X_HS_OUT_E - HS_WALL_T  # 6.70

Y0 = 0.00
Y_PLANTER_N = 0.55
Y_BW_N = 0.60
Y_BALC_N = 2.05
Y_BED_N = 3.45
Y_HALL_S = Y_BED_N + WALL_T       # 3.56
Y_HALL_N = 4.65
Y_LIV_CEIL_N = Y_HALL_N           # 4.65
Y_BATH_S = Y_HALL_N + WALL_T      # 4.76
Y_BATH_N = 6.50
Y_ENT_N = 7.10
Y_HS_IN_S = Y_BATH_N + HS_WALL_T  # 6.75
Y_HS_IN_N = 8.35
Y_HS_OUT_N = Y_HS_IN_N + HS_WALL_T  # 8.60

EPS = 0.001

# ==============================================================================
# SCENE & COLLECTION HELPERS
# ==============================================================================
COLLECTIONS = {}
MATERIALS = {}


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"

    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        gpu_enabled = False
        for d in prefs.devices:
            if d.type == "METAL":
                d.use = True
                gpu_enabled = True
        scene.cycles.device = "GPU" if gpu_enabled else "CPU"
    except Exception:
        scene.cycles.device = "CPU"

    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.2


def get_collection(name: str):
    if name in COLLECTIONS:
        return COLLECTIONS[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    COLLECTIONS[name] = col
    return col


def link_obj(obj, col_name: str):
    col = get_collection(col_name)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


# ==============================================================================
# PBR MATERIALS (Principled BSDF — USDZ & GLB compatible)
# ==============================================================================
def make_textured_material(
    name: str,
    tex_filename: str,
    roughness: float = 0.5,
    metallic: float = 0.0,
    specular: float = 0.5,
    coat: float = 0.0,
    bump_strength: float = 0.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if "Coat Weight" in bsdf.inputs and coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat

    tex_path = os.path.join(TEX_DIR, tex_filename)
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.location = (-260, 100)
    img = bpy.data.images.load(tex_path, check_existing=True)
    img.colorspace_settings.name = "sRGB"
    tex_node.image = img

    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])

    if bump_strength > 0.0:
        bump = nt.nodes.new("ShaderNodeBump")
        bump.location = (-60, -160)
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.005
        nt.links.new(tex_node.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    MATERIALS[name] = mat
    return mat


def make_solid_material(
    name: str,
    color=(0.8, 0.8, 0.8, 1.0),
    roughness: float = 0.5,
    metallic: float = 0.0,
    alpha: float = 1.0,
    transmission: float = 0.0,
    ior: float = 1.45,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (320, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Alpha"].default_value = alpha
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    MATERIALS[name] = mat
    return mat


def build_materials():
    make_textured_material("Mat_Marble", "marble.jpg", roughness=0.22, specular=0.55, coat=0.15)
    make_textured_material("Mat_WoodGrain1", "woodgrain1.jpg", roughness=0.40, specular=0.45, bump_strength=0.05)
    make_textured_material("Mat_WoodGrain2", "woodgrain2.jpg", roughness=0.62, specular=0.35, bump_strength=0.08)
    make_textured_material("Mat_WoodTrim", "woodtrim.jpg", roughness=0.35, specular=0.45, bump_strength=0.05)
    make_textured_material("Mat_Walls", "walls.jpg", roughness=0.82, specular=0.25)
    make_textured_material("Mat_KitchenCounter", "kitchen_counter.jpg", roughness=0.24, specular=0.55, coat=0.10)
    make_textured_material("Mat_BathroomCounter", "bathroom_counter.jpg", roughness=0.22, specular=0.55, coat=0.15)
    make_textured_material("Mat_BW_Ledge", "bedroom_ledge_bw.jpg", roughness=0.32, specular=0.48)
    make_textured_material("Mat_Wavy", "wavy.jpg", roughness=0.45, specular=0.42, bump_strength=0.12)
    make_textured_material("Mat_ApplianceStd", "appliance_front.jpg", roughness=0.28, metallic=0.45, specular=0.55)
    make_textured_material("Mat_ApplianceTall", "appliance_front_tall.jpg", roughness=0.28, metallic=0.45, specular=0.55)
    make_textured_material("Mat_WashingMachineFront", "washing_machine_front.jpg", roughness=0.22, metallic=0.25, specular=0.55)

    make_solid_material("Mat_Ceiling", color=(0.94, 0.94, 0.93, 1.0), roughness=0.88)
    make_solid_material("Mat_ExteriorShell", color=(0.76, 0.77, 0.78, 1.0), roughness=0.75)
    make_solid_material("Mat_CabinetWhite", color=(0.91, 0.90, 0.88, 1.0), roughness=0.36)
    make_solid_material("Mat_MetalDark", color=(0.13, 0.13, 0.14, 1.0), roughness=0.32, metallic=0.86)
    make_solid_material("Mat_FridgeMetal", color=(0.14, 0.145, 0.158, 1.0), roughness=0.26, metallic=0.88)
    make_solid_material("Mat_WasherBody", color=(0.12, 0.125, 0.138, 1.0), roughness=0.35, metallic=0.35)
    make_solid_material("Mat_MetalBrushed", color=(0.72, 0.71, 0.68, 1.0), roughness=0.24, metallic=0.94)
    make_solid_material("Mat_Chrome", color=(0.88, 0.89, 0.90, 1.0), roughness=0.08, metallic=0.98)
    make_solid_material("Mat_ShowerNozzle", color=(0.24, 0.34, 0.46, 1.0), roughness=0.55, metallic=0.0)
    make_solid_material("Mat_Cooktop", color=(0.04, 0.04, 0.05, 1.0), roughness=0.08, metallic=0.15)
    make_solid_material("Mat_Mirror", color=(0.93, 0.95, 0.96, 1.0), roughness=0.03, metallic=0.98)
    make_solid_material(
        "Mat_ClearGlass",
        color=(0.88, 0.95, 0.96, 1.0),
        roughness=0.04,
        alpha=0.22,
        transmission=0.85,
        ior=1.50,
    )
    make_solid_material(
        "Mat_FrostedGlass",
        color=(0.74, 0.85, 0.83, 1.0),
        roughness=0.38,
        alpha=0.70,
        transmission=0.52,
        ior=1.50,
    )
    make_solid_material(
        "Mat_SmokedGlass",
        color=(0.04, 0.045, 0.055, 1.0),
        roughness=0.06,
        alpha=0.74,
        transmission=0.35,
        ior=1.50,
    )
    make_solid_material("Mat_Soil", color=(0.18, 0.14, 0.11, 1.0), roughness=0.95)


# ==============================================================================
# GEOMETRY PRIMITIVES WITH REAL-WORLD BOX-PROJECTED UVs
# ==============================================================================
def apply_world_box_uv(bm, tile_u: float, tile_v: float, rotate_top_90: bool = False):
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                if rotate_top_90:
                    u, v = co.y / tile_u, co.x / tile_v
                else:
                    u, v = co.x / tile_u, co.y / tile_v
            elif ax >= ay:
                u, v = co.y / tile_u, co.z / tile_v
            else:
                u, v = co.x / tile_u, co.z / tile_v
            loop[uv_layer].uv = (u, v)


def uv_for_mat(mat_name: str):
    mapping = {
        "Mat_Marble": UV_SCALES["marble"],
        "Mat_WoodGrain1": UV_SCALES["woodgrain1"],
        "Mat_WoodGrain2": UV_SCALES["woodgrain2"],
        "Mat_WoodTrim": UV_SCALES["woodtrim"],
        "Mat_Walls": UV_SCALES["walls"],
        "Mat_KitchenCounter": UV_SCALES["kitchen_counter"],
        "Mat_BathroomCounter": UV_SCALES["bathroom_counter"],
        "Mat_BW_Ledge": UV_SCALES["bedroom_ledge_bw"],
        "Mat_Wavy": UV_SCALES["wavy"],
    }
    return mapping.get(mat_name, (1.0, 1.0))


def create_box(
    name: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    mat_name: str,
    col_name: str,
    rotate_top_uv_90: bool = False,
    pivot=None,
    set_location: bool = True,
):
    if abs(x1 - x0) < 1e-5 or abs(y1 - y0) < 1e-5 or abs(z1 - z0) < 1e-5:
        return None
    if x0 > x1:
        x0, x1 = x1, x0
    if y0 > y1:
        y0, y1 = y1, y0
    if z0 > z1:
        z0, z1 = z1, z0

    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    cx, cy, cz = (x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5
    sx, sy, sz = (x1 - x0), (y1 - y0), (z1 - z0)
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0)))

    tu, tv = uv_for_mat(mat_name)
    apply_world_box_uv(bm, tu, tv, rotate_top_90=rotate_top_uv_90)

    if pivot is not None:
        px, py, pz = pivot
        bmesh.ops.translate(bm, verts=bm.verts, vec=(-px, -py, -pz))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    if pivot is not None and set_location:
        obj.location = pivot
    obj.data.materials.append(MATERIALS[mat_name])
    link_obj(obj, col_name)
    return obj


def create_appliance_box(
    name: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    front_face: str,
    front_mat_name: str,
    body_mat_name: str,
    col_name: str,
):
    """
    Create a box with a dedicated [0..1]x[0..1] upright, non-mirrored UV-mapped
    front face (`front_face`: '-x' facing West, or '+x' facing East) and clean body material on other sides.
    """
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    cx, cy, cz = (x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5
    sx, sy, sz = (x1 - x0), (y1 - y0), (z1 - z0)
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        is_front = (front_face == "-x" and n.x < -0.5) or (front_face == "+x" and n.x > 0.5)
        face.material_index = 1 if is_front else 0
        for loop in face.loops:
            co = loop.vert.co
            if is_front:
                v = (co.z - z0) / max(z1 - z0, 1e-6)
                if front_face == "-x":
                    # Looking East (+X) at the -X face: Left = +Y, Right = -Y
                    u = (y1 - co.y) / max(y1 - y0, 1e-6)
                else:
                    # Looking West (-X) at the +X face: Left = -Y, Right = +Y
                    u = (co.y - y0) / max(y1 - y0, 1e-6)
                loop[uv_layer].uv = (u, v)
            else:
                loop[uv_layer].uv = (0.0, 0.0)

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(MATERIALS[body_mat_name])
    obj.data.materials.append(MATERIALS[front_mat_name])
    link_obj(obj, col_name)
    return obj


def create_cylinder(
    name: str,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    radius: float,
    mat_name: str,
    col_name: str,
    segments: int = 24,
):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    h = z1 - z0
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=h,
        matrix=Matrix.Translation((cx, cy, z0 + h * 0.5)),
    )
    tu, tv = uv_for_mat(mat_name)
    apply_world_box_uv(bm, tu, tv)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(MATERIALS[mat_name])
    link_obj(obj, col_name)
    return obj


def create_wall_with_openings(
    name: str,
    axis: str,
    fixed_lo: float,
    fixed_hi: float,
    span_lo: float,
    span_hi: float,
    z0: float,
    z1: float,
    openings: list,
    mat_name: str,
    col_name: str,
):
    openings = sorted(openings, key=lambda o: o[0])
    cursor = span_lo
    idx = 0

    def emit(s0, s1, za, zb, suffix):
        nonlocal idx
        if s1 - s0 < 1e-4 or zb - za < 1e-4:
            return
        idx += 1
        if axis == "x":
            create_box(f"{name}_{suffix}_{idx}", s0, s1, fixed_lo, fixed_hi, za, zb, mat_name, col_name)
        else:
            create_box(f"{name}_{suffix}_{idx}", fixed_lo, fixed_hi, s0, s1, za, zb, mat_name, col_name)

    for (o_lo, o_hi, oz0, oz1) in openings:
        o_lo_c = max(o_lo, span_lo)
        o_hi_c = min(o_hi, span_hi)
        if o_lo_c > cursor + 1e-4:
            emit(cursor, o_lo_c, z0, z1, "pier")
        if oz0 > z0 + 1e-4:
            emit(o_lo_c, o_hi_c, z0, oz0, "sill")
        if z1 > oz1 + 1e-4:
            emit(o_lo_c, o_hi_c, oz1, z1, "header")
        cursor = max(cursor, o_hi_c)

    if span_hi > cursor + 1e-4:
        emit(cursor, span_hi, z0, z1, "pier")


# ==============================================================================
# ARCHITECTURAL COMPONENTS (STRICTLY DISJOINT / ZERO COPLANAR OVERLAPS)
# ==============================================================================
def build_floors():
    col = "01_Floors"
    z_bot = -SLAB_T

    # ---- 1. MARBLE FLOORS (strictly disjoint rectangles!) ----
    create_box("Floor_Living", X0, X_LIV_E, Y_BALC_N, Y_LIV_CEIL_N, z_bot, 0.0, "Mat_Marble", col)
    create_box("Floor_Dining_Kitchen", X0, X_KIT_E, Y_LIV_CEIL_N, Y_ENT_N, z_bot, 0.0, "Mat_Marble", col)
    create_box("Floor_Kitchen_HS_Entry", 3.05, X_HS_OUT_W, Y_ENT_N, Y_HS_OUT_N - EXT_T, z_bot, 0.0, "Mat_Marble", col)
    # Central Hallway stops right at Master Suite door centerline (x = 7.105)
    create_box("Floor_Hallway", X_LIV_E, 7.105, Y_HALL_S, Y_HALL_N, z_bot, 0.0, "Mat_Marble", col)
    create_box("Floor_HS", X_HS_IN_W, X_HS_IN_E, Y_HS_IN_S, Y_HS_IN_N, z_bot, 0.0, "Mat_Marble", col)
    create_box("Floor_HS_Threshold", X_HS_OUT_W, X_HS_IN_W, 7.35, 8.20, z_bot, 0.0, "Mat_Marble", col)
    create_box("Floor_Bath2", X_B2_W, X_B2_E, Y_HALL_N, Y_BATH_N, z_bot, -0.008, "Mat_Marble", col)
    create_box("Floor_MasterBath", X_MBATH_W, X_MBATH_E, Y_HALL_N, Y_BATH_N, z_bot, -0.008, "Mat_Marble", col)

    # ---- 2. WOOD GRAIN 1 FLOORS (Study, Bedroom 2, Master Bedroom, Master Vestibule, Walk-In Closet) ----
    create_box("Floor_Study", X_STU_W, X_STU_E, Y_BW_N, Y_BED_N, z_bot, 0.0, "Mat_WoodGrain1", col)
    create_box("Floor_Bedroom2", X_BED2_W, X_BED2_E, Y_BW_N, Y_BED_N, z_bot, 0.0, "Mat_WoodGrain1", col)
    create_box("Floor_MasterBedroom", X_MB_W, X_MB_BW_IN, Y_BW_N, Y_HALL_N, z_bot, 0.0, "Mat_WoodGrain1", col)
    # Master Bedroom vestibule between Master Suite door and Walk-In Closet -> WOOD GRAIN 1!
    create_box("Floor_MasterVestibule", 7.105, X_MB_W, Y_HALL_S, Y_HALL_N, z_bot, 0.0, "Mat_WoodGrain1", col)
    create_box("Floor_WalkInCloset", X_WIC_W, X_WIC_E, Y_HALL_N, Y_BATH_N, z_bot, 0.0, "Mat_WoodGrain1", col)
    create_box("Floor_Thresh_Study", 4.65, 5.55, Y_BED_N, Y_HALL_S, z_bot, 0.0, "Mat_WoodGrain1", col)
    create_box("Floor_Thresh_Bed2", 5.85, 6.75, Y_BED_N, Y_HALL_S, z_bot, 0.0, "Mat_WoodGrain1", col)

    # ---- 3. WOOD GRAIN 2 FLOORS (Balcony flush across former planter zone, AC ledge) ----
    create_box("Floor_Balcony", X0 - 0.08, X_LIV_E, Y0, Y_BALC_N, z_bot, -0.015, "Mat_WoodGrain2", col, rotate_top_uv_90=True)
    create_box("Floor_AC_Ledge", X_AC_W, X_EAST, Y_BATH_S, Y_BATH_N, z_bot, -0.02, "Mat_WoodGrain2", col)

    create_box("Slab_Under_BW_South", X_LIV_E, X_EAST, Y0, Y_BW_N, z_bot, -0.002, "Mat_ExteriorShell", col)
    create_box("Slab_Under_BW_East", X_MB_BW_IN, X_EAST, Y_BW_N, Y_HALL_N, z_bot, -0.002, "Mat_ExteriorShell", col)


def build_walls():
    col = "02_Walls"

    # ---- EXTERIOR / PERIMETER WALLS ----
    # Balcony West white wall extends South from Living down to where former Planter starts (Y_PLANTER_N = 0.55)
    create_box("Wall_West_Balcony", X0 - EXT_T, X0, Y_PLANTER_N, Y_BALC_N, -0.015, CEIL_1, "Mat_Walls", col)
    create_box("Wall_West_Living", X0 - EXT_T, X0, Y_BALC_N, Y_LIV_CEIL_N, 0.0, CEIL_2, "Mat_Walls", col)
    create_box("Wall_West_Dining", X0 - EXT_T, X0, Y_LIV_CEIL_N, Y_ENT_N + EXT_T, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Col_Entrance_West", X0, 0.85, Y_ENT_N, Y_ENT_N + 0.55, 0.0, CEIL_1, "Mat_Walls", col)

    create_wall_with_openings(
        "Wall_North_Entrance",
        axis="x",
        fixed_lo=Y_ENT_N,
        fixed_hi=Y_ENT_N + EXT_T,
        span_lo=0.85,
        span_hi=2.15,
        z0=0.0,
        z1=CEIL_1,
        openings=[(0.95, 1.95, 0.0, DOOR_H)],
        mat_name="Mat_Walls",
        col_name=col,
    )
    create_box("Col_Entrance_Right", 2.15, 3.05, Y_ENT_N, Y_ENT_N + 0.80, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_West_KitchenEntry", 3.05 - WALL_T, 3.05, Y_ENT_N + 0.80, Y_HS_OUT_N - EXT_T, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_North_KitchenTop", 3.05 - WALL_T, X_HS_OUT_W, Y_HS_OUT_N - EXT_T, Y_HS_OUT_N, 0.0, CEIL_1, "Mat_Walls", col)

    # ---- HOUSEHOLD SHELTER (HS) BLAST WALLS ----
    create_box("Wall_HS_South", X_HS_OUT_W, X_HS_OUT_E, Y_BATH_N, Y_HS_IN_S, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_HS_North", X_HS_OUT_W, X_HS_OUT_E, Y_HS_IN_N, Y_HS_OUT_N, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_HS_East", X_HS_IN_E, X_HS_OUT_E, Y_HS_IN_S, Y_HS_IN_N, 0.0, CEIL_1, "Mat_Walls", col)
    create_wall_with_openings(
        "Wall_HS_West",
        axis="y",
        fixed_lo=X_HS_OUT_W,
        fixed_hi=X_HS_IN_W,
        span_lo=Y_HS_IN_S,
        span_hi=Y_HS_IN_N,
        z0=0.0,
        z1=CEIL_1,
        openings=[(7.35, 8.20, 0.0, 2.20)],
        mat_name="Mat_Walls",
        col_name=col,
    )

    create_box("Wall_North_Party", X_HS_OUT_E, X_EAST + EXT_T, Y_BATH_N, Y_BATH_N + EXT_T, 0.0, CEIL_1, "Mat_Walls", col)

    # ---- BATH 2 SOLID WALLS (Corridor wall is now NORMAL WALL + NORMAL DOOR!) ----
    create_box("Wall_Kitchen_Bath2", X_KIT_E, X_B2_W, Y_HALL_N, Y_BATH_N, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_Bath2_WIC", X_B2_E, X_WIC_W, Y_HALL_N, Y_BATH_N, 0.0, CEIL_1, "Mat_Walls", col)
    # Normal South corridor wall of Bath 2 with standard 90w x 240h door opening (x = 5.70..6.60)
    b2_door_x0, b2_door_x1 = 5.70, 6.60
    create_wall_with_openings(
        "Wall_Bath2_Corridor",
        axis="x",
        fixed_lo=Y_HALL_N,
        fixed_hi=Y_BATH_S,
        span_lo=X_B2_W,
        span_hi=X_B2_E,
        z0=0.0,
        z1=CEIL_1,
        openings=[(b2_door_x0, b2_door_x1, 0.0, DOOR_H)],
        mat_name="Mat_Walls",
        col_name=col,
    )

    # Bath 2 interior wall tiles:
    # - West wall (closest to entrance, inside shower) = bathroom_counter texture!
    # - North, East, and South interior walls = marble (90x90)!
    t_lin = 0.008
    create_box("Tile_Bath2_West_Accent", X_B2_W + EPS, X_B2_W + t_lin, Y_BATH_S + t_lin, Y_BATH_N - t_lin, 0.0, CEIL_1 - EPS, "Mat_BathroomCounter", col)
    create_box("Tile_Bath2_North", X_B2_W + EPS, X_B2_E - EPS, Y_BATH_N - t_lin, Y_BATH_N - EPS, 0.0, CEIL_1 - EPS, "Mat_Marble", col)
    create_box("Tile_Bath2_East", X_B2_E - t_lin, X_B2_E - EPS, Y_BATH_S + t_lin, Y_BATH_N - t_lin, 0.0, CEIL_1 - EPS, "Mat_Marble", col)
    # South interior tile lining around the Bath 2 corridor door opening
    create_wall_with_openings(
        "Tile_Bath2_South",
        axis="x",
        fixed_lo=Y_BATH_S + EPS,
        fixed_hi=Y_BATH_S + t_lin,
        span_lo=X_B2_W + EPS,
        span_hi=X_B2_E - EPS,
        z0=0.0,
        z1=CEIL_1 - EPS,
        openings=[(b2_door_x0, b2_door_x1, 0.0, DOOR_H)],
        mat_name="Mat_Marble",
        col_name=col,
    )

    # Bath 2 interior FROSTED GLASS shower partition facing the mirror (at x = 5.65, spanning y = Y_BATH_S..Y_BATH_N)
    # Fixed frosted panels South & North + 80cm frosted door in the middle (y = 5.23..6.03) opening inwards into shower!
    b2_sh_y0 = 5.23
    b2_sh_y1 = b2_sh_y0 + BATH2_SHOWER_DOOR_W  # 6.03 (exact 80cm door centered in 4.76..6.50!)
    build_frosted_glass_wall("Wall_Bath2_ShowerFrosted_S", "y", 5.65, Y_BATH_S + t_lin + EPS, b2_sh_y0 - EPS, 0.0, CEIL_1 - EPS, col)
    build_frosted_glass_wall("Wall_Bath2_ShowerFrosted_N", "y", 5.65, b2_sh_y1 + EPS, Y_BATH_N - t_lin - EPS, 0.0, CEIL_1 - EPS, col)
    build_frosted_glass_wall("Wall_Bath2_ShowerFrosted_Transom", "y", 5.65, b2_sh_y0, b2_sh_y1, 2.20 + EPS, CEIL_1 - EPS, col)

    # ---- WALK-IN CLOSET, MASTER BATH, AC WALLS ----
    create_box("Wall_WIC_MasterBath", X_WIC_E, X_MBATH_W, Y_HALL_N, Y_BATH_N, 0.0, CEIL_1, "Mat_Walls", col)
    # Solid wall between Master Bath and AC Ledge (NO window opening!)
    create_box("Wall_MasterBath_AC", X_MBATH_E, X_AC_W, Y_BATH_S, Y_BATH_N, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_AC_South", X_MBATH_E, X_EAST + EXT_T, Y_HALL_N, Y_BATH_S, 0.0, CEIL_1, "Mat_Walls", col)

    # Master Bath interior wall tiles:
    # - West & North walls = marble (90x90)!
    # - East wall (closest to AC ledge) = solid wavy texture (10-15cm horizontal ridges, NO window)!
    create_box("Tile_MBath_West", X_MBATH_W + EPS, X_MBATH_W + t_lin, Y_BATH_S, Y_BATH_N - t_lin, 0.0, CEIL_1 - EPS, "Mat_Marble", col)
    create_box("Tile_MBath_North", X_MBATH_W + EPS, X_MBATH_E - EPS, Y_BATH_N - t_lin, Y_BATH_N - EPS, 0.0, CEIL_1 - EPS, "Mat_Marble", col)
    create_box("Tile_MBath_East_Wavy", X_MBATH_E - t_lin, X_MBATH_E - EPS, Y_BATH_S, Y_BATH_N - t_lin, 0.0, CEIL_1 - EPS, "Mat_Wavy", col)

    # Master Bath South wall: FROSTED GLASS partition + sliding door opening (x = 9.55..10.40)
    mb_door_x0, mb_door_x1 = 9.55, 10.40
    build_frosted_glass_wall("Wall_MBath_Frosted_L", "x", Y_HALL_N + 0.045, X_MBATH_W + EPS, mb_door_x0 - EPS, 0.0, CEIL_1 - EPS, col)
    build_frosted_glass_wall("Wall_MBath_Frosted_R", "x", Y_HALL_N + 0.045, mb_door_x1 + EPS, X_MBATH_E - EPS, 0.0, CEIL_1 - EPS, col)
    build_frosted_glass_wall("Wall_MBath_Frosted_Transom", "x", Y_HALL_N + 0.045, mb_door_x0, mb_door_x1, 2.20 + EPS, CEIL_1 - EPS, col)

    # Exterior AC louvers
    create_box("AC_Louver_Frame_N", X_EAST, X_EAST + 0.08, Y_BATH_N - 0.06, Y_BATH_N - EPS, 0.0, CEIL_1 - EPS, "Mat_MetalDark", col)
    create_box("AC_Louver_Frame_S", X_EAST, X_EAST + 0.08, Y_BATH_S + EPS, Y_BATH_S + 0.06, 0.0, CEIL_1 - EPS, "Mat_MetalDark", col)
    for k in range(18):
        zl = 0.12 + k * 0.14
        if zl < CEIL_1 - 0.08:
            create_box(f"AC_Louver_Slat_{k:02d}", X_EAST + 0.01, X_EAST + 0.07, Y_BATH_S + 0.06 + EPS, Y_BATH_N - 0.06 - EPS, zl, zl + 0.04, "Mat_MetalDark", col)

    # ---- MASTER SUITE VESTIBULE DOOR WALL ----
    create_wall_with_openings(
        "Wall_MasterSuite_Entry",
        axis="y",
        fixed_lo=7.05,
        fixed_hi=7.05 + WALL_T,
        span_lo=Y_HALL_S + EPS,
        span_hi=Y_HALL_N - EPS,
        z0=0.0,
        z1=CEIL_1 - EPS,
        openings=[(3.65, 4.55, 0.0, DOOR_H)],
        mat_name="Mat_Walls",
        col_name=col,
    )

    # ---- STUDY, BEDROOM 2, MASTER BEDROOM PARTITION WALLS ----
    create_box("Wall_Living_Study_BW", X_LIV_E, X_STU_W, Y0, Y_BW_N, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_Living_Study_Main", X_LIV_E, X_STU_W, Y_BW_N, Y_BED_N, 0.0, CEIL_2, "Mat_Walls", col)

    create_box("Wall_Study_Bed2_BW", X_STU_E, X_BED2_W, Y0, Y_BW_N, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_Study_Bed2_Main", X_STU_E, X_BED2_W, Y_BW_N, Y_BED_N, 0.0, CEIL_2, "Mat_Walls", col)

    create_box("Wall_Bed2_Master_BW", X_BED2_E, X_MB_W, Y0, Y_BW_N, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_Bed2_Master_Main", X_BED2_E, X_MB_W, Y_BW_N, Y_BED_N, 0.0, CEIL_2, "Mat_Walls", col)

    create_wall_with_openings(
        "Wall_North_Study_Bed2",
        axis="x",
        fixed_lo=Y_BED_N,
        fixed_hi=Y_HALL_S,
        span_lo=X_LIV_E,
        span_hi=X_MB_W,
        z0=0.0,
        z1=CEIL_2,
        openings=[
            (4.65, 5.55, 0.0, DOOR_H),
            (5.85, 6.75, 0.0, DOOR_H),
        ],
        mat_name="Mat_Walls",
        col_name=col,
    )

    create_box("Col_Master_SE", X_MB_BW_IN + 0.10, X_EAST, Y0, Y_BW_N + 0.15, 0.0, CEIL_1, "Mat_Walls", col)

    # ---- BAY WINDOW LEDGES (BW) ----
    def build_bw_ledge(name, x0, x1, y0, y1):
        create_box(f"{name}_Base", x0, x1, y0, y1, 0.0, BW_H - 0.04, "Mat_Walls", col)
        create_box(f"{name}_Top", x0, x1, y0, y1, BW_H - 0.04, BW_H, "Mat_BW_Ledge", col)

    build_bw_ledge("BW_Ledge_Study", X_STU_W + EPS, X_STU_E - EPS, Y0, Y_BW_N)
    build_bw_ledge("BW_Ledge_Bed2", X_BED2_W + EPS, X_BED2_E - EPS, Y0, Y_BW_N)
    build_bw_ledge("BW_Ledge_Master_South", X_MB_W + EPS, X_MB_BW_IN + 0.10 - EPS, Y0, Y_BW_N)
    build_bw_ledge("BW_Ledge_Master_East", X_MB_BW_IN, X_EAST, Y_BW_N + 0.15 + EPS, Y_HALL_N - EPS)

    # ---- CEILING DROP BULKHEADS (CEIL_1 = 2.70m -> CEIL_2 = 3.35m) ----
    bh_t = 0.08
    z_bh0 = CEIL_1 + EPS
    z_bh1 = CEIL_2
    create_box("Bulkhead_Living_North", X0 + EPS, X_LIV_E, Y_LIV_CEIL_N, Y_LIV_CEIL_N + bh_t, z_bh0, z_bh1, "Mat_Walls", col)
    create_box("Bulkhead_Living_EastHall", X_LIV_E, X_STU_W, Y_HALL_S + EPS, Y_LIV_CEIL_N + bh_t, z_bh0, z_bh1, "Mat_Walls", col)
    create_box("Bulkhead_Living_South", X0 + EPS, X_LIV_E - EPS, Y_BALC_N - bh_t, Y_BALC_N, z_bh0, z_bh1, "Mat_Walls", col)
    create_box("Bulkhead_Study_BW", X_STU_W + EPS, X_STU_E - EPS, Y_BW_N - bh_t, Y_BW_N, z_bh0, z_bh1, "Mat_Walls", col)
    create_box("Bulkhead_Bed2_BW", X_BED2_W + EPS, X_BED2_E - EPS, Y_BW_N - bh_t, Y_BW_N, z_bh0, z_bh1, "Mat_Walls", col)
    create_box("Bulkhead_Master_BW_South", X_MB_W + EPS, X_MB_BW_IN, Y_BW_N - bh_t, Y_BW_N, z_bh0, z_bh1, "Mat_Walls", col)
    create_box("Bulkhead_Master_BW_East", X_MB_BW_IN, X_MB_BW_IN + bh_t, Y_BW_N - bh_t, Y_HALL_N, z_bh0, z_bh1, "Mat_Walls", col)
    create_box("Bulkhead_Master_North", X_MB_W, X_MB_BW_IN + bh_t, Y_HALL_N, Y_HALL_N + bh_t, z_bh0, z_bh1, "Mat_Walls", col)
    create_box("Bulkhead_Master_WestVestibule", X_BED2_E, X_MB_W, Y_HALL_S + EPS, Y_HALL_N, z_bh0, z_bh1, "Mat_Walls", col)


def build_frosted_glass_wall(name, axis, pos, span0, span1, z0, z1, col_name):
    t_glass = 0.014
    f_t = 0.024
    fd = 0.032
    if axis == "x":
        create_box(f"{name}_FrameL", span0, span0 + f_t, pos - fd * 0.5, pos + fd * 0.5, z0, z1, "Mat_MetalBrushed", col_name)
        create_box(f"{name}_FrameR", span1 - f_t, span1, pos - fd * 0.5, pos + fd * 0.5, z0, z1, "Mat_MetalBrushed", col_name)
        create_box(f"{name}_FrameB", span0 + f_t, span1 - f_t, pos - fd * 0.5, pos + fd * 0.5, z0, z0 + f_t, "Mat_MetalBrushed", col_name)
        create_box(f"{name}_FrameT", span0 + f_t, span1 - f_t, pos - fd * 0.5, pos + fd * 0.5, z1 - f_t, z1, "Mat_MetalBrushed", col_name)
        create_box(f"{name}_Glass", span0 + f_t, span1 - f_t, pos - t_glass * 0.5, pos + t_glass * 0.5, z0 + f_t, z1 - f_t, "Mat_FrostedGlass", col_name)
    else:
        create_box(f"{name}_FrameL", pos - fd * 0.5, pos + fd * 0.5, span0, span0 + f_t, z0, z1, "Mat_MetalBrushed", col_name)
        create_box(f"{name}_FrameR", pos - fd * 0.5, pos + fd * 0.5, span1 - f_t, span1, z0, z1, "Mat_MetalBrushed", col_name)
        create_box(f"{name}_FrameB", pos - fd * 0.5, pos + fd * 0.5, span0 + f_t, span1 - f_t, z0, z0 + f_t, "Mat_MetalBrushed", col_name)
        create_box(f"{name}_FrameT", pos - fd * 0.5, pos + fd * 0.5, span0 + f_t, span1 - f_t, z1 - f_t, z1, "Mat_MetalBrushed", col_name)
        create_box(f"{name}_Glass", pos - t_glass * 0.5, pos + t_glass * 0.5, span0 + f_t, span1 - f_t, z0 + f_t, z1 - f_t, "Mat_FrostedGlass", col_name)


def build_ceilings():
    col = "03_Ceilings"
    t = 0.08
    z1a, z1b = CEIL_1, CEIL_1 + t
    z2a, z2b = CEIL_2, CEIL_2 + t

    # CEILING 2 (3.35m — Red areas)
    create_box("Ceiling2_Living", X0 - EXT_T, X_LIV_E + WALL_T, Y_BALC_N - 0.08, Y_LIV_CEIL_N + 0.08, z2a, z2b, "Mat_Ceiling", col)
    create_box("Ceiling2_Study", X_STU_W, X_STU_E, Y_BW_N - 0.08, Y_HALL_S, z2a, z2b, "Mat_Ceiling", col)
    create_box("Ceiling2_Bedroom2", X_BED2_W, X_BED2_E, Y_BW_N - 0.08, Y_HALL_S, z2a, z2b, "Mat_Ceiling", col)
    create_box("Ceiling2_MasterBedroom", X_MB_W, X_MB_BW_IN + 0.08, Y_BW_N - 0.08, Y_HALL_N + 0.08, z2a, z2b, "Mat_Ceiling", col)

    # CEILING 1 (2.70m — All non-red areas + BW strips + Balcony)
    create_box("Ceiling1_Dining_Kitchen", X0 - EXT_T, X_KIT_E, Y_LIV_CEIL_N + 0.08 + EPS, Y_ENT_N + EXT_T, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_Kitchen_HS_Entry", 3.05 - WALL_T, X_HS_OUT_W, Y_ENT_N + EXT_T + EPS, Y_HS_OUT_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_HS", X_HS_OUT_W + EPS, X_HS_OUT_E, Y_BATH_N + EPS, Y_HS_OUT_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_Hallway", X_STU_W + EPS, X_BED2_E - EPS, Y_HALL_S + EPS, Y_HALL_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_Bath2", X_KIT_E + EPS, X_B2_E, Y_HALL_N + EPS, Y_BATH_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_WalkInCloset", X_B2_E + EPS, X_WIC_E, Y_HALL_N + EPS, Y_BATH_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_MasterBath", X_WIC_E + EPS, X_MBATH_E, Y_HALL_N + 0.08 + EPS, Y_BATH_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_AC", X_MBATH_E + EPS, X_EAST + EXT_T, Y_HALL_N + EPS, Y_BATH_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_Balcony", X0 - 0.08, X_LIV_E, Y0, Y_BALC_N - 0.08 - EPS, z1a, z1b, "Mat_Ceiling", col)

    create_box("Ceiling1_BW_Study", X_STU_W, X_STU_E, Y0, Y_BW_N - 0.08 - EPS, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_BW_Bedroom2", X_BED2_W, X_BED2_E, Y0, Y_BW_N - 0.08 - EPS, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_BW_Master_South", X_MB_W, X_EAST, Y0, Y_BW_N - 0.08 - EPS, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_BW_Master_East", X_MB_BW_IN + 0.08 + EPS, X_EAST, Y_BW_N - 0.08, Y_HALL_N, z1a, z1b, "Mat_Ceiling", col)


# ==============================================================================
# MODELED METALLIC LEVER DOOR HANDLE (matching _refs/doorhandle-front.png, bottom=95h)
# ==============================================================================
def create_lever_door_handle(
    name: str,
    axis: str,
    wall_c: float,
    leaf_t: float,
    handle_pos: float,
    lever_dir: float,
    pivot: tuple,
    col_name: str,
):
    """
    Model the brushed stainless square-rosette + rectangular L-lever door handle
    from _refs/doorhandle-front.png on BOTH faces of the door leaf.
    Bottom edge of square rosette sits at exact z = HANDLE_BOT_Z (0.95 m).
    `lever_dir`: +1 or -1 along the door span axis (pointing away from jamb toward hinge).
    """
    bm = bmesh.new()
    ros_w = 0.054          # 5.4 cm square rosette
    ros_t = 0.008          # 0.8 cm rosette projection
    z_bot = HANDLE_BOT_Z   # 0.95 m exact bottom edge of rosette
    z_mid = z_bot + ros_w * 0.5  # 0.977 m center of lever
    collar_r = 0.013       # circular collar around neck
    collar_len = 0.012
    neck_len = 0.044       # neck projection from door face
    bar_len = 0.125        # 12.5 cm horizontal lever bar
    bar_h = 0.019          # 1.9 cm lever bar height
    bar_t = 0.011          # 1.1 cm lever bar thickness
    half_leaf = leaf_t * 0.5

    def add_local_box(u0, u1, n0, n1, z0, z1):
        """u = along door span, n = normal to door face (signed offset from wall_c)."""
        if u0 > u1:
            u0, u1 = u1, u0
        if n0 > n1:
            n0, n1 = n1, n0
        cu, cn, cz = (u0 + u1) * 0.5, (n0 + n1) * 0.5, (z0 + z1) * 0.5
        su, sn, sz = (u1 - u0), (n1 - n0), (z1 - z0)
        if axis == "x":
            mat = Matrix.Translation((cu, wall_c + cn, cz)) @ Matrix.Diagonal((su, sn, sz, 1.0))
        else:
            mat = Matrix.Translation((wall_c + cn, cu, cz)) @ Matrix.Diagonal((sn, su, sz, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)

    def add_local_cyl(u_c, n_mid, n_len, z_c, radius):
        if axis == "x":
            mat = Matrix.Translation((u_c, wall_c + n_mid, z_c)) @ Matrix.Rotation(math.pi * 0.5, 4, "X")
        else:
            mat = Matrix.Translation((wall_c + n_mid, u_c, z_c)) @ Matrix.Rotation(math.pi * 0.5, 4, "Y")
        bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=radius, radius2=radius, depth=n_len, matrix=mat)

    # Build handle assembly on BOTH faces of the door (-1 and +1 normal sides)
    for side in (-1.0, 1.0):
        # 1. Square beveled rosette backplate (bottom at z = 0.95m)
        add_local_box(
            handle_pos - ros_w * 0.5,
            handle_pos + ros_w * 0.5,
            side * half_leaf,
            side * (half_leaf + ros_t),
            z_bot,
            z_bot + ros_w,
        )
        # 2. Circular spindle collar
        add_local_cyl(
            handle_pos,
            side * (half_leaf + ros_t + collar_len * 0.5),
            collar_len,
            z_mid,
            collar_r,
        )
        # 3. Rectangular lever neck protruding from rosette to bar
        add_local_box(
            handle_pos - 0.008,
            handle_pos + 0.008,
            side * (half_leaf + ros_t),
            side * (half_leaf + neck_len),
            z_mid - bar_h * 0.5,
            z_mid + bar_h * 0.5,
        )
        # 4. Horizontal rectangular lever bar extending along `lever_dir` toward hinge side
        bar_u0 = handle_pos - lever_dir * 0.008
        bar_u1 = handle_pos + lever_dir * (bar_len - 0.008)
        add_local_box(
            bar_u0,
            bar_u1,
            side * (half_leaf + neck_len),
            side * (half_leaf + neck_len + bar_t),
            z_mid - bar_h * 0.5,
            z_mid + bar_h * 0.5,
        )

    # Subtle bevel on all sharp box edges for crisp metallic specular highlights
    bmesh.ops.bevel(
        bm,
        geom=list(bm.edges),
        offset=0.0018,
        segments=2,
        affect="EDGES",
        clamp_overlap=True,
    )

    # Shift to local coordinates relative to door hinge pivot
    px, py, pz = pivot
    bmesh.ops.translate(bm, verts=bm.verts, vec=(-px, -py, -pz))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(MATERIALS["Mat_MetalBrushed"])
    link_obj(obj, col_name)
    return obj


def build_hinged_door(
    name: str,
    axis: str,
    wall_c: float,
    wall_t: float,
    open_lo: float,
    open_hi: float,
    height: float,
    hinge_end: str,
    ajar_deg: float,
    is_frosted_glass: bool = False,
):
    col = "04_Doors"
    trim_mat = "Mat_MetalBrushed" if is_frosted_glass else "Mat_WoodTrim"
    # All standard wooden doors now use woodtrim texture!
    leaf_mat = "Mat_FrostedGlass" if is_frosted_glass else "Mat_WoodTrim"
    trim_w = 0.024 if is_frosted_glass else TRIM_1
    leaf_t = 0.014 if is_frosted_glass else DOOR_T
    frame_depth = (0.032 if is_frosted_glass else wall_t + 0.018)

    if axis == "x":
        create_box(f"{name}_Trim_L", open_lo, open_lo + trim_w, wall_c - frame_depth * 0.5, wall_c + frame_depth * 0.5, 0.0, height, trim_mat, col)
        create_box(f"{name}_Trim_R", open_hi - trim_w, open_hi, wall_c - frame_depth * 0.5, wall_c + frame_depth * 0.5, 0.0, height, trim_mat, col)
        create_box(f"{name}_Trim_T", open_lo + trim_w, open_hi - trim_w, wall_c - frame_depth * 0.5, wall_c + frame_depth * 0.5, height - trim_w, height, trim_mat, col)

        leaf_lo = open_lo + trim_w + 0.003
        leaf_hi = open_hi - trim_w - 0.003
        hinge_x = leaf_lo if hinge_end == "lo" else leaf_hi
        pivot = (hinge_x, wall_c, 0.0)

        leaf = create_box(
            f"{name}_Leaf",
            leaf_lo,
            leaf_hi,
            wall_c - leaf_t * 0.5,
            wall_c + leaf_t * 0.5,
            0.006,
            height - trim_w - 0.004,
            leaf_mat,
            col,
            pivot=pivot,
            set_location=True,
        )
        hx = (leaf_hi - 0.068) if hinge_end == "lo" else (leaf_lo + 0.068)
        lever_dir = -1.0 if hinge_end == "lo" else 1.0
        if is_frosted_glass:
            # Round chrome knob + brushed vertical edge stile (matching bathroom-doors.HEIC)
            knob = create_box(
                f"{name}_Handle",
                hx - 0.018, hx + 0.018, wall_c - 0.045, wall_c + 0.045, 0.98, 1.016,
                "Mat_MetalBrushed", col, pivot=pivot, set_location=False,
            )
            knob.parent = leaf
            stile_lo = (leaf_hi - 0.022) if hinge_end == "lo" else leaf_lo
            stile_hi = leaf_hi if hinge_end == "lo" else (leaf_lo + 0.022)
            stile = create_box(
                f"{name}_EdgeTrim",
                stile_lo, stile_hi, wall_c - 0.016, wall_c + 0.016, 0.006, height - trim_w - 0.004,
                "Mat_MetalBrushed", col, pivot=pivot, set_location=False,
            )
            stile.parent = leaf
        else:
            handle = create_lever_door_handle(f"{name}_Handle", "x", wall_c, leaf_t, hx, lever_dir, pivot, col)
            handle.parent = leaf
    else:
        create_box(f"{name}_Trim_L", wall_c - frame_depth * 0.5, wall_c + frame_depth * 0.5, open_lo, open_lo + trim_w, 0.0, height, trim_mat, col)
        create_box(f"{name}_Trim_R", wall_c - frame_depth * 0.5, wall_c + frame_depth * 0.5, open_hi - trim_w, open_hi, 0.0, height, trim_mat, col)
        create_box(f"{name}_Trim_T", wall_c - frame_depth * 0.5, wall_c + frame_depth * 0.5, open_lo + trim_w, open_hi - trim_w, height - trim_w, height, trim_mat, col)

        leaf_lo = open_lo + trim_w + 0.003
        leaf_hi = open_hi - trim_w - 0.003
        hinge_y = leaf_lo if hinge_end == "lo" else leaf_hi
        pivot = (wall_c, hinge_y, 0.0)

        leaf = create_box(
            f"{name}_Leaf",
            wall_c - leaf_t * 0.5,
            wall_c + leaf_t * 0.5,
            leaf_lo,
            leaf_hi,
            0.006,
            height - trim_w - 0.004,
            leaf_mat,
            col,
            pivot=pivot,
            set_location=True,
        )
        hy = (leaf_hi - 0.068) if hinge_end == "lo" else (leaf_lo + 0.068)
        lever_dir = -1.0 if hinge_end == "lo" else 1.0
        if is_frosted_glass:
            knob = create_box(
                f"{name}_Handle",
                wall_c - 0.045, wall_c + 0.045, hy - 0.018, hy + 0.018, 0.98, 1.016,
                "Mat_MetalBrushed", col, pivot=pivot, set_location=False,
            )
            knob.parent = leaf
            stile_lo = (leaf_hi - 0.022) if hinge_end == "lo" else leaf_lo
            stile_hi = leaf_hi if hinge_end == "lo" else (leaf_lo + 0.022)
            stile = create_box(
                f"{name}_EdgeTrim",
                wall_c - 0.016, wall_c + 0.016, stile_lo, stile_hi, 0.006, height - trim_w - 0.004,
                "Mat_MetalBrushed", col, pivot=pivot, set_location=False,
            )
            stile.parent = leaf
        else:
            handle = create_lever_door_handle(f"{name}_Handle", "y", wall_c, leaf_t, hy, lever_dir, pivot, col)
            handle.parent = leaf

    leaf.rotation_euler = (0.0, 0.0, math.radians(ajar_deg))
    return leaf


def build_doors():
    col = "04_Doors"

    # ---- STANDARD HINGED WOODTRIM DOORS (with modeled metallic lever handles at 95h) ----
    build_hinged_door("Door_Entrance", "x", Y_ENT_N + EXT_T * 0.5, EXT_T, 0.95, 1.95, DOOR_H, "lo", ajar_deg=-30.0)
    build_hinged_door("Door_HS", "y", X_HS_OUT_W + HS_WALL_T * 0.5, HS_WALL_T, 7.35, 8.20, 2.20, "hi", ajar_deg=-32.0)
    build_hinged_door("Door_Study", "x", Y_BED_N + WALL_T * 0.5, WALL_T, 4.65, 5.55, DOOR_H, "hi", ajar_deg=35.0)
    build_hinged_door("Door_Bedroom2", "x", Y_BED_N + WALL_T * 0.5, WALL_T, 5.85, 6.75, DOOR_H, "lo", ajar_deg=-35.0)
    build_hinged_door("Door_MasterSuite", "y", 7.05 + WALL_T * 0.5, WALL_T, 3.65, 4.55, DOOR_H, "hi", ajar_deg=38.0)

    # Bath 2 corridor door -> NORMAL woodtrim door!
    build_hinged_door("Door_Bath2", "x", Y_HALL_N + WALL_T * 0.5, WALL_T, 5.70, 6.60, DOOR_H, "lo", ajar_deg=32.0, is_frosted_glass=False)

    # Bath 2 interior frosted glass shower door (80w in middle of frosted shower wall, opening INWARDS into West shower!)
    build_hinged_door("Door_Bath2_Shower", "y", 5.65, WALL_T, 5.23, 5.23 + BATH2_SHOWER_DOOR_W, 2.20, "lo", ajar_deg=35.0, is_frosted_glass=True)

    # ---- MASTER BATH (BATHROOM 1) FROSTED GLASS SLIDING DOOR (slides East +X!) ----
    mb_open_x0, mb_open_x1 = 9.55, 10.40
    mb_y_slide = Y_HALL_N + 0.008  # 3.7cm South of fixed frosted glass wall (y = 4.695) -> zero overlap!
    mb_h = 2.20
    # Overhead brushed steel sliding track spanning doorway + right frosted panel
    create_box("SlidingMasterBath_Track_T", mb_open_x0 - 0.02, X_MBATH_E - 0.04, mb_y_slide - 0.018, mb_y_slide + 0.018, mb_h - 0.02, mb_h + 0.035, "Mat_MetalBrushed", col)
    # Default ajar position: slid 22 cm East (+X) so it reads unmistakably as a sliding door!
    ajar_dx = 0.22
    px0 = mb_open_x0 - 0.02 + ajar_dx
    px1 = mb_open_x1 + 0.02 + ajar_dx
    st = 0.024
    z_lo, z_hi = 0.008, mb_h - 0.022
    create_box("SlidingMasterBath_Panel_L", px0, px0 + st, mb_y_slide - 0.012, mb_y_slide + 0.012, z_lo, z_hi, "Mat_MetalBrushed", col)
    create_box("SlidingMasterBath_Panel_R", px1 - st, px1, mb_y_slide - 0.012, mb_y_slide + 0.012, z_lo, z_hi, "Mat_MetalBrushed", col)
    create_box("SlidingMasterBath_Panel_B", px0 + st, px1 - st, mb_y_slide - 0.012, mb_y_slide + 0.012, z_lo, z_lo + st, "Mat_MetalBrushed", col)
    create_box("SlidingMasterBath_Panel_T", px0 + st, px1 - st, mb_y_slide - 0.012, mb_y_slide + 0.012, z_hi - st, z_hi, "Mat_MetalBrushed", col)
    create_box("SlidingMasterBath_Panel_Glass", px0 + st, px1 - st, mb_y_slide - 0.007, mb_y_slide + 0.007, z_lo + st, z_hi - st, "Mat_FrostedGlass", col)
    # Minimalist brushed vertical pull bar handle on West edge of sliding glass door (z = 0.95..1.25m)
    create_box("SlidingMasterBath_Panel_Handle", px0 + 0.055, px0 + 0.075, mb_y_slide - 0.042, mb_y_slide + 0.042, 0.95, 1.25, "Mat_MetalBrushed", col)

    # ---- LIVING-TO-BALCONY 3-PANEL FULL-HEIGHT SLIDING GLASS DOORS ----
    frame_d = 0.12
    create_box("SlidingDoor_Jamb_L", X0, X0 + 0.05, Y_BALC_N - frame_d * 0.5, Y_BALC_N + frame_d * 0.5, -0.015, CEIL_1 - EPS, "Mat_MetalDark", col)
    create_box("SlidingDoor_Jamb_R", X_LIV_E - 0.05, X_LIV_E, Y_BALC_N - frame_d * 0.5, Y_BALC_N + frame_d * 0.5, -0.015, CEIL_1 - EPS, "Mat_MetalDark", col)
    create_box("SlidingDoor_Track_B", X0 + 0.05, X_LIV_E - 0.05, Y_BALC_N - frame_d * 0.5, Y_BALC_N + frame_d * 0.5, -0.015, 0.03, "Mat_MetalDark", col)
    create_box("SlidingDoor_Track_T", X0 + 0.05, X_LIV_E - 0.05, Y_BALC_N - frame_d * 0.5, Y_BALC_N + frame_d * 0.5, CEIL_1 - 0.06, CEIL_1 - EPS, "Mat_MetalDark", col)

    panel_w = (X_LIV_E - X0 - 0.10) / 3.0 + 0.04
    panels = [
        ("SlidingDoor_Panel_1", X0 + 0.05, Y_BALC_N - 0.032),
        ("SlidingDoor_Panel_2", X0 + 0.05 + panel_w - 0.06, Y_BALC_N),
        ("SlidingDoor_Panel_3_Ajar", X0 + 0.05 + 1.55 * (panel_w - 0.04), Y_BALC_N + 0.032),
    ]
    st_b = 0.045
    for pname, px0_b, py_b in panels:
        px1_b = px0_b + panel_w
        z_lo_b, z_hi_b = 0.03 + EPS, CEIL_1 - 0.06 - EPS
        create_box(f"{pname}_L", px0_b, px0_b + st_b, py_b - 0.014, py_b + 0.014, z_lo_b, z_hi_b, "Mat_MetalDark", col)
        create_box(f"{pname}_R", px1_b - st_b, px1_b, py_b - 0.014, py_b + 0.014, z_lo_b, z_hi_b, "Mat_MetalDark", col)
        create_box(f"{pname}_B", px0_b + st_b, px1_b - st_b, py_b - 0.014, py_b + 0.014, z_lo_b, z_lo_b + st_b, "Mat_MetalDark", col)
        create_box(f"{pname}_T", px0_b + st_b, px1_b - st_b, py_b - 0.014, py_b + 0.014, z_hi_b - st_b, z_hi_b, "Mat_MetalDark", col)
        create_box(f"{pname}_Glass", px0_b + st_b, px1_b - st_b, py_b - 0.005, py_b + 0.005, z_lo_b + st_b, z_hi_b - st_b, "Mat_ClearGlass", col)


def build_window_wall(name, axis, pos, span0, span1, z0, z1, num_bays, col_name):
    ft = 0.05
    mt = 0.035
    d = 0.08
    transom_z = z0 + 0.42

    def box_oriented(suffix, s0, s1, za, zb, mat, thickness=d):
        if axis == "x":
            create_box(f"{name}_{suffix}", s0, s1, pos - thickness * 0.5, pos + thickness * 0.5, za, zb, mat, col_name)
        else:
            create_box(f"{name}_{suffix}", pos - thickness * 0.5, pos + thickness * 0.5, s0, s1, za, zb, mat, col_name)

    box_oriented("Frame_L", span0, span0 + ft, z0, z1, "Mat_MetalDark")
    box_oriented("Frame_R", span1 - ft, span1, z0, z1, "Mat_MetalDark")
    box_oriented("Frame_B", span0 + ft, span1 - ft, z0, z0 + ft, "Mat_MetalDark")
    box_oriented("Frame_T", span0 + ft, span1 - ft, z1 - ft, z1, "Mat_MetalDark")

    inner_span = (span1 - span0) - 2 * ft
    bay_w = inner_span / num_bays
    for i in range(num_bays):
        b0 = span0 + ft + i * bay_w
        b1 = b0 + bay_w
        if i > 0:
            box_oriented(f"Mullion_{i}", b0 - mt * 0.5, b0 + mt * 0.5, z0 + ft, z1 - ft, "Mat_MetalDark", thickness=0.06)
        g0 = b0 + (mt * 0.5 if i > 0 else 0.0)
        g1 = b1 - (mt * 0.5 if i < num_bays - 1 else 0.0)
        box_oriented(f"Transom_{i}", g0, g1, transom_z - mt * 0.5, transom_z + mt * 0.5, "Mat_MetalDark", thickness=0.06)
        box_oriented(f"GlassLow_{i}", g0, g1, z0 + ft, transom_z - mt * 0.5, "Mat_ClearGlass", thickness=0.012)
        box_oriented(f"GlassTop_{i}", g0, g1, transom_z + mt * 0.5, z1 - ft, "Mat_ClearGlass", thickness=0.012)


def build_windows():
    col = "05_Windows"
    build_window_wall("Window_Study_South", "x", Y0 + 0.05, X_STU_W + EPS, X_STU_E - EPS, BW_H + EPS, CEIL_1 - EPS, num_bays=2, col_name=col)
    build_window_wall("Window_Bed2_South", "x", Y0 + 0.05, X_BED2_W + EPS, X_BED2_E - EPS, BW_H + EPS, CEIL_1 - EPS, num_bays=3, col_name=col)
    build_window_wall("Window_Master_South", "x", Y0 + 0.05, X_MB_W + EPS, X_MB_BW_IN + 0.10 - EPS, BW_H + EPS, CEIL_1 - EPS, num_bays=3, col_name=col)
    build_window_wall("Window_Master_East", "y", X_EAST - 0.05, Y_BW_N + 0.15 + EPS, Y_HALL_N - EPS, BW_H + EPS, CEIL_1 - EPS, num_bays=4, col_name=col)


def build_kitchen():
    col = "06_Kitchen"

    # ---- 1. CABINET (CB): 29cm deep, floor-to-ceiling (2.70m) ----
    cb_y0, cb_y1 = 6.35, Y_ENT_N - EPS
    create_box("CB_Cabinet_Plinth", X0 + EPS, X0 + CB_D - 0.02, cb_y0, cb_y1, EPS, 0.08, "Mat_WoodTrim", col)
    create_box("CB_Cabinet_Body", X0 + EPS, X0 + CB_D, cb_y0, cb_y1, 0.08, CEIL_1 - EPS, "Mat_CabinetWhite", col)

    # ---- 2. KITCHEN COUNTER (KB): 245w x 80d x 90h (15 inset with kitchen_counter texture, 4 border) ----
    # Center of East (kitchen aisle) side has a recessed bay for the 60w x 81h Toshiba washing machine!
    kb_x0 = 2.25
    kb_x1 = kb_x0 + KB_DEPTH  # 3.05
    kb_y0 = Y_LIV_CEIL_N      # 4.65
    kb_y1 = kb_y0 + KB_LEN    # 7.10
    b = KB_BORDER             # 0.04m

    # Washing machine centered along KB (y_mid = 5.875), 60cm wide -> 62cm bay (y = 5.565..6.185)
    wm_yc = (kb_y0 + kb_y1) * 0.5   # 5.875
    wm_bay_y0 = wm_yc - 0.31        # 5.565
    wm_bay_y1 = wm_yc + 0.31        # 6.185
    wm_back_x = kb_x0 + KB_INSET + 0.05  # 2.45 (5cm solid backing panel on West inset side!)

    # Sink (ks): 53w x 40d x 25h interior depth sunk cleanly into KB near entrance/North end
    ks_x0 = kb_x0 + KB_INSET + 0.14   # 2.54
    ks_x1 = ks_x0 + KS_D              # 2.94
    ks_y1 = kb_y1 - 0.16              # 6.94
    ks_y0 = ks_y1 - KS_W              # 6.41
    st = 0.014
    ks_inner_bot = KB_H - KS_H        # 0.65m -> exact 25cm interior depth below 0.90m counter top!
    ks_outer_bot = ks_inner_bot - st  # 0.636m

    # Keep `KB_Cabinet_Base` name on the continuous West inset backing panel so Three.js Dining/Kitchen split works!
    create_box("KB_Cabinet_Base", kb_x0 + KB_INSET, wm_back_x, kb_y0 + b, kb_y1 - b, EPS, KB_H - b, "Mat_KitchenCounter", col)
    # East (washer-side) base cabinet wings flanking the centered washing machine bay -> WHITE cabinet material!
    create_box("KB_Cabinet_SouthWing", wm_back_x, kb_x1, kb_y0 + b, wm_bay_y0, EPS, KB_H - b, "Mat_CabinetWhite", col)
    # North wing split cleanly around the 25cm deep recessed sink cavity so basin is 100% hollow!
    create_box("KB_Cabinet_NorthWing_Low", wm_back_x, kb_x1, wm_bay_y1, kb_y1 - b, EPS, ks_outer_bot - EPS, "Mat_CabinetWhite", col)
    create_box("KB_Cabinet_NorthWing_S", wm_back_x, kb_x1, wm_bay_y1, ks_y0 - EPS, ks_outer_bot, KB_H - b, "Mat_CabinetWhite", col)
    create_box("KB_Cabinet_NorthWing_N", wm_back_x, kb_x1, ks_y1 + EPS, kb_y1 - b, ks_outer_bot, KB_H - b, "Mat_CabinetWhite", col)
    create_box("KB_Cabinet_NorthWing_W", wm_back_x, ks_x0 - EPS, ks_y0 - EPS, ks_y1 + EPS, ks_outer_bot, KB_H - b, "Mat_CabinetWhite", col)
    create_box("KB_Cabinet_NorthWing_E", ks_x1 + EPS, kb_x1, ks_y0 - EPS, ks_y1 + EPS, ks_outer_bot, KB_H - b, "Mat_CabinetWhite", col)

    # Toshiba Washing Machine under KB (East side, centered):
    # 60cm wide x 81cm tall (5cm clear margin below 86cm slab underside) x 57cm deep,
    # front flush with East edge of KB with 2.5cm margin (x = 3.025 vs kb_x1 = 3.05)!
    create_appliance_box(
        "KB_WashingMachine",
        wm_back_x + 0.005,
        kb_x1 - 0.025,
        wm_yc - 0.30,
        wm_yc + 0.30,
        EPS,
        0.81,
        front_face="+x",
        front_mat_name="Mat_WashingMachineFront",
        body_mat_name="Mat_WasherBody",
        col_name=col,
    )

    create_box("KB_Waterfall_South", kb_x0, kb_x1, kb_y0, kb_y0 + b, EPS, KB_H - b, "Mat_KitchenCounter", col)
    create_box("KB_Waterfall_North", kb_x0, kb_x1, kb_y1 - b, kb_y1 - EPS, EPS, KB_H - b, "Mat_KitchenCounter", col)
    create_box("KB_Inset_BottomBorder", kb_x0, kb_x0 + KB_INSET, kb_y0 + b, kb_y1 - b, EPS, b, "Mat_KitchenCounter", col)

    zt0, zt1 = KB_H - b, KB_H
    create_box("KB_Top_SouthOfSink", kb_x0, kb_x1, kb_y0, ks_y0, zt0, zt1, "Mat_KitchenCounter", col)
    create_box("KB_Top_NorthOfSink", kb_x0, kb_x1, ks_y1, kb_y1 - EPS, zt0, zt1, "Mat_KitchenCounter", col)
    create_box("KB_Top_WestOfSink", kb_x0, ks_x0, ks_y0, ks_y1, zt0, zt1, "Mat_KitchenCounter", col)
    create_box("KB_Top_EastOfSink", ks_x1, kb_x1, ks_y0, ks_y1, zt0, zt1, "Mat_KitchenCounter", col)

    # Recessed brushed-metallic Sink Basin (ks): exact 25cm interior depth (z = 0.65..0.90) on sides & bottom!
    create_box("KS_Basin_Floor", ks_x0, ks_x1, ks_y0, ks_y1, ks_outer_bot, ks_inner_bot, "Mat_MetalBrushed", col)
    create_box("KS_Basin_West", ks_x0, ks_x0 + st, ks_y0, ks_y1, ks_inner_bot, KB_H, "Mat_MetalBrushed", col)
    create_box("KS_Basin_East", ks_x1 - st, ks_x1, ks_y0, ks_y1, ks_inner_bot, KB_H, "Mat_MetalBrushed", col)
    create_box("KS_Basin_South", ks_x0 + st, ks_x1 - st, ks_y0, ks_y0 + st, ks_inner_bot, KB_H, "Mat_MetalBrushed", col)
    create_box("KS_Basin_North", ks_x0 + st, ks_x1 - st, ks_y1 - st, ks_y1, ks_inner_bot, KB_H, "Mat_MetalBrushed", col)
    create_cylinder("KS_Drain", (ks_x0 + ks_x1) * 0.5, (ks_y0 + ks_y1) * 0.5, ks_inner_bot, ks_inner_bot + 0.003, 0.038, "Mat_MetalDark", col)
    create_box("KS_Rim_W", ks_x0 - 0.012, ks_x0 + st, ks_y0 - 0.012, ks_y1 + 0.012, KB_H + EPS, KB_H + 0.006, "Mat_MetalBrushed", col)
    create_box("KS_Rim_E", ks_x1 - st, ks_x1 + 0.012, ks_y0 - 0.012, ks_y1 + 0.012, KB_H + EPS, KB_H + 0.006, "Mat_MetalBrushed", col)
    create_box("KS_Rim_S", ks_x0 + st, ks_x1 - st, ks_y0 - 0.012, ks_y0 + st, KB_H + EPS, KB_H + 0.006, "Mat_MetalBrushed", col)
    create_box("KS_Rim_N", ks_x0 + st, ks_x1 - st, ks_y1 - st, ks_y1 + 0.012, KB_H + EPS, KB_H + 0.006, "Mat_MetalBrushed", col)

    # ---- 3. OPPOSITE KITCHEN WALL (SWAPPED: Stove on LEFT/North entrance side, Enclave on RIGHT/South Bath 2 side!) ----
    opp_d = 0.62
    opp_x0 = X_KIT_E - opp_d        # 4.03
    opp_x1 = X_KIT_E - 0.002        # 4.648
    opp_y0 = Y_HALL_N               # 4.65
    opp_y1 = 7.25                   # 7.25

    t2 = TRIM_2
    create_box("Kitchen_Trim2_South", opp_x0, opp_x1, opp_y0, opp_y0 + t2, EPS, CEIL_1 - EPS, "Mat_WoodTrim", col)
    create_box("Kitchen_Trim2_North", opp_x0, opp_x1, opp_y1 - t2, opp_y1, EPS, CEIL_1 - EPS, "Mat_WoodTrim", col)
    create_box("Kitchen_Trim2_Top", opp_x0, opp_x1, opp_y0 + t2, opp_y1 - t2, CEIL_1 - t2, CEIL_1 - EPS, "Mat_WoodTrim", col)

    # Stove section (1.15m wide) on the LEFT when viewing East towards wall = North / entrance side!
    st_y1 = opp_y1 - t2             # 7.18
    st_y0 = st_y1 - STOVE_W         # 6.03
    create_box("Kitchen_Stove_Base", opp_x0 + 0.02, opp_x1, st_y0, st_y1, EPS, KB_H - 0.04, "Mat_CabinetWhite", col)
    create_box("Kitchen_Stove_Counter", opp_x0, opp_x1, st_y0, st_y1, KB_H - 0.04, KB_H, "Mat_KitchenCounter", col)
    create_box("Kitchen_Cooktop", opp_x0 + 0.06, opp_x1 - 0.08, st_y0 + 0.16, st_y1 - 0.16, KB_H + EPS, KB_H + 0.012, "Mat_Cooktop", col)
    create_box("Kitchen_Stove_Backsplash", opp_x1 - 0.015, opp_x1, st_y0, st_y1, KB_H + EPS, 1.55, "Mat_KitchenCounter", col)
    create_box("Kitchen_UpperCab_Stove", opp_x0 + 0.22, opp_x1, st_y0, st_y1, 1.55, CEIL_1 - t2 - EPS, "Mat_CabinetWhite", col)

    # Vertical woodtrim divider between Stove (left) and Enclave (right)
    div_t = 0.04
    create_box("Kitchen_Enclave_Divider", opp_x0, opp_x1, st_y0 - div_t, st_y0, EPS, CEIL_1 - t2 - EPS, "Mat_WoodTrim", col)

    # Tall Enclave on the RIGHT when viewing East = South / Bath 2 side (y = 4.72..5.99, width = 1.27m):
    #   (a) Right (South, y = 4.74..5.37): 2-door dark gunmetal Refrigerator (63w x 178h)
    #   (b) Left of Refrigerator (North, y = 5.39..5.99): White cabinet column with 3 stacked Gaggenau appliances
    #       (bottom 60cm taller oven + middle 45cm + top 45cm = top aligned flush at 178cm with fridge!)
    enc_y0 = opp_y0 + t2            # 4.72
    enc_y1 = st_y0 - div_t          # 5.99
    fridge_top = 1.78

    # Upper white cabinet above fridge & stacked appliances (5cm vent gap -> starts at z = 1.83)
    create_box("Kitchen_Enclave_TopCab", opp_x0 + 0.02, opp_x1, enc_y0, enc_y1, fridge_top + 0.05, CEIL_1 - t2 - EPS, "Mat_CabinetWhite", col)

    # (a) Refrigerator on the RIGHT (South side of enclave: y = 4.74..5.37)
    fr_y0, fr_y1 = enc_y0 + 0.02, enc_y0 + 0.65   # 4.74..5.37 (63 cm wide)
    create_box("Kitchen_Fridge_FeetL", opp_x0 + 0.08, opp_x1 - 0.06, fr_y0 + 0.03, fr_y0 + 0.08, EPS, 0.03, "Mat_MetalDark", col)
    create_box("Kitchen_Fridge_FeetR", opp_x0 + 0.08, opp_x1 - 0.06, fr_y1 - 0.08, fr_y1 - 0.03, EPS, 0.03, "Mat_MetalDark", col)
    create_box("Kitchen_Fridge_Body", opp_x0 + 0.035, opp_x1 - 0.02, fr_y0, fr_y1, 0.03, fridge_top, "Mat_FridgeMetal", col)
    # Two-door Sharp Plasmacluster front: upper freezer door + lower fridge door with crisp 1.4cm shadow gap
    create_box("Kitchen_Fridge_DoorLower", opp_x0 + 0.004, opp_x0 + 0.033, fr_y0 + 0.002, fr_y1 - 0.002, 0.04, 1.225, "Mat_FridgeMetal", col)
    create_box("Kitchen_Fridge_DoorUpper", opp_x0 + 0.004, opp_x0 + 0.033, fr_y0 + 0.002, fr_y1 - 0.002, 1.240, fridge_top - 0.002, "Mat_FridgeMetal", col)
    # Recessed brushed-steel vertical side handle trims along left (+Y) edge of doors (matching refridgerator.jpeg)
    create_box("Kitchen_Fridge_HandleLower", opp_x0 - 0.002, opp_x0 + 0.006, fr_y1 - 0.024, fr_y1 - 0.006, 0.72, 1.205, "Mat_MetalBrushed", col)
    create_box("Kitchen_Fridge_HandleUpper", opp_x0 - 0.002, opp_x0 + 0.006, fr_y1 - 0.024, fr_y1 - 0.006, 1.26, 1.66, "Mat_MetalBrushed", col)
    # Small metallic Plasmacluster emblem in upper-right corner (South-top of upper door)
    create_box("Kitchen_Fridge_Emblem", opp_x0 + 0.001, opp_x0 + 0.004, fr_y0 + 0.035, fr_y0 + 0.062, 1.70, 1.735, "Mat_MetalBrushed", col)

    # (b) White cabinet tower + 3 stacked Gaggenau appliances to the LEFT of fridge (y = 5.39..5.99, 60cm wide)
    ap_y0, ap_y1 = fr_y1 + 0.02, enc_y1   # 5.39..5.99 (60 cm wide)
    side_t = 0.018
    # White cabinet plinth base (z = 0..0.24) + side stiles + slim shelves between the 3 stacked appliances
    create_box("Kitchen_AppCab_Plinth", opp_x0 + 0.015, opp_x1, ap_y0, ap_y1, EPS, 0.24, "Mat_CabinetWhite", col)
    create_box("Kitchen_AppCab_SideS", opp_x0 + 0.015, opp_x1, ap_y0, ap_y0 + side_t, 0.24, fridge_top, "Mat_CabinetWhite", col)
    create_box("Kitchen_AppCab_SideN", opp_x0 + 0.015, opp_x1, ap_y1 - side_t, ap_y1, 0.24, fridge_top, "Mat_CabinetWhite", col)
    create_box("Kitchen_AppCab_Shelf1", opp_x0 + 0.015, opp_x1, ap_y0 + side_t, ap_y1 - side_t, 0.84, 0.86, "Mat_CabinetWhite", col)
    create_box("Kitchen_AppCab_Shelf2", opp_x0 + 0.015, opp_x1, ap_y0 + side_t, ap_y1 - side_t, 1.31, 1.33, "Mat_CabinetWhite", col)
    # White filler panel between top of appliance column (1.78) and upper enclave cabinet (1.83)
    create_box("Kitchen_AppCab_TopStrip", opp_x0 + 0.015, opp_x1, ap_y0, ap_y1, fridge_top, fridge_top + 0.05 - EPS, "Mat_CabinetWhite", col)

    # Appliance 1 (Bottom - taller 60cm Gaggenau oven with matching bezel margins & logo scale!)
    create_appliance_box(
        "Kitchen_Appliance_1_BottomTall",
        opp_x0 + 0.002, opp_x1 - 0.02,
        ap_y0 + side_t + EPS, ap_y1 - side_t - EPS,
        0.24 + EPS, 0.84 - EPS,
        front_face="-x",
        front_mat_name="Mat_ApplianceTall",
        body_mat_name="Mat_MetalDark",
        col_name=col,
    )
    # Appliance 2 (Middle - 45cm Gaggenau)
    create_appliance_box(
        "Kitchen_Appliance_2_Mid",
        opp_x0 + 0.002, opp_x1 - 0.02,
        ap_y0 + side_t + EPS, ap_y1 - side_t - EPS,
        0.86 + EPS, 1.31 - EPS,
        front_face="-x",
        front_mat_name="Mat_ApplianceStd",
        body_mat_name="Mat_MetalDark",
        col_name=col,
    )
    # Appliance 3 (Top - 45cm Gaggenau, top = 1.78m flush with refrigerator top!)
    create_appliance_box(
        "Kitchen_Appliance_3_Top",
        opp_x0 + 0.002, opp_x1 - 0.02,
        ap_y0 + side_t + EPS, ap_y1 - side_t - EPS,
        1.33 + EPS, fridge_top - EPS,
        front_face="-x",
        front_mat_name="Mat_ApplianceStd",
        body_mat_name="Mat_MetalDark",
        col_name=col,
    )


def build_bathroom_vanity(prefix, x0, x1, y0, y1, front_side, col):
    """
    Build a floating bathroom vanity (30cm bottom gap -> 70cm total top height):
      - 4cm thick black/gold marble countertop (z = 0.66..0.70m)
      - Below that (z = 0.30..0.66m): dark woodtrim carcass + 3 even-width dark woodtrim cabinet doors
        with crisp 5mm shadow reveal seams.
    `front_side`: '-x' (Bath 2 facing West) or '+x' (Master Bath facing East).
    """
    slab_t = 0.04
    z_bot = BATH_GAP                    # 0.30m
    z_slab_bot = BATH_COUNTER_TOP - slab_t  # 0.66m
    z_top = BATH_COUNTER_TOP            # 0.70m

    # 1. 4 cm marble countertop slab
    create_box(f"{prefix}_CounterTop", x0, x1, y0, y1, z_slab_bot, z_top, "Mat_BathroomCounter", col)

    # 2. Recessed dark woodtrim cabinet carcass + 3 even-width cabinet door fronts
    door_t = 0.018
    overhang = 0.012
    gap = 0.005
    if front_side == "-x":
        fx0, fx1 = x0 + overhang, x0 + overhang + door_t
        cx0, cx1 = fx1 + EPS, x1
    else:
        fx0, fx1 = x1 - overhang - door_t, x1 - overhang
        cx0, cx1 = x0, fx0 - EPS

    # Carcass box behind doors (slightly inset 2mm at top/sides so door reveals read cleanly)
    create_box(f"{prefix}_Cabinet_Carcass", cx0, cx1, y0 + 0.004, y1 - 0.004, z_bot, z_slab_bot - EPS, "Mat_WoodTrim", col)

    # 3 even-width dark woodtrim cabinet door panels along Y
    n_cabs = 3
    total_w = (y1 - y0) - gap * (n_cabs - 1)
    cab_w = total_w / n_cabs
    for i in range(n_cabs):
        dy0 = y0 + i * (cab_w + gap)
        dy1 = dy0 + cab_w
        create_box(
            f"{prefix}_CabinetDoor_{i+1}",
            fx0,
            fx1,
            dy0,
            dy1,
            z_bot + 0.002,
            z_slab_bot - 0.006,  # 6mm top finger-pull shadow reveal under the 4cm marble top
            "Mat_WoodTrim",
            col,
        )


def build_bathrooms():
    col = "07_Bathrooms"

    # ---- BATHROOM 2 ----
    b2_lx0 = X_B2_E - BATH2_LEDGE_D
    b2_lx1 = X_B2_E - 0.010
    b2_ly0 = Y_BATH_S + 0.08
    b2_ly1 = Y_BATH_N - 0.10
    build_bathroom_vanity("Bath2", b2_lx0, b2_lx1, b2_ly0, b2_ly1, front_side="-x", col=col)

    m_z0, m_z1 = 1.12, 2.32
    create_box("Bath2_MirrorCabinet_Box", b2_lx1 - MIRROR_D, b2_lx1, b2_ly0 + 0.04, b2_ly1 - 0.04, m_z0, m_z1, "Mat_WoodTrim", col)
    create_box("Bath2_Mirror_Glass", b2_lx1 - MIRROR_D - 0.008, b2_lx1 - MIRROR_D - EPS, b2_ly0 + 0.05, b2_ly1 - 0.05, m_z0 + 0.01, m_z1 - 0.01, "Mat_Mirror", col)

    # Bath 2 low 4cm marble shower floor curb directly under the frosted glass shower wall (marble block removed!)
    create_box("Bath2_Shower_Curb", 5.62, 5.68, Y_BATH_S + 0.01, Y_BATH_N - 0.01, -0.007, 0.04, "Mat_Marble", col)

    # ---- BATHROOM 1 (MASTER BATH) ----
    b1_lx0 = X_MBATH_W + 0.010
    b1_lx1 = X_MBATH_W + BATH1_LEDGE_D
    b1_ly0 = Y_BATH_S + 0.08
    b1_ly1 = Y_BATH_N - 0.10
    build_bathroom_vanity("MasterBath", b1_lx0, b1_lx1, b1_ly0, b1_ly1, front_side="+x", col=col)

    create_box("MasterBath_MirrorCabinet_Box", b1_lx0, b1_lx0 + MIRROR_D, b1_ly0 + 0.04, b1_ly1 - 0.04, m_z0, m_z1, "Mat_WoodTrim", col)
    create_box("MasterBath_Mirror_Glass", b1_lx0 + MIRROR_D + EPS, b1_lx0 + MIRROR_D + 0.008, b1_ly0 + 0.05, b1_ly1 - 0.05, m_z0 + 0.01, m_z1 - 0.01, "Mat_Mirror", col)

    create_box("MasterBath_Shower_Curb", 10.48, 10.54, Y_BATH_S, Y_BATH_N - 0.010, -0.007, 0.05, "Mat_Marble", col)
    create_box("MasterBath_Shower_Glass", 10.503, 10.517, Y_BATH_S + 0.65, Y_BATH_N - 0.02, 0.05 + EPS, 2.15, "Mat_ClearGlass", col)

    # ---- SHOWER HEADS (Ceiling-mounted, non-recessed, prefixed `CeilingShower_` to hide with ceilings) ----
    # ---- & CONCEALED CHROME SHOWER MIXER KNOBS (at 95cm height, matching _refs/shower-head.HEIC & shower-knob.HEIC) ----
    def create_rain_showerhead(name, cx, cy, ceil_z):
        """Square 28x28cm polished chrome ceiling rain showerhead on 12cm drop arm with nozzle grid."""
        bm = bmesh.new()
        # 1. Circular ceiling escutcheon plate flush against ceiling
        bmesh.ops.create_cone(
            bm, cap_ends=True, segments=20, radius1=0.032, radius2=0.032, depth=0.008,
            matrix=Matrix.Translation((cx, cy, ceil_z - 0.004)),
        )
        # 2. 12cm vertical chrome drop arm
        arm_len = 0.12
        bmesh.ops.create_cone(
            bm, cap_ends=True, segments=16, radius1=0.010, radius2=0.010, depth=arm_len,
            matrix=Matrix.Translation((cx, cy, ceil_z - 0.008 - arm_len * 0.5)),
        )
        # 3. Ball swivel collar
        head_top = ceil_z - 0.008 - arm_len - 0.012
        bmesh.ops.create_cone(
            bm, cap_ends=True, segments=16, radius1=0.016, radius2=0.013, depth=0.016,
            matrix=Matrix.Translation((cx, cy, head_top + 0.008)),
        )
        # 4. Square 28x28cm x 1.5cm rain head body
        head_w = 0.28
        head_t = 0.015
        head_bot = head_top - head_t
        bmesh.ops.create_cube(
            bm, size=1.0,
            matrix=Matrix.Translation((cx, cy, head_bot + head_t * 0.5)) @ Matrix.Diagonal((head_w, head_w, head_t, 1.0)),
        )
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        obj.data.materials.append(MATERIALS["Mat_Chrome"])
        link_obj(obj, "03_Ceilings")

        # 5. Subtle 7x7 nozzle grid on underside face (separate dark-blue/rubber nozzle material)
        bm_n = bmesh.new()
        grid = 7
        span = head_w - 0.045
        step = span / (grid - 1)
        for ix in range(grid):
            for iy in range(grid):
                nx = cx - span * 0.5 + ix * step
                ny = cy - span * 0.5 + iy * step
                bmesh.ops.create_cone(
                    bm_n, cap_ends=True, segments=6, radius1=0.0032, radius2=0.0022, depth=0.004,
                    matrix=Matrix.Translation((nx, ny, head_bot - 0.002)),
                )
        bmesh.ops.recalc_face_normals(bm_n, faces=bm_n.faces)
        n_mesh = bpy.data.meshes.new(f"{name}_Nozzles")
        bm_n.to_mesh(n_mesh)
        bm_n.free()
        n_obj = bpy.data.objects.new(f"{name}_Nozzles", n_mesh)
        n_obj.data.materials.append(MATERIALS["Mat_ShowerNozzle"])
        link_obj(n_obj, "03_Ceilings")

    def create_shower_knob(name, wall_x, cy, cz, face_dir):
        """
        Model the antoniolupi polished chrome concealed shower mixer from _refs/shower-knob.HEIC:
          - 12cm W x 18cm H x 0.8cm beveled rectangular wall plate centered at (wall_x, cy, cz)
          - Upper horizontal cylindrical mixer barrel + flat downward-pointing lever handle
          - Lower smaller cylindrical diverter pin below the mixer
        `face_dir`: +1.0 (facing East from West wall) or -1.0 (facing West from East wall).
        """
        bm = bmesh.new()
        plate_w = 0.12
        plate_h = 0.18
        plate_t = 0.008

        # 1. Vertical rectangular chrome backplate flush against tiled shower wall
        bmesh.ops.create_cube(
            bm, size=1.0,
            matrix=Matrix.Translation((wall_x + face_dir * plate_t * 0.5, cy, cz))
            @ Matrix.Diagonal((plate_t, plate_w, plate_h, 1.0)),
        )
        # 2. Upper cylindrical mixer barrel (r=2.5cm, protruding 5.6cm from plate)
        mix_z = cz + 0.032
        mix_len = 0.056
        bmesh.ops.create_cone(
            bm, cap_ends=True, segments=24, radius1=0.025, radius2=0.024, depth=mix_len,
            matrix=Matrix.Translation((wall_x + face_dir * (plate_t + mix_len * 0.5), cy, mix_z))
            @ Matrix.Rotation(math.pi * 0.5, 4, "Y"),
        )
        # Front cap collar slightly stepped
        cap_x = wall_x + face_dir * (plate_t + mix_len + 0.006)
        bmesh.ops.create_cone(
            bm, cap_ends=True, segments=24, radius1=0.025, radius2=0.023, depth=0.012,
            matrix=Matrix.Translation((cap_x, cy, mix_z))
            @ Matrix.Rotation(math.pi * 0.5, 4, "Y"),
        )
        # 3. Sleek flat downward-pointing chrome mixer lever (1.8cm wide x 1.0cm thick x 9.5cm long)
        lev_x = wall_x + face_dir * (plate_t + mix_len + 0.006)
        lev_len = 0.095
        bmesh.ops.create_cube(
            bm, size=1.0,
            matrix=Matrix.Translation((lev_x, cy, mix_z - lev_len * 0.5 + 0.012))
            @ Matrix.Diagonal((0.012, 0.018, lev_len, 1.0)),
        )
        # 4. Lower cylindrical diverter pull pin (r=0.95cm, protruding 4.4cm from plate)
        div_z = cz - 0.036
        div_len = 0.044
        bmesh.ops.create_cone(
            bm, cap_ends=True, segments=18, radius1=0.0095, radius2=0.0085, depth=div_len,
            matrix=Matrix.Translation((wall_x + face_dir * (plate_t + div_len * 0.5), cy, div_z))
            @ Matrix.Rotation(math.pi * 0.5, 4, "Y"),
        )
        # Diverter tip knob
        bmesh.ops.create_cone(
            bm, cap_ends=True, segments=18, radius1=0.011, radius2=0.011, depth=0.010,
            matrix=Matrix.Translation((wall_x + face_dir * (plate_t + div_len + 0.005), cy, div_z))
            @ Matrix.Rotation(math.pi * 0.5, 4, "Y"),
        )

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        obj.data.materials.append(MATERIALS["Mat_Chrome"])
        link_obj(obj, col)

    # Bathroom 2: 1 knob centered on West dark-marble wall at 95cm + 1 ceiling rain head centered in shower
    b2_sh_yc = (Y_BATH_S + Y_BATH_N) * 0.5          # 5.63m
    create_shower_knob("Bath2_ShowerKnob", X_B2_W + 0.009, b2_sh_yc, 0.95, face_dir=1.0)
    create_rain_showerhead("CeilingShower_Bath2", (X_B2_W + 5.62) * 0.5, b2_sh_yc, CEIL_1)

    # Bathroom 1 (Master Bath): 2 knobs at 95cm on East wavy wall & 2 ceiling rain heads equidistant (1/3 and 2/3 along Y!)
    mb_sh_len = Y_BATH_N - Y_BATH_S                 # 1.74m
    mb_sh_y1 = Y_BATH_S + mb_sh_len / 3.0           # 5.34m
    mb_sh_y2 = Y_BATH_S + 2.0 * mb_sh_len / 3.0     # 5.92m
    mb_sh_xc = (10.52 + X_MBATH_E) * 0.5            # 10.985m
    create_shower_knob("MasterBath_ShowerKnob_1", X_MBATH_E - 0.009, mb_sh_y1, 0.95, face_dir=-1.0)
    create_shower_knob("MasterBath_ShowerKnob_2", X_MBATH_E - 0.009, mb_sh_y2, 0.95, face_dir=-1.0)
    create_rain_showerhead("CeilingShower_MasterBath_1", mb_sh_xc, mb_sh_y1, CEIL_1)
    create_rain_showerhead("CeilingShower_MasterBath_2", mb_sh_xc, mb_sh_y2, CEIL_1)


def build_bedroom2_loft():
    """
    Bedroom 2 Loft (B2) & Stairs using black woodtrim texture:
      - Covers ENTIRE blue B2 box (x = 6.75..8.95, y = 0.60..3.45).
      - Stairs (80cm wide along North wall y = 2.65..3.45) climb WEST -> EAST (facing Bedroom 1!).
      - Steps 1..5 climb with 23cm treads (x = 6.75..7.90);
      - Last stair (Step 6) sits LEVEL with the loft platform top (z = 2.05m) and extends
        seamlessly from x = 7.90 to x = 8.95 into the main B2 loft deck!
    """
    col = "08_Bedroom2_Loft"

    loft_x0 = 6.75
    loft_x1 = X_BED2_E - EPS        # 8.949
    loft_y0 = Y_BW_N + EPS          # 0.601
    loft_y_north = Y_BED_N - EPS    # 3.449
    stair_y0 = loft_y_north - STAIR_W  # 2.649 (80cm wide stairs along North wall!)
    loft_top = LOFT_BOT + LOFT_THICK   # 2.05m

    # 5 climbing steps along West -> East (x = 6.75 .. 6.75 + 5*0.23 = 7.90), facing Master Bedroom (+X)!
    riser_h = loft_top / STAIR_COUNT   # 2.05 / 6 = 0.3417m per rise (Step 6 = 2.05m exact!)
    stair_end_x = loft_x0 + (STAIR_COUNT - 1) * STAIR_TREAD  # 7.90
    for i in range(STAIR_COUNT - 1):
        sx0 = loft_x0 + i * STAIR_TREAD
        sx1 = sx0 + STAIR_TREAD - EPS
        step_top = (i + 1) * riser_h
        create_box(f"Loft_Stair_Step_{i+1}", sx0, sx1, stair_y0 + EPS, loft_y_north, EPS, step_top, "Mat_WoodTrim", col)

    # Step 6 (last stair at full loft height z=2.05m, extending seamlessly to East wall x=8.95!)
    # Solid stair riser support under the 6th step tread (x=7.90..8.13) + seamless loft deck slab (x=7.90..8.95)
    create_box("Loft_Stair_Step_6_Deck", stair_end_x, loft_x1, stair_y0, loft_y_north, LOFT_BOT, loft_top, "Mat_WoodTrim", col)
    create_box("Loft_Stair_Step_6_Riser", stair_end_x, stair_end_x + 0.04, stair_y0 + EPS, loft_y_north, EPS, LOFT_BOT, "Mat_WoodTrim", col)

    # Main Loft Bed Platform spanning the South portion of the entire B2 box (x = 6.75..8.95, y = 0.60..2.65)
    create_box("Loft_BedPlatform", loft_x0, loft_x1, loft_y0, stair_y0 - EPS, LOFT_BOT, loft_top, "Mat_WoodTrim", col)

    # Two matte-black cylindrical steel support columns along the open West edge of the loft
    create_cylinder("Loft_Column_North", loft_x0 + 0.05, stair_y0 - 0.06, 0.0, LOFT_BOT, 0.04, "Mat_MetalDark", col)
    create_cylinder("Loft_Column_South", loft_x0 + 0.05, loft_y0 + 0.08, 0.0, LOFT_BOT, 0.04, "Mat_MetalDark", col)

    # Frameless glass balustrade + slim brushed steel top handrail along open West loft edge & North edge overlooking stairs
    bal_h = 0.80
    create_box("Loft_GlassRail_West", loft_x0, loft_x0 + 0.015, loft_y0 + 0.05, stair_y0 - 0.016, loft_top + EPS, loft_top + bal_h, "Mat_ClearGlass", col)
    create_box("Loft_GlassRail_StairEdge", loft_x0 + 0.015, stair_end_x, stair_y0 - 0.016, stair_y0 - EPS, loft_top + EPS, loft_top + bal_h, "Mat_ClearGlass", col)
    create_box("Loft_Handrail_West", loft_x0 - 0.008, loft_x0 + 0.023, loft_y0 + 0.05, stair_y0, loft_top + bal_h + EPS, loft_top + bal_h + 0.025, "Mat_MetalBrushed", col)
    create_box("Loft_Handrail_StairEdge", loft_x0 + 0.023, stair_end_x, stair_y0 - 0.025, stair_y0 + 0.008, loft_top + bal_h + EPS, loft_top + bal_h + 0.025, "Mat_MetalBrushed", col)

    # ---- UNDER-LOFT BLACK-TINTED GLASS SLIDING CLOSET DOORS (North-South at x = stair_end_x = 7.90) ----
    # Encloses East bay (x = 7.90..8.95) from South BW ledge (y = 0.60) to stair edge (y = 2.65), z = 0..1.95m
    cl_x = stair_end_x              # 7.90 (aligned with where top of stairs meets loft!)
    cl_y0 = loft_y0                 # 0.601
    cl_y1 = stair_y0 - EPS          # 2.648
    cl_z0 = EPS
    cl_z1 = LOFT_BOT - EPS          # 1.949
    tr_d = 0.075                    # dual-channel sliding track depth
    tr_h = 0.032

    # Top & bottom matte-black dual-channel tracks + North/South side jambs
    create_box("SlidingLoftCloset_Track_B", cl_x - tr_d * 0.5, cl_x + tr_d * 0.5, cl_y0, cl_y1, cl_z0, cl_z0 + tr_h, "Mat_MetalDark", col)
    create_box("SlidingLoftCloset_Track_T", cl_x - tr_d * 0.5, cl_x + tr_d * 0.5, cl_y0, cl_y1, cl_z1 - tr_h, cl_z1, "Mat_MetalDark", col)
    create_box("SlidingLoftCloset_Jamb_S", cl_x - tr_d * 0.5, cl_x + tr_d * 0.5, cl_y0, cl_y0 + 0.028, cl_z0 + tr_h, cl_z1 - tr_h, "Mat_MetalDark", col)
    create_box("SlidingLoftCloset_Jamb_N", cl_x - tr_d * 0.5, cl_x + tr_d * 0.5, cl_y1 - 0.028, cl_y1, cl_z0 + tr_h, cl_z1 - tr_h, "Mat_MetalDark", col)

    # Two overlapping dark-tinted smoked glass sliding panels (Panel 1 = South fixed/back, Panel 2 = North sliding/front)
    inner_y0, inner_y1 = cl_y0 + 0.028, cl_y1 - 0.028
    span_y = inner_y1 - inner_y0
    panel_w = span_y * 0.5 + 0.03   # ~1.026m wide per panel with 6cm center overlap
    pz0, pz1 = cl_z0 + tr_h + EPS, cl_z1 - tr_h - EPS
    ft = 0.030                      # slim matte-black aluminum frame stile

    def build_closet_panel(pname, px, py0, py1, handle_at_north):
        create_box(f"{pname}_S", px - 0.012, px + 0.012, py0, py0 + ft, pz0, pz1, "Mat_MetalDark", col)
        create_box(f"{pname}_N", px - 0.012, px + 0.012, py1 - ft, py1, pz0, pz1, "Mat_MetalDark", col)
        create_box(f"{pname}_B", px - 0.012, px + 0.012, py0 + ft, py1 - ft, pz0, pz0 + ft, "Mat_MetalDark", col)
        create_box(f"{pname}_T", px - 0.012, px + 0.012, py0 + ft, py1 - ft, pz1 - ft, pz1, "Mat_MetalDark", col)
        create_box(f"{pname}_Glass", px - 0.005, px + 0.005, py0 + ft, py1 - ft, pz0 + ft, pz1 - ft, "Mat_SmokedGlass", col)
        hy = (py1 - 0.06) if handle_at_north else (py0 + 0.06)
        create_box(f"{pname}_Handle", px - 0.026, px + 0.014, hy - 0.010, hy + 0.010, 0.86, 1.16, "Mat_MetalDark", col)

    # Panel 1 (South, back track)
    build_closet_panel("SlidingLoftCloset_Panel1", cl_x + 0.016, inner_y0, inner_y0 + panel_w, handle_at_north=False)
    # Panel 2 (North, front track — defaulted 18cm ajar South so sliding overlap is clearly visible in renders!)
    p2_ajar = 0.18
    build_closet_panel("SlidingLoftCloset_Panel2", cl_x - 0.016, inner_y1 - panel_w - p2_ajar, inner_y1 - p2_ajar, handle_at_north=True)


def build_balcony_and_planter():
    """Flush balcony woodgrain2 deck (no planter edges/curbs) + Railing RL (6cm x 170cm) resting directly on deck."""
    col = "09_Balcony"
    bx0 = X0 - 0.08
    bx1 = X_LIV_E
    deck_z = -0.015

    bar = RL_D
    z_glass_top = RL_H - 0.22
    z_top = RL_H

    def build_railing_run(prefix, axis, pos_lo, span0, span1, bays, z_start, skip_first_post=False):
        pos_mid = pos_lo + bar * 0.5

        def seg(suffix, s0, s1, za, zb, mat, thick=bar):
            if axis == "x":
                create_box(f"{prefix}_{suffix}", s0, s1, pos_mid - thick * 0.5, pos_mid + thick * 0.5, za, zb, mat, col)
            else:
                create_box(f"{prefix}_{suffix}", pos_mid - thick * 0.5, pos_mid + thick * 0.5, s0, s1, za, zb, mat, col)

        bay_len = (span1 - span0) / bays
        post_ranges = []
        for i in range(bays + 1):
            p = span0 + i * bay_len
            p0 = p if i == 0 else (p - bar if i == bays else p - bar * 0.5)
            p1 = p0 + bar
            post_ranges.append((p0, p1))
            if not (skip_first_post and i == 0):
                seg(f"Post_{i}", p0, p1, z_start, z_top, "Mat_MetalBrushed", thick=bar)

        for i in range(bays):
            g0 = post_ranges[i][1]
            g1 = post_ranges[i + 1][0]
            seg(f"Rail_Bottom_{i}", g0, g1, z_start, z_start + 0.04, "Mat_MetalBrushed", thick=bar)
            seg(f"Rail_MidTop_{i}", g0, g1, z_glass_top - 0.04, z_glass_top, "Mat_MetalBrushed", thick=bar)
            seg(f"Rail_Crown_{i}", g0, g1, z_top - 0.04, z_top, "Mat_MetalBrushed", thick=bar)
            seg(f"Glass_{i}", g0, g1, z_start + 0.04, z_glass_top - 0.04, "Mat_ClearGlass", thick=0.012)

    build_railing_run("RL_South", "x", Y0 + 0.01, bx0, bx1, bays=3, z_start=deck_z, skip_first_post=False)
    # West railing wraps ONLY the former planter corner (Y0..Y_PLANTER_N), meeting Wall_West_Balcony cleanly!
    build_railing_run("RL_West", "y", bx0 + 0.01, Y0 + 0.01, Y_PLANTER_N, bays=1, z_start=deck_z, skip_first_post=True)


# ==============================================================================
# IMPORT & INSTANCE OPTIMIZED 3D MODELS (1024x1024 textures, decimated meshes)
# ==============================================================================
def import_glb_objects(glb_filename: str):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(MOD_DIR, glb_filename))
    added = [o for o in bpy.data.objects if o not in before]
    # Keep only mesh objects (apply transforms so world placement is trivial)
    meshes = [o for o in added if o.type == "MESH"]
    empties = [o for o in added if o.type != "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    if meshes:
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for e in empties:
        bpy.data.objects.remove(e, do_unlink=True)
    return meshes


def place_asset_instances(glb_filename: str, placements: list, col_name: str):
    """
    Import an optimized GLB once and place clean instanced copies (sharing mesh data
    to keep .blend, GLB, and USDZ file sizes compact!).
    `placements`: list of (name_prefix, (x, y, z), rot_z_deg)
    """
    template_meshes = import_glb_objects(glb_filename)
    for idx, (prefix, loc, rot_z_deg) in enumerate(placements):
        for m_i, tmpl in enumerate(template_meshes):
            if idx == 0:
                obj = tmpl
            else:
                obj = tmpl.copy()  # Shares mesh + material datablocks!
            suffix = "" if len(template_meshes) == 1 else f"_{m_i}"
            # Preserve CeilingLamp_ prefix so Three.js cutaway auto-hides pendant lamps with ceilings!
            obj.name = f"{prefix}{suffix}"
            obj.rotation_mode = "XYZ"
            obj.location = loc
            obj.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
            link_obj(obj, col_name)


def build_fixtures_and_lights():
    # 1. Bathroom Sinks (vessel bowl + wall-mounted faucet flush against vanity wall, z = 0.70m)
    # Local asset: back wall plate at y = 0, bowl extends into -Y
    # Bath 2: East wall at x = X_B2_E - 0.010 (7.14), facing West (-X) -> rot_z = -90 deg (+Y -> +X wall)
    # Master Bath: West wall at x = X_MBATH_W + 0.010 (8.82), facing East (+X) -> rot_z = +90 deg (+Y -> -X wall)
    place_asset_instances(
        "bathroom_sink.glb",
        [
            ("Bath2_Sink", (X_B2_E - 0.012, 5.62, BATH_COUNTER_TOP), -90.0),
            ("MasterBath_Sink", (X_MBATH_W + 0.012, 5.62, BATH_COUNTER_TOP), 90.0),
        ],
        col_name="07_Bathrooms",
    )

    # 2. Toilets (modern low-profile tankless toilets, back flush against North wall y = Y_BATH_N - 0.012, facing South -Y)
    place_asset_instances(
        "toilet.glb",
        [
            ("Bath2_Toilet", (6.15, Y_BATH_N - 0.015, -0.008), 0.0),
            ("MasterBath_Toilet", (9.95, Y_BATH_N - 0.015, -0.008), 0.0),
        ],
        col_name="07_Bathrooms",
    )

    # 3. Clean-topology Kitchen Faucet mounted on WEST (dining) rim of ks sink, pointing EAST (+X) into basin
    # ks basin spans x = 2.54..2.94, y = 6.41..6.94 (center y = 6.675); West rim at x = 2.48
    place_asset_instances(
        "kitchen_faucet.glb",
        [
            ("KB_KitchenFaucet", (2.48, 6.675, KB_H), 0.0),
        ],
        col_name="06_Kitchen",
    )

    # 4. Ceiling Pendant Lamps (flipped bulb-down, 40cm diam, 35cm black cord from Ceiling 2 = 3.35m)
    # Placed in 03_Ceilings with prefix `CeilingLamp_` so cutaway mode hides lamps cleanly with ceilings!
    # - Living Room center: ((0 + 3.65)/2, (2.05 + 4.65)/2) = (1.825, 3.35)
    # - Study center: ((3.76 + 5.65)/2, (0.60 + 3.45)/2) = (4.705, 2.025)
    # - Bedroom 2 open floor west of B2 loft: ((5.76 + 6.75)/2, (0.60 + 3.45)/2) = (6.255, 2.025)
    # - Master Bedroom (Bedroom 1) x2: centered X = (9.06 + 11.75)/2 = 10.405, split into 1/3s along Y (0.60..4.65):
    #     y1 = 0.60 + 4.05/3 = 1.95, y2 = 0.60 + 2*4.05/3 = 3.30
    place_asset_instances(
        "ceiling_lamp.glb",
        [
            ("CeilingLamp_Living", (1.825, 3.35, CEIL_2), 0.0),
            ("CeilingLamp_Study", (4.705, 2.025, CEIL_2), 0.0),
            ("CeilingLamp_Bedroom2", (6.255, 2.025, CEIL_2), 0.0),
            ("CeilingLamp_Master_1", (10.405, 1.95, CEIL_2), 0.0),
            ("CeilingLamp_Master_2", (10.405, 3.30, CEIL_2), 0.0),
        ],
        col_name="03_Ceilings",
    )


def build_lighting_and_cameras():
    col = "10_Lighting_Cameras"

    world = bpy.data.worlds.new("CapeWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.85, 0.90, 0.96, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    sun_data = bpy.data.lights.new("Sun_SeaView", type="SUN")
    sun_data.energy = 3.2
    sun_data.color = (1.0, 0.96, 0.89)
    sun_data.angle = math.radians(2.0)
    sun_obj = bpy.data.objects.new("Sun_SeaView", sun_data)
    sun_obj.location = (6.0, -4.0, 8.0)
    sun_obj.rotation_euler = (math.radians(52), math.radians(-12), math.radians(-28))
    link_obj(sun_obj, col)

    room_lights = [
        ("Light_Living", (1.8, 3.3, CEIL_2 - 0.12), 140, 1.8),
        ("Light_Dining_Kitchen", (2.6, 5.8, CEIL_1 - 0.10), 130, 1.8),
        ("Light_Study", (4.7, 2.0, CEIL_2 - 0.12), 90, 1.2),
        ("Light_Bed2_Loft", (7.0, 2.0, CEIL_2 - 0.12), 130, 1.6),
        ("Light_MasterBed", (10.4, 2.6, CEIL_2 - 0.12), 150, 2.0),
        ("Light_Bath2", (6.1, 5.6, CEIL_1 - 0.10), 80, 1.0),
        ("Light_MasterBath", (10.1, 5.6, CEIL_1 - 0.10), 90, 1.2),
        ("Light_WIC", (8.0, 5.6, CEIL_1 - 0.10), 55, 0.8),
        ("Light_HS", (5.8, 7.5, CEIL_1 - 0.10), 45, 0.8),
    ]
    for lname, loc, energy, size in room_lights:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy = energy
        ld.color = (1.0, 0.97, 0.92)
        ld.shape = "SQUARE"
        ld.size = size
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        link_obj(lo, col)

    def add_camera(cname, loc, target, lens=24.0):
        cd = bpy.data.cameras.new(cname)
        cd.lens = lens
        cd.clip_start = 0.05
        cd.clip_end = 100.0
        co = bpy.data.objects.new(cname, cd)
        co.location = Vector(loc)
        direction = Vector(target) - Vector(loc)
        co.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        link_obj(co, col)
        return co

    cam_iso = add_camera("Cam_Cutaway_Iso", (6.2, -7.8, 11.2), (6.1, 4.1, 0.8), lens=32.0)
    add_camera("Cam_TopDown_Plan", (6.2, 4.1, 16.5), (6.2, 4.15, 0.0), lens=34.0)
    add_camera("Cam_Living_Kitchen", (0.55, 2.35, 1.65), (3.5, 5.8, 1.35), lens=19.0)
    # Bedroom 2 view showing West->East stairs facing Master Bedroom, entire B2 loft & pendant lamp
    add_camera("Cam_Bed2_Loft", (5.92, 1.15, 1.50), (8.0, 2.75, 1.65), lens=17.0)
    # Master Bedroom view showing x2 pendant lamps, wood vestibule, & frosted glass sliding Master Bath door
    add_camera("Cam_Master_Bath", (11.1, 1.1, 1.55), (9.3, 4.9, 1.50), lens=18.0)
    # Interior close-ups of Bath 2 & Master Bath (accent walls, sinks, toilets, frosted shower door, wavy wall)
    add_camera("Cam_Bath2_Interior", (6.55, 5.15, 1.42), (5.35, 5.75, 1.10), lens=16.0)
    add_camera("Cam_Bath2_Shower", (5.52, 4.92, 1.45), (4.95, 5.75, 1.70), lens=15.0)
    add_camera("Cam_Bath2_Vanity", (5.80, 5.15, 1.42), (7.00, 5.75, 0.95), lens=17.0)
    add_camera("Cam_MasterBath_Interior", (9.55, 4.88, 1.45), (11.15, 5.75, 1.55), lens=16.0)
    add_camera("Cam_MasterBath_Vanity", (10.35, 5.10, 1.42), (8.95, 5.70, 0.95), lens=17.0)
    add_camera("Cam_Kitchen_Appliances", (3.20, 4.35, 1.35), (4.20, 5.70, 1.05), lens=18.0)
    add_camera("Cam_Kitchen_Washer", (3.85, 4.95, 1.05), (2.75, 6.05, 0.65), lens=18.0)
    add_camera("Cam_Kitchen_Sink", (3.45, 6.15, 1.48), (2.72, 6.68, 0.78), lens=28.0)
    add_camera("Cam_Balcony", (3.25, 1.65, 1.50), (0.3, 0.4, 1.15), lens=20.0)
    bpy.context.scene.camera = cam_iso


def render_previews(mode: str = "all"):
    os.makedirs(RENDER_DIR, exist_ok=True)
    scene = bpy.context.scene
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 800
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 88

    ceil_col = get_collection("03_Ceilings")

    ceil_col.hide_render = True
    if mode == "only_showers":
        top_cams = []
    elif mode == "only_latest":
        top_cams = [("Cam_TopDown_Plan", "02_topdown_plan.jpg")]
    elif mode == "only_sink":
        top_cams = []
    elif mode == "only_kitchen_balcony":
        top_cams = [("Cam_TopDown_Plan", "02_topdown_plan.jpg")]
    elif mode == "only_baths":
        top_cams = [("Cam_TopDown_Plan", "02_topdown_plan.jpg")]
    else:
        top_cams = [
            ("Cam_Cutaway_Iso", "01_cutaway_iso.jpg"),
            ("Cam_TopDown_Plan", "02_topdown_plan.jpg"),
        ]
    for cname, fname in top_cams:
        scene.camera = bpy.data.objects[cname]
        scene.render.filepath = os.path.join(RENDER_DIR, fname)
        bpy.ops.render.render(write_still=True)

    ceil_col.hide_render = False
    if mode == "only_showers":
        int_cams = [
            ("Cam_Bath2_Shower", "14_bath2_shower.jpg"),
            ("Cam_MasterBath_Interior", "08_masterbath_interior.jpg"),
            ("Cam_MasterBath_Vanity", "10_masterbath_vanity.jpg"),
        ]
    elif mode == "only_latest":
        int_cams = [
            ("Cam_Bed2_Loft", "04_bedroom2_loft.jpg"),
            ("Cam_Balcony", "06_balcony_railing.jpg"),
            ("Cam_Bath2_Interior", "07_bath2_interior.jpg"),
            ("Cam_Kitchen_Washer", "12_kitchen_washer_faucet.jpg"),
        ]
    elif mode == "only_sink":
        int_cams = [
            ("Cam_Kitchen_Sink", "13_kitchen_sink_closeup.jpg"),
            ("Cam_Kitchen_Washer", "12_kitchen_washer_faucet.jpg"),
        ]
    elif mode == "only_kitchen_balcony":
        int_cams = [
            ("Cam_Living_Kitchen", "03_living_kitchen.jpg"),
            ("Cam_Balcony", "06_balcony_railing.jpg"),
            ("Cam_Kitchen_Appliances", "11_kitchen_appliances.jpg"),
            ("Cam_Kitchen_Washer", "12_kitchen_washer_faucet.jpg"),
        ]
    elif mode == "only_baths":
        int_cams = [
            ("Cam_Bath2_Interior", "07_bath2_interior.jpg"),
            ("Cam_Bath2_Vanity", "09_bath2_vanity.jpg"),
            ("Cam_MasterBath_Vanity", "10_masterbath_vanity.jpg"),
        ]
    else:
        int_cams = [
            ("Cam_Living_Kitchen", "03_living_kitchen.jpg"),
            ("Cam_Bed2_Loft", "04_bedroom2_loft.jpg"),
            ("Cam_Master_Bath", "05_master_bath.jpg"),
            ("Cam_Balcony", "06_balcony_railing.jpg"),
            ("Cam_Bath2_Interior", "07_bath2_interior.jpg"),
            ("Cam_MasterBath_Interior", "08_masterbath_interior.jpg"),
            ("Cam_Bath2_Vanity", "09_bath2_vanity.jpg"),
            ("Cam_MasterBath_Vanity", "10_masterbath_vanity.jpg"),
            ("Cam_Kitchen_Appliances", "11_kitchen_appliances.jpg"),
            ("Cam_Kitchen_Washer", "12_kitchen_washer_faucet.jpg"),
        ]
    for cname, fname in int_cams:
        scene.camera = bpy.data.objects[cname]
        scene.render.filepath = os.path.join(RENDER_DIR, fname)
        bpy.ops.render.render(write_still=True)


def export_validation():
    export_dir = os.path.join(ROOT, "exports")
    os.makedirs(export_dir, exist_ok=True)

    get_collection("03_Ceilings").hide_viewport = False
    get_collection("03_Ceilings").hide_render = False

    bpy.ops.object.select_all(action="DESELECT")
    for col_name, col in COLLECTIONS.items():
        if col_name == "10_Lighting_Cameras":
            continue
        for obj in col.objects:
            obj.select_set(True)

    glb_path = os.path.join(export_dir, "CapeViewer_2BR.glb")
    usdz_path = os.path.join(export_dir, "CapeViewer_2BR.usdz")

    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_materials="EXPORT",
    )
    print(f"Exported GLB: {glb_path}")

    bpy.ops.wm.usd_export(
        filepath=usdz_path,
        selected_objects_only=True,
        export_materials=True,
        generate_preview_surface=True,
        export_textures_mode="NEW",
        convert_orientation=True,
        export_global_forward_selection="NEGATIVE_Z",
        export_global_up_selection="Y",
    )
    print(f"Exported USDZ: {usdz_path}")


def main():
    skip_renders = "--skip-renders" in sys.argv
    if "--only-showers" in sys.argv:
        mode = "only_showers"
    elif "--only-latest" in sys.argv:
        mode = "only_latest"
    elif "--only-sink" in sys.argv:
        mode = "only_sink"
    elif "--only-kb" in sys.argv:
        mode = "only_kitchen_balcony"
    elif "--only-baths" in sys.argv:
        mode = "only_baths"
    else:
        mode = "all"

    reset_scene()
    build_materials()
    build_floors()
    build_walls()
    build_ceilings()
    build_doors()
    build_windows()
    build_kitchen()
    build_bathrooms()
    build_bedroom2_loft()
    build_balcony_and_planter()
    build_fixtures_and_lights()
    build_lighting_and_cameras()

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"Saved Blender file: {OUT_BLEND}")

    if not skip_renders:
        render_previews(mode=mode)
        print(f"Saved preview renders in: {RENDER_DIR}")

    export_validation()


if __name__ == "__main__":
    main()
