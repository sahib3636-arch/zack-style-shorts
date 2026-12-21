"""

restyled to the clay look: procedural subsurface skin, sculpted-look hair
asset, garment assets, FACS expression units as shape keys for acting.

Requires MPFB2 extension installed in Blender (see README) and the CC0
system assets under assets/ (fetched by tools/fetch_assets.py).
"""
import bpy
import os
import math

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")

def _mpfb():
    bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mpfb")
    from bl_ext.user_default.mpfb.services.humanservice import HumanService
    from bl_ext.user_default.mpfb.services.targetservice import TargetService
    return HumanService, TargetService

def clay_mat(name, color, roughness=0.42, subsurface=0.45, spec=0.4):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    lin = tuple(c ** 2.2 for c in color)
    bsdf.inputs["Base Color"].default_value = (*lin, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = spec
    if subsurface:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
        bsdf.inputs["Subsurface Scale"].default_value = 0.008
        if hasattr(bsdf, "subsurface_method"):
            bsdf.subsurface_method = 'BURLEY'
    return m

EXPRESSION_UNITS = [
    "mouth-open", "mouth-corner-puller", "mouth-depression",
    "mouth-upward-retraction", "mouth-pursing", "mouth-retraction",
    "eyebrows-left-up", "eyebrows-right-up",
    "eyebrows-left-down", "eyebrows-right-down",
    "eyebrows-left-inner-up", "eyebrows-right-inner-up",
    "eye-left-closure", "eye-right-closure",
    "eye-left-opened-up", "eye-right-opened-up",
    "nose-left-dilatation", "nose-right-dilatation",
]

def build_character2(hair="short01", suit="male_casualsuit05",
                     shoes="shoes03", skin_tone=(0.96, 0.72, 0.56)):
    HumanService, TargetService = _mpfb()
    macro = TargetService.get_default_macro_info_dict()
    macro.update({"gender": 0.94, "age": 0.40, "muscle": 0.42,
                  "weight": 0.42, "proportions": 0.52, "height": 0.56,
                  "cupsize": 0.5, "firmness": 0.5,
                  "race": {"asian": 0.15, "caucasian": 0.70, "african": 0.15}})
    human = HumanService.create_human(macro_detail_dict=macro, scale=0.1)
    human.name = "char_body"
    rig = HumanService.add_builtin_rig(human, "default")
    rig.name = "char_rig"

    def add_asset(rel, asset_type):
        path = os.path.join(ASSETS, rel)
        obj = HumanService.add_mhclo_asset(path, human, asset_type=asset_type,
                                           subdiv_levels=1)
        return obj

    eyes = add_asset("eyes/high-poly/high-poly.mhclo", "Eyes")
    brows = add_asset("eyebrows/eyebrow001/eyebrow001.mhclo", "Eyebrows")
    teeth = add_asset("teeth/teeth_base/teeth_base.mhclo", "Teeth")
    hair_obj = add_asset(f"hair/{hair}/{hair}.mhclo", "Hair")
    suit_obj = add_asset(f"clothes/{suit}/{suit}.mhclo", "Clothes")
    shoes_obj = add_asset(f"clothes/{shoes}/{shoes}.mhclo", "Clothes")

    # ---- clay restyle: replace materials with clean plasticine versions
    skin = clay_mat("clay_skin", skin_tone, roughness=0.38, subsurface=0.55)
    human.data.materials.clear()
    human.data.materials.append(skin)
    # subtle skin micro-bump so light plays on it (not flat plastic)
    nt = skin.node_tree
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 220.0
    noise.inputs["Detail"].default_value = 2.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"],
                 nt.nodes["Principled BSDF"].inputs["Normal"])

    hair_m = clay_mat("clay_hair", (0.15, 0.10, 0.07), roughness=0.62,
                      subsurface=0.2)
    for o in (hair_obj, brows):
        if o:
            o.data.materials.clear()
            o.data.materials.append(hair_m)
    if teeth:
        teeth.data.materials.clear()
        teeth.data.materials.append(
            clay_mat("clay_teeth", (0.97, 0.96, 0.92), roughness=0.25,
                     subsurface=0.25))

    # subdiv for smooth clay forms
    for o in (human, suit_obj, shoes_obj, hair_obj):
        if o and not any(m.type == 'SUBSURF' for m in o.modifiers):
            mod = o.modifiers.new("subdiv", 'SUBSURF')
            mod.levels = 1
            mod.render_levels = 2

    # ---- expression units as shape keys (caucasian set)
    data_dir = os.path.join(
        os.path.expanduser("~/.config/blender/4.5/extensions/user_default/"
                           "mpfb/data/targets/expression/units/caucasian"))
    for unit in EXPRESSION_UNITS:
        path = os.path.join(data_dir, unit + ".target.gz")
        if os.path.exists(path):
            TargetService.load_target(human, path, weight=0.0, name=unit)
    _load_cheek_and_ranges(human, TargetService)
    _eyes_origin(eyes)

    C = dict(body=human, rig=rig, eyes=eyes, brows=brows, teeth=teeth,
             hair=hair_obj, suit=suit_obj, shoes=shoes_obj)
    return C

