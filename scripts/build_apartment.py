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
import bpy
import bmesh
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX_DIR = os.path.join(ROOT, "assets", "textures")
OUT_BLEND = os.path.join(ROOT, "CapeViewer_2BR.blend")
RENDER_DIR = os.path.join(ROOT, "renders")

# ==============================================================================
# MASTER ARCHITECTURAL CONSTANTS (METERS)
# Calibrated from TheCape-brochure.pdf (TYPE Cc1 (b) #13-08, 969 sqft) + Notes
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
KS_H = 0.22            # Sink basin depth (into KB)
CB_D = 0.29            # Floor-to-ceiling entrance cabinet depth
TRIM_2 = 0.07          # Kitchen opposite section wood trim width (extending inward)
STOVE_W = 1.15         # Stove width along Y

# Bedroom 2 Loft (B2)
LOFT_BOT = 1.95        # Bottom of bed platform
LOFT_THICK = 0.10      # Bed platform thickness (top = 2.05m)
STAIR_W = 0.80         # Stair width
STAIR_COUNT = 6        # 6 stair treads
STAIR_TREAD = 0.23     # 23 cm tread depth

# Bathrooms
BATH_GAP = 0.30           # Floating counter bottom gap
BATH_COUNTER_TOP = 0.70   # Floating counter top height (30h gap -> 70h)
BATH2_LEDGE_D = 0.50      # Bath 2 floating counter depth
BATH1_LEDGE_D = 0.55      # Master Bath floating counter depth
MIRROR_D = 0.18           # Bathroom mirror cabinet depth
BATH2_BF_SHOWER_D = 0.50  # Bath 2 ledge/space before shower

# Real-world UV tile dimensions (meters per full 0..1 texture repeat)
# woodgrain1.jpg spans 3 horizontal planks vertically (each 10cm x 110cm -> 1.10m x 0.30m)
# woodgrain2.jpg spans 2 vertical planks horizontally (each 23cm x 34cm -> 0.46m x 0.68m)
UV_SCALES = {
    "marble": (0.90, 0.90),
    "woodgrain1": (1.10, 0.30),
    "woodgrain2": (0.46, 0.68),
    "woodtrim": (0.80, 1.20),
    "walls": (2.00, 2.00),
    "kitchen_counter": (0.80, 0.80),
    "bathroom_counter": (1.00, 0.70),
    "bedroom_ledge_bw": (0.60, 0.60),
}

# ==============================================================================
# PLAN COORDINATES (X: West->East, Y: South->North)
# ==============================================================================
X0 = 0.00              # West inner wall face (Living / Dining / Entrance)
X_LIV_E = 3.65         # East inner face of Living & Balcony / West face of Study wall
X_STU_W = X_LIV_E + WALL_T        # 3.76 - Study west inner face
X_STU_E = 5.65                    # 5.65 - Study east inner face (width = 1.89m)
X_BED2_W = X_STU_E + WALL_T       # 5.76 - Bed 2 west inner face
X_BED2_E = 8.95                   # 8.95 - Bed 2 east inner face (width = 3.19m)
X_MB_W = X_BED2_E + WALL_T        # 9.06 - Master Bed west inner face
X_MB_BW_IN = 11.75                # 11.75 - Master Bed east BW inner face (room width = 2.69m)
X_EAST = 12.35                    # 12.35 - East exterior glazing / AC outer edge

# North row (Bath 2, Walk-In Closet, Master Bath, AC, HS)
X_KIT_E = 4.65                    # East wall of Kitchen / West outer wall of Bath 2 & HS
X_B2_W = X_KIT_E + WALL_T         # 4.76 - Bath 2 west inner face
X_B2_E = 7.15                     # 7.15 - Bath 2 east inner face (width = 2.39m)
X_WIC_W = X_B2_E + WALL_T         # 7.26 - Walk-in Closet west inner face
X_WIC_E = 8.70                    # 8.70 - Walk-in Closet east inner face (width = 1.44m)
X_MBATH_W = X_WIC_E + WALL_T      # 8.81 - Master Bath west inner face
X_MBATH_E = 11.45                 # 11.45 - Master Bath east inner face (width = 2.64m)
X_AC_W = X_MBATH_E + WALL_T       # 11.56 - AC ledge west inner face (width = 0.79m)

# HS (Household Shelter)
X_HS_OUT_W = X_KIT_E              # 4.65
X_HS_OUT_E = 6.95                 # 6.95
X_HS_IN_W = X_HS_OUT_W + HS_WALL_T  # 4.90
X_HS_IN_E = X_HS_OUT_E - HS_WALL_T  # 6.70

# Y coordinates (South -> North)
Y0 = 0.00              # South exterior edge (Planter outer / BW glass line)
Y_PLANTER_N = 0.55     # North curb of open Planter / South edge of Balcony deck
Y_BW_N = 0.60          # Inner edge of South BW ledges (Study, Bed 2, Master)
Y_BALC_N = 2.05        # Sliding glass door line between Balcony and Living
Y_BED_N = 3.45         # North inner face of Study & Bedroom 2
Y_HALL_S = Y_BED_N + WALL_T       # 3.56 - South face of central hallway
Y_HALL_N = 4.65        # South outer face of Bath 2 / WIC / Master Bath / AC & Living/Dining ceiling line
Y_LIV_CEIL_N = Y_HALL_N           # 4.65 - Clean alignment with South edge of KB & Bath 2
Y_BATH_S = Y_HALL_N + WALL_T      # 4.76 - South inner face of bathrooms
Y_BATH_N = 6.50        # North inner face of Bath 2 / WIC / Master Bath / AC
Y_ENT_N = 7.10         # North inner face of Entrance / Dining wall (KB: 4.65..7.10 = 2.45m!)
Y_HS_IN_S = Y_BATH_N + HS_WALL_T  # 6.75 - HS south inner face
Y_HS_IN_N = 8.35                  # 8.35 - HS north inner face
Y_HS_OUT_N = Y_HS_IN_N + HS_WALL_T  # 8.60

