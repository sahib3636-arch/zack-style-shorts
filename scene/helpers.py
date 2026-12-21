"""

Built entirely in code: lathe/ellipsoid body parts on a hierarchy of pivot
empties (clay-puppet style), shape-key mouth, movable brows/eyelids/pupils
for calm -> curious -> shocked acting. No external assets.

Character faces -Y (toward a camera at negative Y). Height ~1.78 m.
Usage:
    from helpers import build_character, pose, expression, keyframe_all
    char = build_character()
    pose(char, frame=1, **POSES['stand'])
    expression(char, 'calm', frame=1)
"""
import bpy
import math
from mathutils import Vector

# ---------------------------------------------------------------- materials

def mat(name, color, roughness=0.5, subsurface=0.0, sss_color=None,
        specular=0.35):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    lin = tuple(c ** 2.2 for c in color)   # author in sRGB, store linear
    bsdf.inputs["Base Color"].default_value = (*lin, 1.0)
    if hasattr(bsdf, "subsurface_method"):
        bsdf.subsurface_method = 'BURLEY'  # much cheaper than random walk
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    if subsurface > 0:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
        bsdf.inputs["Subsurface Scale"].default_value = 0.012
        if sss_color and "Subsurface Color" in bsdf.inputs:
            bsdf.inputs["Subsurface Color"].default_value = (*sss_color, 1.0)
    return m

SKIN   = lambda: mat("skin",   (0.95, 0.61, 0.42), 0.38, 0.55, (0.85, 0.30, 0.18))
SKIN_D = lambda: mat("skin_d", (0.80, 0.48, 0.34), 0.45, 0.4, (0.8, 0.28, 0.16))
HAIR   = lambda: mat("hair",   (0.16, 0.10, 0.07), 0.55, 0.15, (0.25, 0.12, 0.08))
SHIRT  = lambda: mat("shirt",  (0.85, 0.25, 0.16), 0.62, 0.25, (0.7, 0.2, 0.15))
PANTS  = lambda: mat("pants",  (0.13, 0.20, 0.36), 0.65, 0.15, (0.1, 0.15, 0.3))
SHOE   = lambda: mat("shoe",   (0.92, 0.92, 0.90), 0.5, 0.1)
SOLE   = lambda: mat("sole",   (0.75, 0.16, 0.12), 0.6, 0.1)
WHITE  = lambda: mat("eye_w",  (0.98, 0.98, 0.97), 0.18, 0.2)
IRIS   = lambda: mat("iris",   (0.23, 0.12, 0.06), 0.15, 0.0)
PUPIL  = lambda: mat("pupil",  (0.02, 0.02, 0.02), 0.12, 0.0)
LIPS   = lambda: mat("lips",   (0.62, 0.25, 0.20), 0.4, 0.4, (0.7, 0.2, 0.15))
MOUTH  = lambda: mat("mouth",  (0.30, 0.06, 0.07), 0.35, 0.3, (0.5, 0.1, 0.1))
TONGUE = lambda: mat("tongue", (0.78, 0.32, 0.34), 0.3, 0.5, (0.8, 0.25, 0.25))
BROW   = lambda: mat("brow",   (0.13, 0.09, 0.06), 0.6, 0.1)

# ---------------------------------------------------------------- mesh utils

def _finish(obj, material, subdiv=2, smooth=True):
    if material:
        obj.data.materials.append(material)
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    if subdiv:
        mod = obj.modifiers.new("subdiv", 'SUBSURF')
        mod.levels = subdiv
        mod.render_levels = subdiv
    return obj