# ---------------------------------------------------------------- acting

EXPRESSIONS2 = {   # exaggerated cartoon amplitude on a realistic base
    'calm':     {},
    'smile':    {'mouth-corner-puller': 1.35, 'mouth-upward-retraction': 0.55,
                  'eyebrows-left-up': 0.4, 'eyebrows-right-up': 0.4,
                  'cheek-volume': 0.7},
    'curious':  {'eyebrows-left-up': 1.45, 'eyebrows-right-up': 0.55,
                 'eye-left-opened-up': 0.9, 'eye-right-opened-up': 0.9,
                 'mouth-pursing': 0.7},
    'shocked':  {'eyebrows-left-up': 1.7, 'eyebrows-right-up': 1.7,
                 'eye-left-opened-up': 1.7, 'eye-right-opened-up': 1.7,
                 'mouth-open': 1.75, 'mouth-retraction': 0.5,
                 'nose-left-dilatation': 0.9, 'nose-right-dilatation': 0.9},
    'worried':  {'eyebrows-left-inner-up': 1.45, 'eyebrows-right-inner-up': 1.45,
                 'eyebrows-left-down': 0.45, 'eyebrows-right-down': 0.45,
                 'mouth-depression': 1.1},
    'strained': {'eyebrows-left-down': 1.5, 'eyebrows-right-down': 1.5,
                 'eye-left-closure': 0.8, 'eye-right-closure': 0.8,
                 'mouth-retraction': 1.1, 'cheek-volume': 0.5},
    'sleepy':   {'eye-left-closure': 1.0, 'eye-right-closure': 1.0,
                 'mouth-open': 0.25},
}
JAW_OPEN = {'calm': 0, 'smile': 4, 'curious': 2, 'shocked': 20,
            'worried': 0, 'strained': 0, 'sleepy': 3}
EYE_BULGE = {'calm': 1.0, 'smile': 1.04, 'curious': 1.12, 'shocked': 1.26,
             'worried': 1.05, 'strained': 0.96, 'sleepy': 1.0}

TUFT_STATES = {  # (droop, spike) — hero's emotion antenna
    'calm': (0.20, 0.0), 'smile': (0.0, 0.30), 'curious': (0.10, 0.15),
    'shocked': (0.0, 1.0), 'worried': (0.85, 0.0),
    'strained': (0.50, 0.0), 'sleepy': (1.0, 0.0),
}