EPS = 0.001            # 1 mm clearance for non-overlapping joins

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
    # Use Apple Silicon Metal GPU when available for fast renders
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
        bump.inputs["Distance"].default_value = 0.004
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

    make_solid_material("Mat_Ceiling", color=(0.94, 0.94, 0.93, 1.0), roughness=0.88)
    make_solid_material("Mat_ExteriorShell", color=(0.76, 0.77, 0.78, 1.0), roughness=0.75)
    make_solid_material("Mat_CabinetWhite", color=(0.91, 0.90, 0.88, 1.0), roughness=0.36)
    make_solid_material("Mat_DoorWood", color=(0.24, 0.19, 0.16, 1.0), roughness=0.42)
    make_solid_material("Mat_MetalDark", color=(0.13, 0.13, 0.14, 1.0), roughness=0.32, metallic=0.86)
    make_solid_material("Mat_MetalBrushed", color=(0.66, 0.64, 0.60, 1.0), roughness=0.26, metallic=0.92)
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
    # Living room (South of Y_LIV_CEIL_N = 4.65, West of Study wall X_LIV_E = 3.65)
    create_box("Floor_Living", X0, X_LIV_E, Y_BALC_N, Y_LIV_CEIL_N, z_bot, 0.0, "Mat_Marble", col)
    # Dining + Kitchen (North of Y_LIV_CEIL_N = 4.65 up to Y_ENT_N = 7.10, X0..X_KIT_E)
    create_box("Floor_Dining_Kitchen", X0, X_KIT_E, Y_LIV_CEIL_N, Y_ENT_N, z_bot, 0.0, "Mat_Marble", col)
    # Kitchen-to-HS north entry alcove (x = 3.05..X_HS_OUT_W, y = Y_ENT_N..Y_HS_OUT_N - EXT_T)
    create_box("Floor_Kitchen_HS_Entry", 3.05, X_HS_OUT_W, Y_ENT_N, Y_HS_OUT_N - EXT_T, z_bot, 0.0, "Mat_Marble", col)
    # Central Hallway + Master Suite Vestibule (x = X_LIV_E..X_MB_W, y = Y_HALL_S..Y_HALL_N)
    create_box("Floor_Hallway", X_LIV_E, X_MB_W, Y_HALL_S, Y_HALL_N, z_bot, 0.0, "Mat_Marble", col)
    # HS (Household Shelter) - marble inside per user spec
    create_box("Floor_HS", X_HS_IN_W, X_HS_IN_E, Y_HS_IN_S, Y_HS_IN_N, z_bot, 0.0, "Mat_Marble", col)
    # HS doorway threshold (strictly between X_HS_OUT_W and X_HS_IN_W)
    create_box("Floor_HS_Threshold", X_HS_OUT_W, X_HS_IN_W, 7.35, 8.20, z_bot, 0.0, "Mat_Marble", col)
    # Bath 2 & Master Bath (recessed 8mm for wet area realism)
    create_box("Floor_Bath2", X_B2_W, X_B2_E, Y_HALL_N, Y_BATH_N, z_bot, -0.008, "Mat_Marble", col)
    create_box("Floor_MasterBath", X_MBATH_W, X_MBATH_E, Y_HALL_N, Y_BATH_N, z_bot, -0.008, "Mat_Marble", col)

    # ---- 2. WOOD GRAIN 1 FLOORS (Study, Bedroom 2, Master Bedroom, Walk-In Closet) ----
    create_box("Floor_Study", X_STU_W, X_STU_E, Y_BW_N, Y_BED_N, z_bot, 0.0, "Mat_WoodGrain1", col)
    create_box("Floor_Bedroom2", X_BED2_W, X_BED2_E, Y_BW_N, Y_BED_N, z_bot, 0.0, "Mat_WoodGrain1", col)
    create_box("Floor_MasterBedroom", X_MB_W, X_MB_BW_IN, Y_BW_N, Y_HALL_N, z_bot, 0.0, "Mat_WoodGrain1", col)
    create_box("Floor_WalkInCloset", X_WIC_W, X_WIC_E, Y_HALL_N, Y_BATH_N, z_bot, 0.0, "Mat_WoodGrain1", col)
    # Doorway thresholds under Study & Bedroom 2 doors (y = Y_BED_N..Y_HALL_S)
    create_box("Floor_Thresh_Study", 4.65, 5.55, Y_BED_N, Y_HALL_S, z_bot, 0.0, "Mat_WoodGrain1", col)
    create_box("Floor_Thresh_Bed2", 5.85, 6.75, Y_BED_N, Y_HALL_S, z_bot, 0.0, "Mat_WoodGrain1", col)

    # ---- 3. WOOD GRAIN 2 FLOORS (Balcony, Planter, AC ledge) ----
    create_box("Floor_Balcony", X0 - 0.08, X_LIV_E, Y_PLANTER_N, Y_BALC_N, z_bot, -0.015, "Mat_WoodGrain2", col, rotate_top_uv_90=True)
    create_box("Floor_AC_Ledge", X_AC_W, X_EAST, Y_BATH_S, Y_BATH_N, z_bot, -0.02, "Mat_WoodGrain2", col)

    # Structural sub-slabs under BW ledges (top at z = -0.002 so BW bases never z-fight)
    create_box("Slab_Under_BW_South", X_LIV_E, X_EAST, Y0, Y_BW_N, z_bot, -0.002, "Mat_ExteriorShell", col)
    create_box("Slab_Under_BW_East", X_MB_BW_IN, X_EAST, Y_BW_N, Y_HALL_N, z_bot, -0.002, "Mat_ExteriorShell", col)