def ellipsoid(name, loc, radii, material, subdiv=2, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = radii
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    _finish(o, material, subdiv)
    if parent:
        o.parent = parent
    return o

def lathe(name, profile, material, segments=40, subdiv=2, parent=None,
          loc=(0, 0, 0), cap_top=True, cap_bottom=True):
    """Revolve [(r, z), ...] around Z axis. Profile bottom -> top."""
    verts, faces = [], []
    rings = []
    for r, z in profile:
        ring = []
        for i in range(segments):
            a = 2 * math.pi * i / segments
            ring.append(len(verts))
            verts.append((r * math.cos(a), r * math.sin(a), z))
        rings.append(ring)
    for j in range(len(rings) - 1):
        for i in range(segments):
            a, b = rings[j][i], rings[j][(i + 1) % segments]
            c, d = rings[j + 1][(i + 1) % segments], rings[j + 1][i]
            faces.append((a, b, c, d))
    if cap_bottom and profile[0][0] > 0.001:
        ci = len(verts); verts.append((0, 0, profile[0][1]))
        for i in range(segments):
            faces.append((ci, rings[0][(i + 1) % segments], rings[0][i]))
    if cap_top and profile[-1][0] > 0.001:
        ci = len(verts); verts.append((0, 0, profile[-1][1]))
        for i in range(segments):
            faces.append((ci, rings[-1][i], rings[-1][(i + 1) % segments]))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location = loc
    _finish(o, material, subdiv)
    if parent:
        o.parent = parent
    return o

def tube(name, points, radius, material, sides=10, subdiv=1, parent=None,
         radii=None):
    """Tube mesh along a polyline (points: list of Vector/tuple)."""
    pts = [Vector(p) for p in points]
    verts, faces, rings = [], [], []
    for j, p in enumerate(pts):
        if j == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif j == len(pts) - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[j + 1] - pts[j - 1]).normalized()
        up = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((0, 1, 0))
        side = tang.cross(up).normalized()
        norm = side.cross(tang).normalized()
        r = radii[j] if radii else radius
        ring = []
        for i in range(sides):
            a = 2 * math.pi * i / sides
            off = side * (math.cos(a) * r) + norm * (math.sin(a) * r)
            ring.append(len(verts))
            verts.append(tuple(p + off))
        rings.append(ring)
    for j in range(len(rings) - 1):
        for i in range(sides):
            faces.append((rings[j][i], rings[j][(i + 1) % sides],
                          rings[j + 1][(i + 1) % sides], rings[j + 1][i]))
    for end, flip in ((0, True), (-1, False)):
        ci = len(verts); verts.append(tuple(pts[end]))
        for i in range(sides):
            a, b = rings[end][i], rings[end][(i + 1) % sides]
            faces.append((ci, b, a) if flip else (ci, a, b))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    _finish(o, material, subdiv)
    if parent:
        o.parent = parent
    return o

def arc_points(cx, cy, cz, width, lift, n=9, bow=0.0):
    """Smile-arc points in the XZ plane facing -Y. lift>0 = smile."""
    pts = []
    for i in range(n):
        t = i / (n - 1) * 2 - 1          # -1..1
        x = cx + t * width / 2
        z = cz + lift * (t * t) - abs(lift) * 0.35
        y = cy - bow * (1 - t * t)       # bow toward viewer (-Y)
        pts.append((x, y, z))
    return pts