def expression2(C, name, frame, extra=None):
    vals = dict(EXPRESSIONS2[name])
    if extra:
        vals.update(extra)
    if C.get('tuft') is not None:
        droop, spike = TUFT_STATES[name]
        kb = C['tuft'].data.shape_keys.key_blocks
        kb['droop'].value = droop
        kb['droop'].keyframe_insert("value", frame=frame)
        kb['spike'].value = spike
        kb['spike'].keyframe_insert("value", frame=frame)
    kb = C['body'].data.shape_keys.key_blocks
    for unit in EXPRESSION_UNITS + ['cheek-volume']:
        if unit in kb:
            kb[unit].value = vals.get(unit, 0.0)
            kb[unit].keyframe_insert("value", frame=frame)
    if 'jaw' in C['rig'].pose.bones:
        pb = C['rig'].pose.bones['jaw']
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (math.radians(JAW_OPEN[name]), 0, 0)
        pb.keyframe_insert("rotation_euler", frame=frame)
    if C.get('eyes') is not None:
        s = EYE_BULGE[name]
        C['eyes'].scale = (s, s, s)
        C['eyes'].keyframe_insert("scale", frame=frame)

def blink2(C, frame, dur=4):
    kb = C['body'].data.shape_keys.key_blocks
    for unit in ('eye-left-closure', 'eye-right-closure'):
        if unit in kb:
            cur = kb[unit].value
            kb[unit].keyframe_insert("value", frame=frame - dur)
            kb[unit].value = 1.0
            kb[unit].keyframe_insert("value", frame=frame)
            kb[unit].value = cur
            kb[unit].keyframe_insert("value", frame=frame + dur)

def bone(C, name):
    return C['rig'].pose.bones[name]

def pose_bones(C, frame, rotations):
    """rotations: {bone_name: (x, y, z) degrees, XYZ euler, local}."""
    for name, rot in rotations.items():
        pb = bone(C, name)
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = tuple(math.radians(a) for a in rot)
        pb.keyframe_insert("rotation_euler", frame=frame)

def root_key(C, frame, loc, rot=(0, 0, 0)):
    rig = C['rig']
    rig.location = loc
    rig.rotation_euler = tuple(math.radians(a) for a in rot)
    rig.keyframe_insert("location", frame=frame)
    rig.keyframe_insert("rotation_euler", frame=frame)

# ---------------------------------------------------------------- hero/NPC
"""
Hero signature: round tortoiseshell glasses, deep-teal jacket over coral
shirt, dark jeans, white-red sneakers, warm skin, swept dark-brown hair.
NPC: plain shirt colours, no glasses, simpler hair. Female NPC: long
"""

def recolor_image(src_path, dst_path, jacket, shirt, jeans_boost=1.15,
                  blue_shirt=False):
    """Remap a garment diffuse texture to clay colours, keeping shading.
    Classes by hue: blue=jeans, red-dark=shirt, low-sat mid=jacket."""
    import numpy as np
    img = bpy.data.images.load(src_path)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    sat = px[..., :3].max(axis=2) - px[..., :3].min(axis=2)
    out = px.copy()

    def apply(mask, target, ref_lum):
        shade = np.clip(lum / ref_lum, 0.5, 1.3)
        for c in range(3):
            out[..., c] = np.where(mask, target[c] * shade, out[..., c])

    is_blue = (b > r + 0.06) & (b > g + 0.02) & (lum > 0.08)
    # suit01's shirt is blue in the source texture: bright blue = shirt,
    # darker textured blue = jeans. suit05's shirt is red (handled below).
    is_shirt = ((r > g + 0.04) & (r > b + 0.02)) | (blue_shirt & is_blue & (lum > 0.34))
    is_jeans = is_blue & ~is_shirt
    is_jacket = (sat < 0.16) & (lum > 0.12) & (lum < 0.75) & ~is_jeans & ~is_shirt
    apply(is_jacket, jacket, 0.42)
    apply(is_shirt, shirt, 0.30)
    # jeans: boost saturation toward clean blue
    for c, tgt in enumerate((0.16, 0.32, 0.72)):
        shade = np.clip(lum / 0.38, 0.5, 1.3)
        out[..., c] = np.where(is_jeans,
                               out[..., c] * 0.35 + tgt * shade * 0.65,
                               out[..., c])
    img.pixels = out.flatten().tolist()
    img.filepath_raw = dst_path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    return dst_path