def build_walls():
    col = "02_Walls"

    # ---- EXTERIOR / PERIMETER WALLS (Disjoint corners!) ----
    # West wall: Living (CEIL_2) + Dining (CEIL_1)
    create_box("Wall_West_Living", X0 - EXT_T, X0, Y_BALC_N, Y_LIV_CEIL_N, 0.0, CEIL_2, "Mat_Walls", col)
    create_box("Wall_West_Dining", X0 - EXT_T, X0, Y_LIV_CEIL_N, Y_ENT_N + EXT_T, 0.0, CEIL_1, "Mat_Walls", col)
    # Top-left entrance corner structural column (strictly inside X0..0.85, Y_ENT_N..Y_ENT_N+0.55)
    create_box("Col_Entrance_West", X0, 0.85, Y_ENT_N, Y_ENT_N + 0.55, 0.0, CEIL_1, "Mat_Walls", col)

    # North entrance wall (x = 0.85..2.15) with 1.00m x 2.40m Entrance Door at x = 0.95..1.95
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
    # Column / shaft box to right of entrance door (strictly x = 2.15..3.05, y = Y_ENT_N..Y_ENT_N+0.80)
    create_box("Col_Entrance_Right", 2.15, 3.05, Y_ENT_N, Y_ENT_N + 0.80, 0.0, CEIL_1, "Mat_Walls", col)

    # Kitchen north entry extension walls (strictly disjoint from Col_Entrance_Right & HS!)
    create_box("Wall_West_KitchenEntry", 3.05 - WALL_T, 3.05, Y_ENT_N + 0.80, Y_HS_OUT_N - EXT_T, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_North_KitchenTop", 3.05 - WALL_T, X_HS_OUT_W, Y_HS_OUT_N - EXT_T, Y_HS_OUT_N, 0.0, CEIL_1, "Mat_Walls", col)

    # ---- HOUSEHOLD SHELTER (HS) BLAST WALLS (Disjoint corners!) ----
    # North & South HS walls span full width X_HS_OUT_W..X_HS_OUT_E; West & East span strictly between them!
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

    # ---- NORTH PARTY WALL (East of HS, strictly from X_HS_OUT_E to X_EAST + EXT_T) ----
    create_box("Wall_North_Party", X_HS_OUT_E, X_EAST + EXT_T, Y_BATH_N, Y_BATH_N + EXT_T, 0.0, CEIL_1, "Mat_Walls", col)

    # ---- BATH 2 SOLID WALLS + MARBLE TILE LINING ----
    create_box("Wall_Kitchen_Bath2", X_KIT_E, X_B2_W, Y_HALL_N, Y_BATH_N, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_Bath2_WIC", X_B2_E, X_WIC_W, Y_HALL_N, Y_BATH_N, 0.0, CEIL_1, "Mat_Walls", col)
    t_lin = 0.008
    create_box("Tile_Bath2_West", X_B2_W + EPS, X_B2_W + t_lin, Y_BATH_S, Y_BATH_N - t_lin, 0.0, CEIL_1 - EPS, "Mat_Marble", col)
    create_box("Tile_Bath2_North", X_B2_W + EPS, X_B2_E - EPS, Y_BATH_N - t_lin, Y_BATH_N - EPS, 0.0, CEIL_1 - EPS, "Mat_Marble", col)
    create_box("Tile_Bath2_East", X_B2_E - t_lin, X_B2_E - EPS, Y_BATH_S, Y_BATH_N - t_lin, 0.0, CEIL_1 - EPS, "Mat_Marble", col)

    # Bath 2 South wall: FROSTED GLASS partition + door opening (x = 5.70..6.55)
    b2_door_x0, b2_door_x1 = 5.70, 6.55
    build_frosted_glass_wall("Wall_Bath2_Frosted_L", "x", Y_HALL_N + 0.03, X_B2_W + EPS, b2_door_x0 - EPS, 0.0, CEIL_1 - EPS, col)
    build_frosted_glass_wall("Wall_Bath2_Frosted_R", "x", Y_HALL_N + 0.03, b2_door_x1 + EPS, X_B2_E - EPS, 0.0, CEIL_1 - EPS, col)
    build_frosted_glass_wall("Wall_Bath2_Frosted_Transom", "x", Y_HALL_N + 0.03, b2_door_x0, b2_door_x1, 2.20 + EPS, CEIL_1 - EPS, col)

    # ---- WALK-IN CLOSET, MASTER BATH, AC WALLS (Disjoint corners!) ----
    create_box("Wall_WIC_MasterBath", X_WIC_E, X_MBATH_W, Y_HALL_N, Y_BATH_N, 0.0, CEIL_1, "Mat_Walls", col)
    # Wall between Master Bath & AC starts at Y_BATH_S so it never overlaps Wall_AC_South!
    create_wall_with_openings(
        "Wall_MasterBath_AC",
        axis="y",
        fixed_lo=X_MBATH_E,
        fixed_hi=X_AC_W,
        span_lo=Y_BATH_S,
        span_hi=Y_BATH_N,
        z0=0.0,
        z1=CEIL_1,
        openings=[(5.10, 5.85, 0.90, 2.15)],
        mat_name="Mat_Walls",
        col_name=col,
    )
    # AC Ledge South wall spans cleanly from X_MBATH_E to X_EAST + EXT_T at y = Y_HALL_N..Y_BATH_S
    create_box("Wall_AC_South", X_MBATH_E, X_EAST + EXT_T, Y_HALL_N, Y_BATH_S, 0.0, CEIL_1, "Mat_Walls", col)

    # Marble tile interior linings on Master Bath solid walls
    create_box("Tile_MBath_West", X_MBATH_W + EPS, X_MBATH_W + t_lin, Y_BATH_S, Y_BATH_N - t_lin, 0.0, CEIL_1 - EPS, "Mat_Marble", col)
    create_box("Tile_MBath_North", X_MBATH_W + EPS, X_MBATH_E - EPS, Y_BATH_N - t_lin, Y_BATH_N - EPS, 0.0, CEIL_1 - EPS, "Mat_Marble", col)
    create_box("Tile_MBath_East", X_MBATH_E - t_lin, X_MBATH_E - EPS, Y_BATH_S, Y_BATH_N - t_lin, 0.0, CEIL_1 - EPS, "Mat_Marble", col)

    # Master Bath South wall: FROSTED GLASS partition + door opening (x = 9.55..10.40)
    mb_door_x0, mb_door_x1 = 9.55, 10.40
    build_frosted_glass_wall("Wall_MBath_Frosted_L", "x", Y_HALL_N + 0.03, X_MBATH_W + EPS, mb_door_x0 - EPS, 0.0, CEIL_1 - EPS, col)
    build_frosted_glass_wall("Wall_MBath_Frosted_R", "x", Y_HALL_N + 0.03, mb_door_x1 + EPS, X_MBATH_E - EPS, 0.0, CEIL_1 - EPS, col)
    build_frosted_glass_wall("Wall_MBath_Frosted_Transom", "x", Y_HALL_N + 0.03, mb_door_x0, mb_door_x1, 2.20 + EPS, CEIL_1 - EPS, col)

    # Exterior AC louver slats along East outer face (strictly inside Y_BATH_S..Y_BATH_N)
    create_box("AC_Louver_Frame_N", X_EAST, X_EAST + 0.08, Y_BATH_N - 0.06, Y_BATH_N - EPS, 0.0, CEIL_1 - EPS, "Mat_MetalDark", col)
    create_box("AC_Louver_Frame_S", X_EAST, X_EAST + 0.08, Y_BATH_S + EPS, Y_BATH_S + 0.06, 0.0, CEIL_1 - EPS, "Mat_MetalDark", col)
    for k in range(18):
        zl = 0.12 + k * 0.14
        if zl < CEIL_1 - 0.08:
            create_box(f"AC_Louver_Slat_{k:02d}", X_EAST + 0.01, X_EAST + 0.07, Y_BATH_S + 0.06 + EPS, Y_BATH_N - 0.06 - EPS, zl, zl + 0.04, "Mat_MetalDark", col)

    # ---- MASTER SUITE VESTIBULE DOOR WALL (strictly between Y_HALL_S and Y_HALL_N) ----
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

    # ---- STUDY, BEDROOM 2, MASTER BEDROOM PARTITION WALLS (Disjoint!) ----
    # North wall runs continuously X_LIV_E..X_MB_W at y = Y_BED_N..Y_HALL_S;
    # Vertical room partition walls run strictly South of Y_BED_N (Y0..Y_BED_N) so zero corner overlap!
    create_box("Wall_Living_Study_BW", X_LIV_E, X_STU_W, Y0, Y_BW_N, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_Living_Study_Main", X_LIV_E, X_STU_W, Y_BW_N, Y_BED_N, 0.0, CEIL_2, "Mat_Walls", col)

    create_box("Wall_Study_Bed2_BW", X_STU_E, X_BED2_W, Y0, Y_BW_N, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_Study_Bed2_Main", X_STU_E, X_BED2_W, Y_BW_N, Y_BED_N, 0.0, CEIL_2, "Mat_Walls", col)

    create_box("Wall_Bed2_Master_BW", X_BED2_E, X_MB_W, Y0, Y_BW_N, 0.0, CEIL_1, "Mat_Walls", col)
    create_box("Wall_Bed2_Master_Main", X_BED2_E, X_MB_W, Y_BW_N, Y_BED_N, 0.0, CEIL_2, "Mat_Walls", col)

    # Continuous North wall of Study & Bedroom 2 (y = Y_BED_N..Y_HALL_S)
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
            (4.65, 5.55, 0.0, DOOR_H),   # Study door
            (5.85, 6.75, 0.0, DOOR_H),   # Bedroom 2 door
        ],
        mat_name="Mat_Walls",
        col_name=col,
    )

    # Master Bedroom South-East corner structural column
    create_box("Col_Master_SE", X_MB_BW_IN + 0.10, X_EAST, Y0, Y_BW_N + 0.15, 0.0, CEIL_1, "Mat_Walls", col)

    # ---- BAY WINDOW LEDGES (BW) - Height 51cm (BW_H), bedroom_ledge_bw top stone ----
    def build_bw_ledge(name, x0, x1, y0, y1):
        create_box(f"{name}_Base", x0, x1, y0, y1, 0.0, BW_H - 0.04, "Mat_Walls", col)
        create_box(f"{name}_Top", x0, x1, y0, y1, BW_H - 0.04, BW_H, "Mat_BW_Ledge", col)

    build_bw_ledge("BW_Ledge_Study", X_STU_W + EPS, X_STU_E - EPS, Y0, Y_BW_N)
    build_bw_ledge("BW_Ledge_Bed2", X_BED2_W + EPS, X_BED2_E - EPS, Y0, Y_BW_N)
    build_bw_ledge("BW_Ledge_Master_South", X_MB_W + EPS, X_MB_BW_IN + 0.10 - EPS, Y0, Y_BW_N)
    build_bw_ledge("BW_Ledge_Master_East", X_MB_BW_IN, X_EAST, Y_BW_N + 0.15 + EPS, Y_HALL_N - EPS)

    # ---- CEILING DROP BULKHEADS (Transition walls between CEIL_1=2.70m and CEIL_2=3.35m) ----
    # Kept strictly between adjacent walls and starting at CEIL_1 + EPS to prevent any z-fighting!
    bh_t = 0.08
    z_bh0 = CEIL_1 + EPS
    z_bh1 = CEIL_2
    # Living room North bulkhead (separates Living CEIL_2 from Dining CEIL_1)
    create_box("Bulkhead_Living_North", X0 + EPS, X_LIV_E, Y_LIV_CEIL_N, Y_LIV_CEIL_N + bh_t, z_bh0, z_bh1, "Mat_Walls", col)
    # Living room East bulkhead (above hallway entrance from Living)
    create_box("Bulkhead_Living_EastHall", X_LIV_E, X_STU_W, Y_HALL_S + EPS, Y_LIV_CEIL_N + bh_t, z_bh0, z_bh1, "Mat_Walls", col)
    # Living room South bulkhead (above Balcony sliding doors)
    create_box("Bulkhead_Living_South", X0 + EPS, X_LIV_E - EPS, Y_BALC_N - bh_t, Y_BALC_N, z_bh0, z_bh1, "Mat_Walls", col)
    # Study South BW bulkhead
    create_box("Bulkhead_Study_BW", X_STU_W + EPS, X_STU_E - EPS, Y_BW_N - bh_t, Y_BW_N, z_bh0, z_bh1, "Mat_Walls", col)
    # Bedroom 2 South BW bulkhead
    create_box("Bulkhead_Bed2_BW", X_BED2_W + EPS, X_BED2_E - EPS, Y_BW_N - bh_t, Y_BW_N, z_bh0, z_bh1, "Mat_Walls", col)
    # Master Bedroom South BW bulkhead
    create_box("Bulkhead_Master_BW_South", X_MB_W + EPS, X_MB_BW_IN, Y_BW_N - bh_t, Y_BW_N, z_bh0, z_bh1, "Mat_Walls", col)
    # Master Bedroom East BW bulkhead
    create_box("Bulkhead_Master_BW_East", X_MB_BW_IN, X_MB_BW_IN + bh_t, Y_BW_N - bh_t, Y_HALL_N, z_bh0, z_bh1, "Mat_Walls", col)
    # Master Bedroom North bulkhead (above Master Bath frosted glass & open Master entry)
    create_box("Bulkhead_Master_North", X_MB_W, X_MB_BW_IN + bh_t, Y_HALL_N, Y_HALL_N + bh_t, z_bh0, z_bh1, "Mat_Walls", col)
    # Master Bedroom West vestibule bulkhead (strictly between Y_HALL_S and Y_HALL_N)
    create_box("Bulkhead_Master_WestVestibule", X_BED2_E, X_MB_W, Y_HALL_S + EPS, Y_HALL_N, z_bh0, z_bh1, "Mat_Walls", col)


def build_frosted_glass_wall(name, axis, pos, span0, span1, z0, z1, col_name):
    """Build a framed frosted glass partition panel with strictly disjoint frame segments."""
    t_glass = 0.014
    f_t = 0.024
    fd = 0.036
    if axis == "x":
        # Left & Right stiles run full height; Bottom & Top rails run strictly between stiles!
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
    """Separate toggleable ceiling panels (Ceiling 1 = 2.70m, Ceiling 2 = 3.35m), zero overlaps."""
    col = "03_Ceilings"
    t = 0.08
    z1a, z1b = CEIL_1, CEIL_1 + t
    z2a, z2b = CEIL_2, CEIL_2 + t

    # ---- CEILING 2 (3.35m — Red areas) ----
    create_box("Ceiling2_Living", X0 - EXT_T, X_LIV_E + WALL_T, Y_BALC_N - 0.08, Y_LIV_CEIL_N + 0.08, z2a, z2b, "Mat_Ceiling", col)
    create_box("Ceiling2_Study", X_STU_W, X_STU_E, Y_BW_N - 0.08, Y_HALL_S, z2a, z2b, "Mat_Ceiling", col)
    create_box("Ceiling2_Bedroom2", X_BED2_W, X_BED2_E, Y_BW_N - 0.08, Y_HALL_S, z2a, z2b, "Mat_Ceiling", col)
    create_box("Ceiling2_MasterBedroom", X_MB_W, X_MB_BW_IN + 0.08, Y_BW_N - 0.08, Y_HALL_N + 0.08, z2a, z2b, "Mat_Ceiling", col)

    # ---- CEILING 1 (2.70m — All non-red areas + BW strips + Balcony) ----
    create_box("Ceiling1_Dining_Kitchen", X0 - EXT_T, X_KIT_E, Y_LIV_CEIL_N + 0.08 + EPS, Y_ENT_N + EXT_T, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_Kitchen_HS_Entry", 3.05 - WALL_T, X_HS_OUT_W, Y_ENT_N + EXT_T + EPS, Y_HS_OUT_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_HS", X_HS_OUT_W + EPS, X_HS_OUT_E, Y_BATH_N + EPS, Y_HS_OUT_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_Hallway", X_STU_W + EPS, X_BED2_E - EPS, Y_HALL_S + EPS, Y_HALL_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_Bath2", X_KIT_E + EPS, X_B2_E, Y_HALL_N + EPS, Y_BATH_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_WalkInCloset", X_B2_E + EPS, X_WIC_E, Y_HALL_N + EPS, Y_BATH_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_MasterBath", X_WIC_E + EPS, X_MBATH_E, Y_HALL_N + 0.08 + EPS, Y_BATH_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_AC", X_MBATH_E + EPS, X_EAST + EXT_T, Y_HALL_N + EPS, Y_BATH_N, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_Balcony", X0 - 0.08, X_LIV_E, Y0, Y_BALC_N - 0.08 - EPS, z1a, z1b, "Mat_Ceiling", col)

    # BW Bay Window Soffits (Ceiling 1 = 2.70m over all BW ledges)
    create_box("Ceiling1_BW_Study", X_STU_W, X_STU_E, Y0, Y_BW_N - 0.08 - EPS, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_BW_Bedroom2", X_BED2_W, X_BED2_E, Y0, Y_BW_N - 0.08 - EPS, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_BW_Master_South", X_MB_W, X_EAST, Y0, Y_BW_N - 0.08 - EPS, z1a, z1b, "Mat_Ceiling", col)
    create_box("Ceiling1_BW_Master_East", X_MB_BW_IN + 0.08 + EPS, X_EAST, Y_BW_N - 0.08, Y_HALL_N, z1a, z1b, "Mat_Ceiling", col)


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
    """
    Create a disjoint door frame (Trim 1 = 4.5cm) plus a hinged Door Leaf whose
    origin is on the exact hinge axis and rotated by `ajar_deg`.
    Handles/edge trims are parented cleanly in local leaf space (zero drift!).
    """
    col = "04_Doors"
    trim_mat = "Mat_MetalBrushed" if is_frosted_glass else "Mat_WoodTrim"
    leaf_mat = "Mat_FrostedGlass" if is_frosted_glass else "Mat_DoorWood"
    trim_w = 0.024 if is_frosted_glass else TRIM_1
    leaf_t = 0.014 if is_frosted_glass else DOOR_T
    frame_depth = (0.036 if is_frosted_glass else wall_t + 0.018)

    if axis == "x":
        # Left & Right jambs full height; Top header strictly BETWEEN jambs (zero corner overlap!)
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
        hx = (leaf_hi - 0.075) if hinge_end == "lo" else (leaf_lo + 0.075)
        # Child built in local coordinates around pivot, location=(0,0,0), parented directly to leaf!
        knob = create_box(
            f"{name}_Handle",
            hx - 0.018,
            hx + 0.018,
            wall_c - 0.050,
            wall_c + 0.050,
            1.02,
            1.055,
            "Mat_MetalBrushed",
            col,
            pivot=pivot,
            set_location=False,
        )
        knob.parent = leaf

        if is_frosted_glass:
            stile_lo = (leaf_hi - 0.022) if hinge_end == "lo" else leaf_lo
            stile_hi = leaf_hi if hinge_end == "lo" else (leaf_lo + 0.022)
            stile = create_box(
                f"{name}_EdgeTrim",
                stile_lo,
                stile_hi,
                wall_c - 0.016,
                wall_c + 0.016,
                0.006,
                height - trim_w - 0.004,
                "Mat_MetalBrushed",
                col,
                pivot=pivot,
                set_location=False,
            )
            stile.parent = leaf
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
        hy = (leaf_hi - 0.075) if hinge_end == "lo" else (leaf_lo + 0.075)
        knob = create_box(
            f"{name}_Handle",
            wall_c - 0.050,
            wall_c + 0.050,
            hy - 0.018,
            hy + 0.018,
            1.02,
            1.055,
            "Mat_MetalBrushed",
            col,
            pivot=pivot,
            set_location=False,
        )
        knob.parent = leaf

    leaf.rotation_euler = (0.0, 0.0, math.radians(ajar_deg))
    return leaf


def build_doors():
    col = "04_Doors"

    build_hinged_door("Door_Entrance", "x", Y_ENT_N + EXT_T * 0.5, EXT_T, 0.95, 1.95, DOOR_H, "lo", ajar_deg=-30.0)
    build_hinged_door("Door_HS", "y", X_HS_OUT_W + HS_WALL_T * 0.5, HS_WALL_T, 7.35, 8.20, 2.20, "hi", ajar_deg=-32.0)
    build_hinged_door("Door_Study", "x", Y_BED_N + WALL_T * 0.5, WALL_T, 4.65, 5.55, DOOR_H, "hi", ajar_deg=35.0)
    build_hinged_door("Door_Bedroom2", "x", Y_BED_N + WALL_T * 0.5, WALL_T, 5.85, 6.75, DOOR_H, "lo", ajar_deg=-35.0)
    build_hinged_door("Door_MasterSuite", "y", 7.05 + WALL_T * 0.5, WALL_T, 3.65, 4.55, DOOR_H, "hi", ajar_deg=38.0)
    build_hinged_door("Door_Bath2", "x", Y_HALL_N + 0.03, WALL_T, 5.70, 6.55, 2.20, "lo", ajar_deg=32.0, is_frosted_glass=True)
    build_hinged_door("Door_MasterBath", "x", Y_HALL_N + 0.03, WALL_T, 9.55, 10.40, 2.20, "lo", ajar_deg=32.0, is_frosted_glass=True)

    # Living-to-Balcony 3-Panel Full-Height Sliding Glass Doors (disjoint frames!)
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
    st = 0.045
    for pname, px0, py in panels:
        px1 = px0 + panel_w
        z_lo, z_hi = 0.03 + EPS, CEIL_1 - 0.06 - EPS
        create_box(f"{pname}_L", px0, px0 + st, py - 0.014, py + 0.014, z_lo, z_hi, "Mat_MetalDark", col)
        create_box(f"{pname}_R", px1 - st, px1, py - 0.014, py + 0.014, z_lo, z_hi, "Mat_MetalDark", col)
        create_box(f"{pname}_B", px0 + st, px1 - st, py - 0.014, py + 0.014, z_lo, z_lo + st, "Mat_MetalDark", col)
        create_box(f"{pname}_T", px0 + st, px1 - st, py - 0.014, py + 0.014, z_hi - st, z_hi, "Mat_MetalDark", col)
        create_box(f"{pname}_Glass", px0 + st, px1 - st, py - 0.005, py + 0.005, z_lo + st, z_hi - st, "Mat_ClearGlass", col)


def build_window_wall(name, axis, pos, span0, span1, z0, z1, num_bays, col_name):
    """Build large bay-window glazing between BW ledge (51cm) and Ceiling 1 (270cm) with disjoint mullions."""
    ft = 0.05
    mt = 0.035
    d = 0.08
    transom_z = z0 + 0.42

    def box_oriented(suffix, s0, s1, za, zb, mat, thickness=d):
        if axis == "x":
            create_box(f"{name}_{suffix}", s0, s1, pos - thickness * 0.5, pos + thickness * 0.5, za, zb, mat, col_name)
        else:
            create_box(f"{name}_{suffix}", pos - thickness * 0.5, pos + thickness * 0.5, s0, s1, za, zb, mat, col_name)

    # Disjoint outer frame: Left & Right stiles full height; Bottom & Top strictly between them!
    box_oriented("Frame_L", span0, span0 + ft, z0, z1, "Mat_MetalDark")
    box_oriented("Frame_R", span1 - ft, span1, z0, z1, "Mat_MetalDark")
    box_oriented("Frame_B", span0 + ft, span1 - ft, z0, z0 + ft, "Mat_MetalDark")
    box_oriented("Frame_T", span0 + ft, span1 - ft, z1 - ft, z1, "Mat_MetalDark")

    # Vertical mullions & per-bay horizontal transoms + glass (zero overlapping intersections!)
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

    # ---- 1. CABINET (CB): 29cm deep, floor-to-ceiling (2.70m) on West wall inside entrance ----
    cb_y0, cb_y1 = 6.35, Y_ENT_N - EPS
    create_box("CB_Cabinet_Plinth", X0 + EPS, X0 + CB_D - 0.02, cb_y0, cb_y1, EPS, 0.08, "Mat_WoodTrim", col)
    create_box("CB_Cabinet_Body", X0 + EPS, X0 + CB_D, cb_y0, cb_y1, 0.08, CEIL_1 - EPS, "Mat_CabinetWhite", col)

    # ---- 2. KITCHEN COUNTER (KB): 245w x 80d x 90h (15 inset on entrance side, 4 border) ----
    kb_x0 = 2.25
    kb_x1 = kb_x0 + KB_DEPTH  # 3.05
    kb_y0 = Y_LIV_CEIL_N      # 4.65
    kb_y1 = kb_y0 + KB_LEN    # 7.10 (exact Y_ENT_N!)
    b = KB_BORDER             # 0.04m

    # Recessed cabinet body (inset by 15cm on the West / entrance-dining side)
    create_box("KB_Cabinet_Base", kb_x0 + KB_INSET, kb_x1, kb_y0 + b, kb_y1 - b, EPS, KB_H - b, "Mat_CabinetWhite", col)
    # 4cm waterfall side cheeks & bottom plinth border framing the 15cm inset
    create_box("KB_Waterfall_South", kb_x0, kb_x1, kb_y0, kb_y0 + b, EPS, KB_H - b, "Mat_KitchenCounter", col)
    create_box("KB_Waterfall_North", kb_x0, kb_x1, kb_y1 - b, kb_y1 - EPS, EPS, KB_H - b, "Mat_KitchenCounter", col)
    create_box("KB_Inset_BottomBorder", kb_x0, kb_x0 + KB_INSET, kb_y0 + b, kb_y1 - b, EPS, b, "Mat_KitchenCounter", col)

    # Sink (ks): 53w x 40d x 22h sunk into KB near entrance/North end
    ks_x0 = kb_x0 + KB_INSET + 0.14   # 2.54
    ks_x1 = ks_x0 + KS_D              # 2.94
    ks_y1 = kb_y1 - 0.16              # 6.94
    ks_y0 = ks_y1 - KS_W              # 6.41

    # Disjoint countertop slab strips around the sink cutout (z = KB_H - b .. KB_H)
    zt0, zt1 = KB_H - b, KB_H
    create_box("KB_Top_SouthOfSink", kb_x0, kb_x1, kb_y0, ks_y0, zt0, zt1, "Mat_KitchenCounter", col)
    create_box("KB_Top_NorthOfSink", kb_x0, kb_x1, ks_y1, kb_y1 - EPS, zt0, zt1, "Mat_KitchenCounter", col)
    create_box("KB_Top_WestOfSink", kb_x0, ks_x0, ks_y0, ks_y1, zt0, zt1, "Mat_KitchenCounter", col)
    create_box("KB_Top_EastOfSink", ks_x1, kb_x1, ks_y0, ks_y1, zt0, zt1, "Mat_KitchenCounter", col)

    # Recessed Sink Basin (ks) walls + floor (22cm deep into KB)
    st = 0.015
    zs0, zs1 = KB_H - KS_H, KB_H - 0.002
    create_box("KS_Basin_Floor", ks_x0, ks_x1, ks_y0, ks_y1, zs0, zs0 + st, "Mat_MetalBrushed", col)
    create_box("KS_Basin_West", ks_x0, ks_x0 + st, ks_y0, ks_y1, zs0 + st, zs1, "Mat_MetalBrushed", col)
    create_box("KS_Basin_East", ks_x1 - st, ks_x1, ks_y0, ks_y1, zs0 + st, zs1, "Mat_MetalBrushed", col)
    create_box("KS_Basin_South", ks_x0 + st, ks_x1 - st, ks_y0, ks_y0 + st, zs0 + st, zs1, "Mat_MetalBrushed", col)
    create_box("KS_Basin_North", ks_x0 + st, ks_x1 - st, ks_y1 - st, ks_y1, zs0 + st, zs1, "Mat_MetalBrushed", col)
    # Minimalist sink rim lip (disjoint corners)
    create_box("KS_Rim_W", ks_x0 - 0.012, ks_x0 + 0.005, ks_y0 - 0.012, ks_y1 + 0.012, KB_H + EPS, KB_H + 0.006, "Mat_MetalBrushed", col)
    create_box("KS_Rim_E", ks_x1 - 0.005, ks_x1 + 0.012, ks_y0 - 0.012, ks_y1 + 0.012, KB_H + EPS, KB_H + 0.006, "Mat_MetalBrushed", col)
    create_box("KS_Rim_S", ks_x0 + 0.005, ks_x1 - 0.005, ks_y0 - 0.012, ks_y0 + 0.005, KB_H + EPS, KB_H + 0.006, "Mat_MetalBrushed", col)
    create_box("KS_Rim_N", ks_x0 + 0.005, ks_x1 - 0.005, ks_y1 - 0.005, ks_y1 + 0.012, KB_H + EPS, KB_H + 0.006, "Mat_MetalBrushed", col)

    # ---- 3. OPPOSITE KITCHEN WALL: STOVE (115w) + ENCLAVE (entrance side) + TRIM 2 (7cm) ----
    opp_d = 0.62
    opp_x0 = X_KIT_E - opp_d        # 4.03
    opp_x1 = X_KIT_E - 0.002        # 2mm clear of Bath 2 / HS wall (zero z-fighting!)
    opp_y0 = Y_HALL_N               # 4.65
    opp_y1 = 7.25                   # 7.25

    t2 = TRIM_2
    create_box("Kitchen_Trim2_South", opp_x0, opp_x1, opp_y0, opp_y0 + t2, EPS, CEIL_1 - EPS, "Mat_WoodTrim", col)
    create_box("Kitchen_Trim2_North", opp_x0, opp_x1, opp_y1 - t2, opp_y1, EPS, CEIL_1 - EPS, "Mat_WoodTrim", col)
    create_box("Kitchen_Trim2_Top", opp_x0, opp_x1, opp_y0 + t2, opp_y1 - t2, CEIL_1 - t2, CEIL_1 - EPS, "Mat_WoodTrim", col)

    # Stove section (1.15m wide, South side inside Trim2)
    st_y0 = opp_y0 + t2             # 4.72
    st_y1 = st_y0 + STOVE_W         # 5.87
    create_box("Kitchen_Stove_Base", opp_x0 + 0.02, opp_x1, st_y0, st_y1, EPS, KB_H - 0.04, "Mat_CabinetWhite", col)
    create_box("Kitchen_Stove_Counter", opp_x0, opp_x1, st_y0, st_y1, KB_H - 0.04, KB_H, "Mat_KitchenCounter", col)
    create_box("Kitchen_Cooktop", opp_x0 + 0.06, opp_x1 - 0.08, st_y0 + 0.16, st_y1 - 0.16, KB_H + EPS, KB_H + 0.012, "Mat_Cooktop", col)
    create_box("Kitchen_Stove_Backsplash", opp_x1 - 0.015, opp_x1, st_y0, st_y1, KB_H + EPS, 1.55, "Mat_KitchenCounter", col)
    create_box("Kitchen_UpperCab_Stove", opp_x0 + 0.22, opp_x1, st_y0, st_y1, 1.55, CEIL_1 - t2 - EPS, "Mat_CabinetWhite", col)

    # Vertical divider panel between Stove section and Entrance-side Enclave
    div_t = 0.04
    create_box("Kitchen_Enclave_Divider", opp_x0, opp_x1, st_y1, st_y1 + div_t, EPS, CEIL_1 - t2 - EPS, "Mat_WoodTrim", col)

    # Enclave (towards entrance side: recessed alcove with upper cabinet)
    enc_y0 = st_y1 + div_t
    enc_y1 = opp_y1 - t2
    create_box("Kitchen_Enclave_TopCab", opp_x0 + 0.02, opp_x1, enc_y0, enc_y1, 2.05, CEIL_1 - t2 - EPS, "Mat_CabinetWhite", col)


def build_bathrooms():
    col = "07_Bathrooms"

    # ---- BATHROOM 2 ----
    b2_lx0 = X_B2_E - BATH2_LEDGE_D
    b2_lx1 = X_B2_E - 0.010
    b2_ly0 = Y_BATH_S + 0.08
    b2_ly1 = Y_BATH_N - 0.10
    create_box("Bath2_FloatingCounter", b2_lx0, b2_lx1, b2_ly0, b2_ly1, BATH_GAP, BATH_COUNTER_TOP, "Mat_BathroomCounter", col)

    m_z0, m_z1 = 1.12, 2.32
    create_box("Bath2_MirrorCabinet_Box", b2_lx1 - MIRROR_D, b2_lx1, b2_ly0 + 0.04, b2_ly1 - 0.04, m_z0, m_z1, "Mat_WoodTrim", col)
    create_box("Bath2_Mirror_Glass", b2_lx1 - MIRROR_D - 0.008, b2_lx1 - MIRROR_D - EPS, b2_ly0 + 0.05, b2_ly1 - 0.05, m_z0 + 0.01, m_z1 - 0.01, "Mat_Mirror", col)

    create_box("Bath2_BeforeShower_Ledge", X_B2_W + 0.010, 5.65, Y_BATH_N - BATH2_BF_SHOWER_D, Y_BATH_N - 0.010, 0.0, 1.05, "Mat_Marble", col)
    create_box("Bath2_Shower_Curb", 5.62, 5.68, Y_BATH_S, Y_BATH_N - BATH2_BF_SHOWER_D - EPS, -0.007, 0.05, "Mat_Marble", col)
    create_box("Bath2_Shower_Glass", 5.643, 5.657, Y_BATH_S + 0.05, Y_BATH_N - BATH2_BF_SHOWER_D - 0.55, 0.05 + EPS, 2.15, "Mat_ClearGlass", col)

    # ---- BATHROOM 1 (MASTER BATH) ----
    b1_lx0 = X_MBATH_W + 0.010
    b1_lx1 = X_MBATH_W + BATH1_LEDGE_D
    b1_ly0 = Y_BATH_S + 0.08
    b1_ly1 = Y_BATH_N - 0.10
    create_box("MasterBath_FloatingCounter", b1_lx0, b1_lx1, b1_ly0, b1_ly1, BATH_GAP, BATH_COUNTER_TOP, "Mat_BathroomCounter", col)

    create_box("MasterBath_MirrorCabinet_Box", b1_lx0, b1_lx0 + MIRROR_D, b1_ly0 + 0.04, b1_ly1 - 0.04, m_z0, m_z1, "Mat_WoodTrim", col)
    create_box("MasterBath_Mirror_Glass", b1_lx0 + MIRROR_D + EPS, b1_lx0 + MIRROR_D + 0.008, b1_ly0 + 0.05, b1_ly1 - 0.05, m_z0 + 0.01, m_z1 - 0.01, "Mat_Mirror", col)

    create_box("MasterBath_Shower_Curb", 10.48, 10.54, Y_BATH_S, Y_BATH_N - 0.010, -0.007, 0.05, "Mat_Marble", col)
    create_box("MasterBath_Shower_Glass", 10.503, 10.517, Y_BATH_S + 0.65, Y_BATH_N - 0.02, 0.05 + EPS, 2.15, "Mat_ClearGlass", col)


def build_bedroom2_loft():
    """Bedroom 2 Loft (B2) & Stairs using black woodtrim texture."""
    col = "08_Bedroom2_Loft"

    loft_x0 = 6.75
    loft_x1 = X_BED2_E - EPS    # 8.949
    loft_y0 = Y_BW_N + EPS      # 0.601
    stairs_run = STAIR_COUNT * STAIR_TREAD  # 1.38m
    loft_y1 = Y_BED_N - stairs_run          # 2.07m
    loft_top = LOFT_BOT + LOFT_THICK        # 2.05m

    create_box("Loft_BedPlatform", loft_x0, loft_x1, loft_y0, loft_y1, LOFT_BOT, loft_top, "Mat_WoodTrim", col)
    create_box("Loft_SideLanding", loft_x0, loft_x1 - STAIR_W - EPS, loft_y1, loft_y1 + 0.35, LOFT_BOT, loft_top, "Mat_WoodTrim", col)

    st_x0 = loft_x1 - STAIR_W
    st_x1 = loft_x1
    riser_h = loft_top / (STAIR_COUNT + 1)
    for i in range(STAIR_COUNT):
        sy_hi = Y_BED_N - EPS - i * STAIR_TREAD
        sy_lo = sy_hi - STAIR_TREAD
        step_top = (i + 1) * riser_h
        create_box(f"Loft_Stair_Step_{i+1}", st_x0, st_x1, sy_lo + EPS, sy_hi, EPS, step_top, "Mat_WoodTrim", col)

    # Two cylindrical matte-black steel support columns (stopping cleanly at underside of loft!)
    create_cylinder("Loft_Column_North", loft_x0 + 0.05, loft_y1 + 0.28, 0.0, LOFT_BOT, 0.04, "Mat_MetalDark", col)
    create_cylinder("Loft_Column_South", loft_x0 + 0.05, loft_y0 + 0.08, 0.0, LOFT_BOT, 0.04, "Mat_MetalDark", col)

    # Frameless glass balustrade + slim brushed steel top handrails (disjoint corner!)
    bal_h = 0.80
    create_box("Loft_GlassRail_West", loft_x0, loft_x0 + 0.015, loft_y0 + 0.05, loft_y1 + 0.335, loft_top + EPS, loft_top + bal_h, "Mat_ClearGlass", col)
    create_box("Loft_GlassRail_North", loft_x0 + 0.015, st_x0 - EPS, loft_y1 + 0.335, loft_y1 + 0.35, loft_top + EPS, loft_top + bal_h, "Mat_ClearGlass", col)
    create_box("Loft_Handrail_West", loft_x0 - 0.008, loft_x0 + 0.023, loft_y0 + 0.05, loft_y1 + 0.36, loft_top + bal_h + EPS, loft_top + bal_h + 0.025, "Mat_MetalBrushed", col)
    create_box("Loft_Handrail_North", loft_x0 + 0.023, st_x0 - EPS, loft_y1 + 0.325, loft_y1 + 0.36, loft_top + bal_h + EPS, loft_top + bal_h + 0.025, "Mat_MetalBrushed", col)

    # Sloped glass balustrade along West side of stairs
    mesh = bpy.data.meshes.new("Loft_Stair_GlassRail")
    bm = bmesh.new()
    gx0, gx1 = st_x0 - 0.016, st_x0 - EPS
    y_bot, z_bot = Y_BED_N - EPS, riser_h
    y_top, z_top = loft_y1, loft_top
    verts_l = [
        bm.verts.new((gx0, y_bot, z_bot)),
        bm.verts.new((gx0, y_top, z_top)),
        bm.verts.new((gx0, y_top, z_top + bal_h)),
        bm.verts.new((gx0, y_bot, z_bot + bal_h)),
    ]
    verts_r = [
        bm.verts.new((gx1, y_bot, z_bot)),
        bm.verts.new((gx1, y_top, z_top)),
        bm.verts.new((gx1, y_top, z_top + bal_h)),
        bm.verts.new((gx1, y_bot, z_bot + bal_h)),
    ]
    bm.faces.new(verts_l)
    bm.faces.new(list(reversed(verts_r)))
    for k in range(4):
        kn = (k + 1) % 4
        bm.faces.new([verts_l[k], verts_r[k], verts_r[kn], verts_l[kn]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Loft_Stair_GlassRail", mesh)
    obj.data.materials.append(MATERIALS["Mat_ClearGlass"])
    link_obj(obj, col)


def build_balcony_and_planter():
    """Open planter (extending woodgrain2) + Railing RL (6cm x 170cm) with strictly disjoint posts/rails."""
    col = "09_Balcony"
    bx0 = X0 - 0.08
    bx1 = X_LIV_E

    # ---- OPEN PLANTER TROUGH (disjoint corners!) ----
    curb_h = 0.16
    wall_p = 0.08
    create_box("Planter_Bottom", bx0, bx1, Y0, Y_PLANTER_N, -SLAB_T, -0.04, "Mat_WoodGrain2", col, rotate_top_uv_90=True)
    create_box("Planter_SoilBed", bx0 + wall_p, bx1 - wall_p, Y0 + wall_p, Y_PLANTER_N - wall_p, -0.04, 0.04, "Mat_Soil", col)
    create_box("Planter_Curb_North", bx0, bx1, Y_PLANTER_N - wall_p, Y_PLANTER_N, -0.04, curb_h, "Mat_WoodGrain2", col, rotate_top_uv_90=True)
    create_box("Planter_Curb_South", bx0, bx1, Y0, Y0 + wall_p, -0.04, curb_h, "Mat_WoodGrain2", col, rotate_top_uv_90=True)
    create_box("Planter_Curb_West", bx0, bx0 + wall_p, Y0 + wall_p, Y_PLANTER_N - wall_p, -0.04, curb_h, "Mat_WoodGrain2", col)
    create_box("Planter_Curb_East", bx1 - wall_p, bx1, Y0 + wall_p, Y_PLANTER_N - wall_p, -0.04, curb_h, "Mat_WoodGrain2", col)
    # Continue low woodgrain2 curb under West railing along balcony deck edge so RL_West sits solidly on curb
    create_box("Balcony_Curb_West", bx0, bx0 + wall_p, Y_PLANTER_N, Y_BALC_N - 0.06, -0.015, curb_h, "Mat_WoodGrain2", col)

    # ---- BALCONY RAILING (RL): 6cm deep x 170cm high ----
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

        # Horizontal rails & glass panels run strictly BETWEEN adjacent posts (ZERO coplanar overlap!)
        for i in range(bays):
            g0 = post_ranges[i][1]
            g1 = post_ranges[i + 1][0]
            seg(f"Rail_Bottom_{i}", g0, g1, z_start, z_start + 0.04, "Mat_MetalBrushed", thick=bar)
            seg(f"Rail_MidTop_{i}", g0, g1, z_glass_top - 0.04, z_glass_top, "Mat_MetalBrushed", thick=bar)
            seg(f"Rail_Crown_{i}", g0, g1, z_top - 0.04, z_top, "Mat_MetalBrushed", thick=bar)
            seg(f"Glass_{i}", g0, g1, z_start + 0.04, z_glass_top - 0.04, "Mat_ClearGlass", thick=0.012)

    # South railing run (includes SW corner post)
    build_railing_run("RL_South", "x", Y0 + 0.01, bx0, bx1, bays=3, z_start=curb_h, skip_first_post=False)
    # West railing run starts cleanly at SW corner post's North face (skip_first_post=True -> zero overlap!)
    build_railing_run("RL_West", "y", bx0 + 0.01, Y0 + 0.01, Y_BALC_N - 0.06, bays=2, z_start=curb_h, skip_first_post=True)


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
        ("Light_Bed2_Loft", (7.3, 2.2, CEIL_2 - 0.12), 130, 1.6),
        ("Light_MasterBed", (10.4, 2.6, CEIL_2 - 0.12), 150, 2.0),
        ("Light_Bath2", (6.0, 5.6, CEIL_1 - 0.10), 70, 1.0),
        ("Light_MasterBath", (10.1, 5.6, CEIL_1 - 0.10), 80, 1.2),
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
    add_camera("Cam_Living_Kitchen", (0.55, 2.35, 1.65), (3.6, 5.6, 1.35), lens=20.0)
    # Unobstructed view inside Bedroom 2 showing full stairs, loft platform, columns, glass rail & BW window
    add_camera("Cam_Bed2_Loft", (5.95, 2.35, 1.50), (8.15, 2.05, 1.50), lens=17.0)
    add_camera("Cam_Master_Bath", (11.1, 1.2, 1.60), (9.3, 5.2, 1.30), lens=20.0)
    add_camera("Cam_Balcony", (3.25, 1.65, 1.50), (0.3, 0.4, 1.15), lens=20.0)
    bpy.context.scene.camera = cam_iso


def render_previews():
    os.makedirs(RENDER_DIR, exist_ok=True)
    scene = bpy.context.scene
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 800
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 88

    ceil_col = get_collection("03_Ceilings")

    ceil_col.hide_render = True
    for cname, fname in [("Cam_Cutaway_Iso", "01_cutaway_iso.jpg"), ("Cam_TopDown_Plan", "02_topdown_plan.jpg")]:
        scene.camera = bpy.data.objects[cname]
        scene.render.filepath = os.path.join(RENDER_DIR, fname)
        bpy.ops.render.render(write_still=True)

    ceil_col.hide_render = False
    for cname, fname in [
        ("Cam_Living_Kitchen", "03_living_kitchen.jpg"),
        ("Cam_Bed2_Loft", "04_bedroom2_loft.jpg"),
        ("Cam_Master_Bath", "05_master_bath.jpg"),
        ("Cam_Balcony", "06_balcony_railing.jpg"),
    ]:
        scene.camera = bpy.data.objects[cname]
        scene.render.filepath = os.path.join(RENDER_DIR, fname)
        bpy.ops.render.render(write_still=True)


def export_validation():
    """
    Verify clean dual-target exports for Apple Vision Pro (USDZ) and Three.js (GLB),
    excluding lighting/camera helpers so assets are directly drop-in ready.
    """
    export_dir = os.path.join(ROOT, "exports")
    os.makedirs(export_dir, exist_ok=True)

    # Ensure ceilings are visible for export; hide lights/cameras from selection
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
    import sys
    only_balcony = "--only-balcony" in sys.argv
    skip_renders = "--skip-renders" in sys.argv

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
    build_lighting_and_cameras()

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"Saved Blender file: {OUT_BLEND}")

    if only_balcony:
        os.makedirs(RENDER_DIR, exist_ok=True)
        scene = bpy.context.scene
        scene.render.resolution_x = 1280
        scene.render.resolution_y = 800
        scene.render.image_settings.file_format = "JPEG"
        scene.render.image_settings.quality = 88
        get_collection("03_Ceilings").hide_render = False
        scene.camera = bpy.data.objects["Cam_Balcony"]
        scene.render.filepath = os.path.join(RENDER_DIR, "06_balcony_railing.jpg")
        bpy.ops.render.render(write_still=True)
    elif not skip_renders:
        render_previews()
        print(f"Saved preview renders in: {RENDER_DIR}")

    export_validation()


if __name__ == "__main__":
    main()