def empty(name, loc, parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.empty_display_size = 0.05
    if parent:
        o.parent = parent
    return o

# ---------------------------------------------------------------- character

def build_character(prefix="char"):
    C = {}
    root = empty(f"{prefix}_root", (0, 0, 0))
    C['root'] = root

    # --- legs (hip pivots at z=0.98) ---
    for side, sx in (('L', 1), ('R', -1)):
        hip = empty(f"{prefix}_hip_{side}", (0.098 * sx, 0, 0.92), root)
        thigh = lathe(f"{prefix}_thigh_{side}",
                      [(0.001, -0.42), (0.068, -0.40), (0.082, -0.28),
                       (0.096, -0.12), (0.100, 0.02), (0.001, 0.05)],
                      PANTS(), parent=hip)
        knee = empty(f"{prefix}_knee_{side}", (0, 0, -0.42), hip)
        shin = lathe(f"{prefix}_shin_{side}",
                     [(0.001, -0.42), (0.050, -0.40), (0.058, -0.28),
                      (0.072, -0.12), (0.076, 0.0), (0.001, 0.04)],
                     PANTS(), parent=knee)
        ankle = empty(f"{prefix}_ankle_{side}", (0, 0, -0.42), knee)
        # shoe: rounded, toe toward -Y
        shoe = ellipsoid(f"{prefix}_shoe_{side}", (0, -0.045, -0.045),
                         (0.058, 0.128, 0.046), SHOE(), parent=ankle)
        sole = ellipsoid(f"{prefix}_sole_{side}", (0, -0.045, -0.078),
                         (0.061, 0.133, 0.017), SOLE(), parent=ankle)
        C[f'hip_{side}'], C[f'knee_{side}'], C[f'ankle_{side}'] = hip, knee, ankle

    # --- pelvis + torso ---
    hips = empty(f"{prefix}_hips", (0, 0, 0.92), root)
    C['hips'] = hips
    ellipsoid(f"{prefix}_pelvis", (0, 0, 0.03), (0.155, 0.115, 0.105),
              PANTS(), parent=hips)
    torso_p = empty(f"{prefix}_torso_p", (0, 0, 0.06), hips)
    C['torso'] = torso_p
    torso = lathe(f"{prefix}_torso",
                  [(0.001, -0.10), (0.142, -0.08), (0.146, 0.0), (0.140, 0.08), (0.144, 0.20),
                   (0.156, 0.34), (0.160, 0.44), (0.135, 0.53), (0.070, 0.57),
                   (0.001, 0.58)],
                  SHIRT(), parent=torso_p)
    torso.scale = (1.0, 0.78, 1.0)   # elliptical cross-section
    # shirt collar
    collar = lathe(f"{prefix}_collar",
                   [(0.058, 0.55), (0.068, 0.568), (0.062, 0.592)],
                   SHIRT(), parent=torso_p)

    # --- arms (shoulder pivots) ---
    for side, sx in (('L', 1), ('R', -1)):
        sh = empty(f"{prefix}_shoulder_{side}", (0.160 * sx, 0, 0.495), torso_p)
        ellipsoid(f"{prefix}_shcap_{side}", (0.01 * sx, 0, 0.01),
                  (0.058, 0.060, 0.062), SHIRT(), parent=sh)
        upper = lathe(f"{prefix}_upper_{side}",
                      [(0.001, -0.30), (0.048, -0.28), (0.055, -0.16),
                       (0.062, -0.04), (0.001, 0.0)],
                      SHIRT(), parent=sh)
        el = empty(f"{prefix}_elbow_{side}", (0, 0, -0.30), sh)
        ellipsoid(f"{prefix}_elcap_{side}", (0, 0, 0), (0.05, 0.05, 0.05),
                  SKIN(), parent=el)
        lathe(f"{prefix}_cuff_{side}",
              [(0.052, 0.045), (0.058, 0.02), (0.056, -0.015), (0.048, -0.03)],
              SHIRT(), parent=el)
        fore = lathe(f"{prefix}_fore_{side}",
                     [(0.001, -0.27), (0.038, -0.25), (0.046, -0.14),
                      (0.052, -0.03), (0.001, 0.0)],
                     SKIN(), parent=el)
        wr = empty(f"{prefix}_wrist_{side}", (0, 0, -0.27), el)
        hand = build_hand(prefix, side, sx, wr)
        C[f'shoulder_{side}'], C[f'elbow_{side}'], C[f'wrist_{side}'] = sh, el, wr
        C[f'fingers_{side}'] = hand

    # --- neck + head ---
    neck_p = empty(f"{prefix}_neck_p", (0, 0, 0.54), torso_p)
    C['neck'] = neck_p
    lathe(f"{prefix}_neck", [(0.001, -0.04), (0.052, -0.02), (0.050, 0.06),
                             (0.001, 0.09)], SKIN(), parent=neck_p)
    head_p = empty(f"{prefix}_head_p", (0, 0, 0.07), neck_p)
    C['head'] = head_p
    build_head(prefix, head_p, C)
    return C

def build_hand(prefix, side, sx, wrist):
    """Palm + 4 finger capsules + thumb, fingers curl around X."""
    palm = ellipsoid(f"{prefix}_palm_{side}", (0, 0, -0.045),
                     (0.042, 0.020, 0.052), SKIN(), parent=wrist)
    fingers = []
    for i, fx in enumerate((-0.030, -0.010, 0.010, 0.030)):
        fp = empty(f"{prefix}_finger_{side}_{i}", (fx, 0, -0.092), wrist)
        ln = 0.062 - abs(i - 1.5) * 0.007
        lathe(f"{prefix}_fmesh_{side}_{i}",
              [(0.001, -ln), (0.0095, -ln + 0.012), (0.0105, -0.02),
               (0.001, 0.004)], SKIN(), segments=16, parent=fp)
        fingers.append(fp)
    thumb_p = empty(f"{prefix}_thumb_{side}", (-0.040 * sx, -0.008, -0.045), wrist)
    thumb_p.rotation_euler = (0, math.radians(38 * sx), 0)
    lathe(f"{prefix}_thumbmesh_{side}",
          [(0.001, -0.055), (0.011, -0.045), (0.0125, -0.015), (0.001, 0.004)],
          SKIN(), segments=16, parent=thumb_p)
    fingers.append(thumb_p)
    return fingers

def build_head(prefix, head_p, C):
    # skull: sphere deformed — jaw taper, cheek fullness, slight brow
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=36,
                                         location=(0, 0.005, 0.145))
    skull = bpy.context.object
    skull.name = f"{prefix}_skull"
    skull.scale = (0.140, 0.143, 0.168)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for v in skull.data.vertices:
        x, y, z = v.co
        t = z / 0.168                      # -1 bottom .. 1 top, local coords
        if t < -0.15:                      # jaw/chin taper
            k = 1.0 - 0.26 * ((-t - 0.15) / 0.85) ** 1.4
            v.co.x *= k
            v.co.y = y * (1.0 - 0.18 * ((-t - 0.15) / 0.85)) + 0.012 * (-t)
        if -0.55 < t < 0.05 and y < 0:     # cheek/face plane fullness
            v.co.y *= 1.06
    skull.data.update()
    _finish(skull, SKIN(), 2)
    skull.parent = head_p
    C['skull'] = skull

    # ears
    for side, sx in (('L', 1), ('R', -1)):
        ear = ellipsoid(f"{prefix}_ear_{side}", (0.135 * sx, 0.014, 0.140),
                        (0.018, 0.030, 0.042), SKIN(), parent=head_p)
        ellipsoid(f"{prefix}_earin_{side}", (0.148 * sx, 0.012, 0.140),
                  (0.009, 0.018, 0.025), SKIN_D(), parent=head_p)

    # nose: soft wedge — stretched sphere + tip
    nose = ellipsoid(f"{prefix}_nose", (0, -0.137, 0.116),
                     (0.021, 0.030, 0.038), SKIN(), parent=head_p)
    nose.rotation_euler = (math.radians(18), 0, 0)
    ellipsoid(f"{prefix}_nosetip", (0, -0.152, 0.099),
              (0.023, 0.020, 0.020), SKIN(), parent=head_p)

    # eyes
    C['eyes'] = {}
    for side, sx in (('L', 1), ('R', -1)):
        eye_p = empty(f"{prefix}_eye_{side}", (0.055 * sx, -0.122, 0.180), head_p)
        ellipsoid(f"{prefix}_eyeball_{side}", (0, 0, 0), (0.0275, 0.022, 0.030),
                  WHITE(), parent=eye_p)
        iris_p = empty(f"{prefix}_iris_p_{side}", (0, -0.014, 0), eye_p)
        ellipsoid(f"{prefix}_iris_{side}", (0, -0.004, 0), (0.0115, 0.007, 0.0115),
                  IRIS(), parent=iris_p)
        ellipsoid(f"{prefix}_pupil_{side}", (0, -0.0095, 0), (0.0058, 0.004, 0.0058),
                  PUPIL(), parent=iris_p)
        hl = ellipsoid(f"{prefix}_hl_{side}", (0.004, -0.013, 0.005),
                       (0.0028, 0.002, 0.0028), WHITE(), subdiv=1, parent=iris_p)
        # eyelid: skin shell over top of eye, rotates down to close
        lid_p = empty(f"{prefix}_lid_p_{side}", (0, 0.002, 0.004), eye_p)
        lid = ellipsoid(f"{prefix}_lid_{side}", (0, -0.002, 0.010),
                        (0.0265, 0.022, 0.028), SKIN(), parent=lid_p)
        lid.scale = (1.0, 1.0, 0.62)
        C['eyes'][side] = {'pivot': eye_p, 'iris': iris_p, 'lid': lid_p}

    # brows: arcs above eyes
    C['brows'] = {}
    for side, sx in (('L', 1), ('R', -1)):
        brow_p = empty(f"{prefix}_brow_p_{side}", (0.056 * sx, -0.130, 0.230), head_p)
        pts = arc_points(0, 0, 0, 0.062, 0.010, n=9, bow=0.010)
        tube(f"{prefix}_brow_{side}", pts, 0.0095, BROW(), sides=8,
             parent=brow_p, radii=[0.005 + 0.0055 * math.sin(math.pi * i / 8)
                                   for i in range(9)])
        C['brows'][side] = brow_p

    # mouth: tube arc with shape keys + inner cavity + tongue
    mouth_p = empty(f"{prefix}_mouth_p", (0, -0.124, 0.060), head_p)
    C['mouth_p'] = mouth_p
    base_pts = arc_points(0, 0, 0, 0.072, 0.016, n=11, bow=0.012)
    mouth = tube(f"{prefix}_mouth", base_pts, 0.0085, LIPS(), sides=10,
                 parent=mouth_p,
                 radii=[0.004 + 0.0055 * math.sin(math.pi * i / 10) ** 0.7
                        for i in range(11)])
    C['mouth'] = mouth
    # shape keys: regenerate tube verts for each expression arc
    def mouth_verts(pts, radii):
        tmp = tube("_tmp_mouth", pts, 0.0085, None, sides=10, subdiv=0,
                   radii=radii)
        vs = [tuple(v.co) for v in tmp.data.vertices]
        bpy.data.objects.remove(tmp, do_unlink=True)
        return vs
    r_base = [0.004 + 0.0055 * math.sin(math.pi * i / 10) ** 0.7 for i in range(11)]
    mouth.shape_key_add(name="Basis")
    expr_arcs = {
        'smile_big': (arc_points(0, 0.002, -0.004, 0.088, 0.030, n=11, bow=0.014),
                      [r * 1.05 for r in r_base]),
        'frown':     (arc_points(0, 0.002, 0.006, 0.062, -0.020, n=11, bow=0.010),
                      r_base),
        'flat':      (arc_points(0, 0.001, 0.0, 0.058, 0.002, n=11, bow=0.010),
                      [r * 0.85 for r in r_base]),
        'open':      (arc_points(0, 0.004, -0.030, 0.052, 0.052, n=11, bow=0.006),
                      [r * 0.9 for r in r_base]),
        'ooh':       (arc_points(0, -0.004, -0.012, 0.030, 0.030, n=11, bow=0.004),
                      [r * 1.15 for r in r_base]),
    }
    for name, (pts, radii) in expr_arcs.items():
        sk = mouth.shape_key_add(name=name)
        for i, co in enumerate(mouth_verts(pts, radii)):
            sk.data[i].co = co
    # inner mouth cavity + tongue (scale in for open/shocked/talk)
    cavity = ellipsoid(f"{prefix}_cavity", (0, 0.012, -0.016),
                       (0.030, 0.020, 0.034), MOUTH(), parent=mouth_p)
    cavity.scale = (0.01, 0.01, 0.01)
    tongue = ellipsoid(f"{prefix}_tongue", (0, 0.006, -0.034),
                       (0.022, 0.016, 0.012), TONGUE(), parent=mouth_p)
    tongue.scale = (0.01, 0.01, 0.01)
    teeth = ellipsoid(f"{prefix}_teeth", (0, 0.002, 0.004),
                      (0.028, 0.014, 0.010), WHITE(), parent=mouth_p)
    teeth.scale = (0.01, 0.01, 0.01)
    C['cavity'], C['tongue'], C['teeth'] = cavity, tongue, teeth

    # hair: cap (sphere section, wavy hairline) + front swoop
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=36,
                                         location=(0, 0.014, 0.158))
    hair = bpy.context.object
    hair.name = f"{prefix}_hair"
    hair.scale = (0.147, 0.150, 0.174)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(hair.data)
    kill = []
    for v in bm.verts:
        x, y, z = v.co
        # hairline: higher at front (-Y), lower at back/sides, wavy edge
        front = max(0.0, -y / 0.150)
        wave = 0.010 * math.sin(math.atan2(y, x) * 5 + 1.2)
        line = 0.005 + 0.062 * front ** 1.5 + wave - 0.055 * max(0.0, y / 0.150)
        if z < line:
            kill.append(v)
    bmesh.ops.delete(bm, geom=kill, context='VERTS')
    bm.to_mesh(hair.data)
    bm.free()
    sol = hair.modifiers.new("solid", 'SOLIDIFY')
    sol.thickness = 0.012
    sol.offset = 0.0
    _finish(hair, HAIR(), 2)
    hair.parent = head_p
    # swoop quiff
    swoop = ellipsoid(f"{prefix}_swoop", (0.020, -0.097, 0.300),
                      (0.085, 0.055, 0.040), HAIR(), parent=head_p)
    swoop.rotation_euler = (math.radians(-14), 0, math.radians(-10))
    C['hair'] = hair