def set_garment_texture(obj, tex_path, roughness=0.55):
    m = bpy.data.materials.new(obj.name + "_clay")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Subsurface Weight"].default_value = 0.18
    bsdf.inputs["Subsurface Scale"].default_value = 0.006
    if hasattr(bsdf, "subsurface_method"):
        bsdf.subsurface_method = 'BURLEY'
    tex = m.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(tex_path)
    m.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    obj.data.materials.clear()
    obj.data.materials.append(m)
    return m

def attach_to_bone(obj, rig, bone_name):
    """Weight all verts to one bone + armature modifier (accessories)."""
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
    mod = obj.modifiers.new("armature", 'ARMATURE')
    mod.object = rig
    obj.parent = rig
    return obj

def build_glasses(C):
    """Round tortoiseshell glasses — hero signature accessory."""
    from props import torus, rounded_box, cylinder
    eyes = C['eyes']
    # eye asset bounds -> glasses placement
    bb = [eyes.matrix_world @ __import__('mathutils').Vector(c)
          for c in eyes.bound_box]
    cx = sum(v.x for v in bb) / 8
    cy = min(v.y for v in bb) - 0.012
    cz = sum(v.z for v in bb) / 8 + 0.004
    frame_m = clay_mat("glasses_frame", (0.23, 0.12, 0.07), roughness=0.32,
                       subsurface=0.1)
    parts = []
    for sx in (-1, 1):
        rim = torus(f"glasses_rim{sx}", (cx + 0.037 * sx, cy, cz),
                    0.031, 0.0045, frame_m, rot=(0, 0, 0))
        parts.append(rim)
        temple = cylinder(f"glasses_temple{sx}",
                          (cx + 0.068 * sx, cy + 0.055, cz + 0.012),
                          0.0035, 0.115, frame_m,
                          rot=(math.radians(90), 0, 0))
        parts.append(temple)
    bridge = rounded_box("glasses_bridge", (cx, cy, cz + 0.014),
                         (0.028, 0.006, 0.007), frame_m, bevel=0.003)
    parts.append(bridge)
    # join into one object, attach to head bone
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    glasses = bpy.context.object
    glasses.name = "hero_glasses"
    attach_to_bone(glasses, C['rig'], 'head')
    return glasses

RELAXED = {
    'upperarm01.L': (0, 0, -38), 'upperarm01.R': (0, 0, 38),
    'lowerarm01.L': (-14, 0, 0), 'lowerarm01.R': (-14, 0, 0),
    'upperleg01.L': (0, 0, -3), 'upperleg01.R': (0, 0, 3),
    'head': (0, 0, 0), 'neck01': (0, 0, 0),
}

def build_hero():
    C = build_character2(hair="short02", suit="male_casualsuit05",
                         shoes="shoes03", skin_tone=(0.97, 0.68, 0.50))
    tex_dir = os.path.join(ASSETS, "clothes", "male_casualsuit05")
    dst = os.path.join(tex_dir, "hero_recolor.png")
    if not os.path.exists(dst):
        recolor_image(os.path.join(tex_dir, "male_casualsuit05_diffuse.png"),
                      dst, jacket=(0.04, 0.42, 0.47), shirt=(0.93, 0.36, 0.20))
    set_garment_texture(C['suit'], dst)
    # sneakers: white with red accent via flat clay colour
    C['shoes'].data.materials.clear()
    C['shoes'].data.materials.append(
        clay_mat("hero_shoes", (0.94, 0.93, 0.90), roughness=0.45,
                 subsurface=0.15))
    C['tuft'] = build_tuft(C)
    missing_tooth(C)
    # slightly larger head for thumbnail read
    pb = C['rig'].pose.bones['head']
    pb.scale = (1.07, 1.07, 1.07)
    return C