# ---------------------------------------------------------------- posing

def _key(obj, frame, loc=True, rot=True, scale=False):
    if loc:
        obj.keyframe_insert("location", frame=frame)
    if rot:
        obj.keyframe_insert("rotation_euler", frame=frame)
    if scale:
        obj.keyframe_insert("scale", frame=frame)

def pose(C, frame, root_loc=(0, 0, 0), root_rot=(0, 0, 0), hips_rot=(0, 0, 0),
         torso_rot=(0, 0, 0), head_rot=(0, 0, 0),
         shoulder_L=(0, 0, 6), elbow_L=(-8, 0, 0), wrist_L=(0, 0, 0),
         shoulder_R=(0, 0, -6), elbow_R=(-8, 0, 0), wrist_R=(0, 0, 0),
         hip_L=(0, 0, 2), knee_L=(2, 0, 0), ankle_L=(0, 0, 0),
         hip_R=(0, 0, -2), knee_R=(2, 0, 0), ankle_R=(0, 0, 0),
         fingers_L=0.15, fingers_R=0.15, hips_loc=(0, 0, 0.92)):
    """All rotations in degrees. X+ = limb swings backward (+Y);
    X- = forward toward camera. Z spreads limbs sideways."""
    D = math.radians
    C['root'].location = root_loc
    C['root'].rotation_euler = tuple(D(a) for a in root_rot)
    _key(C['root'], frame)
    C['hips'].location = hips_loc
    C['hips'].rotation_euler = tuple(D(a) for a in hips_rot)
    _key(C['hips'], frame)
    for name, rot in (('torso', torso_rot), ('head', head_rot),
                      ('shoulder_L', shoulder_L), ('elbow_L', elbow_L),
                      ('wrist_L', wrist_L), ('shoulder_R', shoulder_R),
                      ('elbow_R', elbow_R), ('wrist_R', wrist_R),
                      ('hip_L', hip_L), ('knee_L', knee_L), ('ankle_L', ankle_L),
                      ('hip_R', hip_R), ('knee_R', knee_R), ('ankle_R', ankle_R)):
        C[name].rotation_euler = tuple(D(a) for a in rot)
        _key(C[name], frame, loc=False)
    for side, curl in (('L', fingers_L), ('R', fingers_R)):
        for fp in C[f'fingers_{side}'][:4]:
            fp.rotation_euler = (D(-95 * curl), 0, 0)
            _key(fp, frame, loc=False)

EXPRESSIONS = {
    # brow_dz, brow_tilt(inner down +), lid_close(0 open..1 shut), mouth sk,
    # cavity scale, gaze (x, z)
    'calm':     dict(brow_dz=0.0,    brow_tilt=0,   lid=0.12, mouth={},
                     cavity=0.0, gaze=(0, 0)),
    'smile':    dict(brow_dz=0.004,  brow_tilt=-4,  lid=0.22,
                     mouth={'smile_big': 0.85}, cavity=0.0, gaze=(0, 0)),
    'curious':  dict(brow_dz=0.010,  brow_tilt=-9,  lid=0.0,
                     mouth={'ooh': 0.55}, cavity=0.25, gaze=(0, 0.004)),
    'shocked':  dict(brow_dz=0.020,  brow_tilt=-14, lid=-0.25,
                     mouth={'open': 1.0}, cavity=1.0, gaze=(0, 0.002)),
    'worried':  dict(brow_dz=0.008,  brow_tilt=16,  lid=0.18,
                     mouth={'frown': 0.8}, cavity=0.0, gaze=(0, -0.004)),
    'strained': dict(brow_dz=-0.006, brow_tilt=20,  lid=0.55,
                     mouth={'flat': 0.9}, cavity=0.0, gaze=(0, -0.002)),
    'sleepy':   dict(brow_dz=-0.002, brow_tilt=2,   lid=0.85,
                     mouth={'flat': 0.4}, cavity=0.0, gaze=(0, -0.006)),
}