def build_npc(shirt_color=None, female=False):
    if shirt_color is None:
        shirt_color = (0.96, 0.45, 0.65) if female else (0.35, 0.55, 0.85)
    HumanService, TargetService = _mpfb()
    macro = TargetService.get_default_macro_info_dict()
    macro.update({"gender": 0.12 if female else 0.90,
                  "age": 0.42, "muscle": 0.38, "weight": 0.44,
                  "proportions": 0.5, "height": 0.50 if female else 0.54,
                  "cupsize": 0.55 if female else 0.5, "firmness": 0.5,
                  "race": {"asian": 0.2, "caucasian": 0.6, "african": 0.2}})
    human = HumanService.create_human(macro_detail_dict=macro, scale=0.1)
    human.name = "npc_body"
    rig = HumanService.add_builtin_rig(human, "default")
    rig.name = "npc_rig"

    def add_asset(rel, asset_type):
        return HumanService.add_mhclo_asset(
            os.path.join(ASSETS, rel), human, asset_type=asset_type,
            subdiv_levels=1)

    eyes = add_asset("eyes/high-poly/high-poly.mhclo", "Eyes")
    brows = add_asset("eyebrows/eyebrow001/eyebrow001.mhclo", "Eyebrows")
    teeth = add_asset("teeth/teeth_base/teeth_base.mhclo", "Teeth")
    hair_obj = add_asset("hair/long01/long01.mhclo" if female
                         else "hair/short01/short01.mhclo", "Hair")
    suit_name = "male_casualsuit05" if female else "male_casualsuit01"
    suit_obj = add_asset(f"clothes/{suit_name}/{suit_name}.mhclo", "Clothes")
    shoes_obj = add_asset("clothes/shoes03/shoes03.mhclo", "Clothes")

    skin = clay_mat("npc_skin", (0.95, 0.70, 0.54), roughness=0.4,
                    subsurface=0.5)
    human.data.materials.clear()
    human.data.materials.append(skin)
    hair_m = clay_mat("npc_hair", (0.20, 0.13, 0.09), roughness=0.52,
                      subsurface=0.2)
    for o in (hair_obj, brows):
        if o:
            o.data.materials.clear()
            o.data.materials.append(hair_m)
    if teeth:
        teeth.data.materials.clear()
        teeth.data.materials.append(
            clay_mat("npc_teeth", (0.97, 0.96, 0.92), roughness=0.25,
                     subsurface=0.25))
    tag = "pink" if female else "%02x%02x%02x" % tuple(
        int(c * 255) for c in shirt_color)
    tex_dir = os.path.join(ASSETS, "clothes", suit_name)
    dst = os.path.join(tex_dir, f"npc_recolor_{tag}.png")
    if not os.path.exists(dst):
        recolor_image(os.path.join(tex_dir, f"{suit_name}_diffuse.png"),
                      dst,
                      jacket=shirt_color if female else (0.45, 0.47, 0.50),
                      shirt=(0.95, 0.93, 0.90) if female else shirt_color,
                      blue_shirt=not female)
    set_garment_texture(suit_obj, dst)
    shoes_obj.data.materials.clear()
    shoes_obj.data.materials.append(
        clay_mat("npc_shoes", (0.30, 0.30, 0.33), roughness=0.5,
                 subsurface=0.1))
    for o in (human, suit_obj, shoes_obj, hair_obj):
        if o and not any(m.type == 'SUBSURF' for m in o.modifiers):
            mod = o.modifiers.new("subdiv", 'SUBSURF')
            mod.levels = 1
            mod.render_levels = 2
    data_dir = os.path.expanduser(
        "~/.config/blender/4.5/extensions/user_default/mpfb/data/targets/"
        "expression/units/caucasian")
    for unit in EXPRESSION_UNITS:
        path = os.path.join(data_dir, unit + ".target.gz")
        if os.path.exists(path):
            TargetService.load_target(human, path, weight=0.0, name=unit)
    _load_cheek_and_ranges(human, TargetService)
    _eyes_origin(eyes)
    return dict(body=human, rig=rig, eyes=eyes, brows=brows, teeth=teeth,
                hair=hair_obj, suit=suit_obj, shoes=shoes_obj)