def expression(C, name, frame, gaze=None, mouth_override=None, cavity=None):
    e = EXPRESSIONS[name]
    D = math.radians
    for side, sx in (('L', 1), ('R', -1)):
        brow = C['brows'][side]
        brow.location = (0.056 * sx, -0.130, 0.230 + e['brow_dz'])
        brow.rotation_euler = (0, 0, D(-e['brow_tilt'] * sx))
        _key(brow, frame)
        lid = C['eyes'][side]['lid']
        lid.rotation_euler = (D(-52 * e['lid']), 0, 0)
        _key(lid, frame, loc=False)
        gx, gz = gaze if gaze else e['gaze']
        iris = C['eyes'][side]['iris']
        iris.location = (gx, -0.014, gz)
        _key(iris, frame, rot=False)
    mouth = C['mouth']
    vals = mouth_override if mouth_override is not None else e['mouth']
    for kb in mouth.data.shape_keys.key_blocks[1:]:
        kb.value = vals.get(kb.name, 0.0)
        kb.keyframe_insert("value", frame=frame)
    cav = cavity if cavity is not None else e['cavity']
    s = max(cav, 0.01)
    for part in ('cavity', 'tongue', 'teeth'):
        C[part].scale = (s, s, s)
        _key(C[part], frame, loc=False, rot=False, scale=True)

def blink(C, frame, dur=5):
    """Insert a blink: lids shut at frame, open dur frames later.
    Call AFTER expression keys around it; uses current lid pose as open."""
    D = math.radians
    for side in ('L', 'R'):
        lid = C['eyes'][side]['lid']
        cur = lid.rotation_euler.x
        lid.keyframe_insert("rotation_euler", frame=frame - dur)
        lid.rotation_euler = (D(-52), 0, 0)
        lid.keyframe_insert("rotation_euler", frame=frame)
        lid.rotation_euler = (cur, 0, 0)
        lid.keyframe_insert("rotation_euler", frame=frame + dur)