def build_tuft(C):
    """Hero signature: one stubborn cowlick, acts as emotion antenna.
    Shape keys: droop (sad/confused) and spike (shocked).

    A lock of hair, not a spike: an elliptical-section sweep (wide
    side-to-side, flattened front-to-back) along a spine that rises
    out of the crown, curves gracefully forward and curls down a
    little at a tapered, rounded tip. The root is buried deep with a
    flared skirt so it melts into the hair cap instead of sitting on
    it. droop/spike bend progressively along the lock (root stays
    planted) rather than rotating it rigidly."""
    import mathutils
    Vector = mathutils.Vector
    # crown position from hair asset bounds
    hair = C['hair']
    bb = [hair.matrix_world @ Vector(c) for c in hair.bound_box]
    top_z = max(v.z for v in bb)
    crown = Vector((0.012, 0.008, top_z))

    # spine control points rel. crown: buried root at back of crown,
    # sweeping up, forward (-Y is the face) and curling down at tip,
    # drifting slightly to his left (+X) for asymmetry
    ctrl = [Vector(p) for p in (
        (-0.004,  0.032, -0.062),
        (-0.002,  0.021, -0.040),
        ( 0.000,  0.011, -0.019),
        ( 0.003, -0.002, -0.002),
        ( 0.008, -0.020,  0.013),
        ( 0.014, -0.042,  0.025),
        ( 0.021, -0.064,  0.031),
        ( 0.028, -0.084,  0.030),
        ( 0.034, -0.100,  0.024),
        ( 0.038, -0.111,  0.015),
    )]

    def catmull_rom(p0, p1, p2, p3, t):
        t2, t3 = t * t, t * t * t
        return 0.5 * ((2 * p1) + (-p0 + p2) * t
                      + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                      + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)

    def profile(stops, t):
        """Smooth (cosine) interpolation through (t, value) stops."""
        if t <= stops[0][0]:
            return stops[0][1]
        for (t0, v0), (t1, v1) in zip(stops, stops[1:]):
            if t <= t1:
                u = (t - t0) / (t1 - t0)
                return v0 + (v1 - v0) * (0.5 - 0.5 * math.cos(math.pi * u))
        return stops[-1][1]

    # half-width (X) along the lock: flared root, chunky body, soft tip
    width_stops = [(0.00, 0.054), (0.14, 0.051), (0.28, 0.045),
                   (0.44, 0.039), (0.62, 0.032), (0.78, 0.025),
                   (0.89, 0.018), (0.96, 0.012), (1.00, 0.004)]
    # thickness as a fraction of width: rounder at root/tip (blends in,
    # rounded end), flatter through the body like a swept lock
    flat_stops = [(0.00, 0.78), (0.30, 0.62), (0.60, 0.57),
                  (0.85, 0.64), (1.00, 0.80)]

    rings_n, sides = 30, 20
    spine = []
    for j in range(rings_n):
        u = j / (rings_n - 1) * (len(ctrl) - 1)
        k = min(int(u), len(ctrl) - 2)
        p0 = ctrl[max(k - 1, 0)]
        p3 = ctrl[min(k + 2, len(ctrl) - 1)]
        spine.append(crown + catmull_rom(p0, ctrl[k], ctrl[k + 1], p3,
                                         u - k))

    verts, faces, rings = [], [], []
    vert_t, vert_centre = [], []   # per-vertex lock parameter + spine pt
    for j, centre in enumerate(spine):
        t = j / (rings_n - 1)
        if j == 0:
            tang = (spine[1] - spine[0]).normalized()
        elif j == rings_n - 1:
            tang = (spine[-1] - spine[-2]).normalized()
        else:
            tang = (spine[j + 1] - spine[j - 1]).normalized()
        # side ~ world X (the lock's wide axis), normal in the YZ plane
        side = (Vector((1, 0, 0)) - tang * tang.x).normalized()
        norm = tang.cross(side).normalized()
        # gentle twist toward the tip so the lock turns like real hair
        twist = math.radians(20) * t * t
        axis_w = side * math.cos(twist) + norm * math.sin(twist)
        axis_t = norm * math.cos(twist) - side * math.sin(twist)
        rx = profile(width_stops, t)
        ry = rx * profile(flat_stops, t)
        ring = []
        for i in range(sides):
            a = 2 * math.pi * i / sides
            ca, sa = math.cos(a), math.sin(a)
            # faint centre groove along the top of the lock
            groove = 1.0 - 0.07 * math.exp(-(ca / 0.38) ** 2) \
                * max(0.0, sa) * math.sin(math.pi * min(t * 1.15, 1.0))
            off = (axis_w * (ca * rx) + axis_t * (sa * ry)) * groove
            ring.append(len(verts))
            verts.append(tuple(centre + off))
            vert_t.append(t)
            vert_centre.append(centre)
        rings.append(ring)
    for j in range(rings_n - 1):
        for i in range(sides):
            faces.append((rings[j][i], rings[j][(i + 1) % sides],
                          rings[j + 1][(i + 1) % sides], rings[j + 1][i]))
    # rounded tip cap: fan to a point a touch past the last ring
    tip_tang = (spine[-1] - spine[-2]).normalized()
    tip_pt = spine[-1] + tip_tang * 0.007
    ci = len(verts)
    verts.append(tuple(tip_pt))
    vert_t.append(1.0)
    vert_centre.append(spine[-1])
    for i in range(sides):
        faces.append((ci, rings[-1][i], rings[-1][(i + 1) % sides]))
    # root cap (buried inside the hair, just keeps the mesh closed)
    ci = len(verts)
    verts.append(tuple(spine[0]))
    vert_t.append(0.0)
    vert_centre.append(spine[0])
    for i in range(sides):
        faces.append((ci, rings[0][(i + 1) % sides], rings[0][i]))

    me = bpy.data.meshes.new("hero_tuft")
    me.from_pydata(verts, [], faces)
    me.update()
    tuft = bpy.data.objects.new("hero_tuft", me)
    bpy.context.collection.objects.link(tuft)
    hair_m = bpy.data.materials.get("clay_hair")
    if hair_m:
        me.materials.append(hair_m)
    for p in me.polygons:
        p.use_smooth = True
    mod = tuft.modifiers.new("subdiv", 'SUBSURF')
    mod.levels = 1
    mod.render_levels = 2

    # ---- shape keys: progressive bend, root planted in the crown
    pivot = crown + Vector((0.0, 0.006, -0.012))
    tuft.shape_key_add(name="Basis")

    def smoothstep(x):
        x = max(0.0, min(1.0, x))
        return x * x * (3 - 2 * x)

    # droop: flops forward and down so the tip hangs visibly in front
    # of the forehead (offset to his left, clear of the hair cap),
    # instead of collapsing into a bun on the crown. The spine keeps
    # its forward reach while dropping, rather than rotating rigidly
    # around the root, which would swing the tip back into the head.
    sk = tuft.shape_key_add(name="droop")
    for i, v in enumerate(tuft.data.vertices):
        w = smoothstep((vert_t[i] - 0.08) / 0.92)
        rel = vert_centre[i] - pivot
        centre = pivot + Vector((
            rel.x + 0.024 * w * w,
            rel.y - 0.028 * w * w,
            rel.z * (1 - 0.55 * w) - 0.112 * w ** 2.2))
        rot = mathutils.Matrix.Rotation(math.radians(58) * w, 4, 'X')
        sk.data[i].co = centre + rot @ (v.co - vert_centre[i])

    # spike: stands tall and straighter, keeping a soft forward hook
    # and most of its width so it never reads as a fin
    sk = tuft.shape_key_add(name="spike")
    for i, v in enumerate(tuft.data.vertices):
        w = smoothstep((vert_t[i] - 0.08) / 0.92)
        rel = vert_centre[i] - pivot
        centre = pivot + Vector((rel.x * (1 - 0.35 * w),
                                 rel.y * (1 - 0.68 * w),
                                 rel.z * (1 + 1.20 * w) + 0.016 * w))
        off = v.co - vert_centre[i]
        off = Vector((off.x * (1 - 0.14 * w), off.y * (1 - 0.10 * w),
                      off.z))
        # rotate the section upright as the lock straightens
        rot = mathutils.Matrix.Rotation(math.radians(-26) * w, 4, 'X')
        sk.data[i].co = centre + rot @ off

    attach_to_bone(tuft, C['rig'], 'head')
    return tuft

def missing_tooth(C):
    """Hero signature: one missing upper front tooth (gap shows on
    smile / open mouth). Deletes teeth verts in one tooth-sized box."""
    teeth = C['teeth']
    if not teeth:
        return
    import bmesh
    # locate front upper teeth: min Y (front), upper half
    vs = [teeth.matrix_world @ v.co for v in teeth.data.vertices]
    front_y = min(v.y for v in vs)
    zs = sorted(v.z for v in vs)
    mid_z = zs[len(zs) // 2]
    bm = bmesh.new()
    bm.from_mesh(teeth.data)
    kill = []
    for v in bm.verts:
        w = teeth.matrix_world @ v.co
        if (w.y < front_y + 0.018 and w.z > mid_z
                and 0.002 < w.x < 0.024):
            kill.append(v)
    if kill:
        bmesh.ops.delete(bm, geom=kill, context='VERTS')
        bm.to_mesh(teeth.data)
    bm.free()
    print(f"missing tooth: removed {len(kill)} verts")


def _load_cheek_and_ranges(human, TargetService):
    """Combined cheek-volume shape key + wide slider ranges for
    exaggerated acting."""
    base = os.path.expanduser(
        "~/.config/blender/4.5/extensions/user_default/mpfb/data/targets")
    for side in ('l', 'r'):
        path = os.path.join(base, "cheek", f"{side}-cheek-volume-incr.target.gz")
        if os.path.exists(path):
            TargetService.load_target(human, path, weight=0.0,
                                      name=f"cheek-{side}")
    kb = human.data.shape_keys.key_blocks
    if 'cheek-l' in kb and 'cheek-r' in kb:
        combo = human.shape_key_add(name="cheek-volume", from_mix=False)
        basis = kb[0]
        for i in range(len(combo.data)):
            combo.data[i].co = (kb['cheek-l'].data[i].co
                                + kb['cheek-r'].data[i].co
                                - basis.data[i].co)
    for block in kb[1:]:
        block.slider_min = -0.5
        block.slider_max = 2.2

def _eyes_origin(eyes):
    if eyes is None:
        return
    bpy.ops.object.select_all(action='DESELECT')
    eyes.select_set(True)
    bpy.context.view_layer.objects.active = eyes
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')

def head_squash(C, frame, sx=1.0, sz=1.0):
    """Cartoon squash-and-stretch on reactions (head bone scale)."""
    pb = C['rig'].pose.bones['head']
    base = 1.07 if C.get('tuft') is not None else 1.0
    pb.scale = (base * sx, base * sx, base * sz)
    pb.keyframe_insert("scale", frame=frame)
