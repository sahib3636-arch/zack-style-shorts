"""
What if you could jump like a flea? — REAL-SCALE rebuild.

Standing rules applied:
1. Real scale always: flea is 2mm, hero 1.75m, building 60 storeys
   (~180m). The camera moves to the subject — macro for the flea,
   travelling up the tower for the hero. Nothing is enlarged/shrunk.
2. Hero only when the scene needs him: flea scenes show only the
   flea (beside a true-scale coin + grass blades); hero enters at
   the "But if you..." turn.
3. Zoom in/out as storytelling: punch-in on the flea, zoom-out
   reveal of flea-vs-coin, push-in on hero's face, zoom-out apex
   reveal over the roof, pull-back splat reveal.
4. Scene changes per beat, cut on words: flea macro -> hero crouch
   -> building leap -> flea bounce cutaway -> landing.

800 frames @30fps = 26.7s. Beats from measured VO word timings
(frame = round(word_start/1.16*30)+1).
"""
import bpy
import sys
import os
import math
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from world import clear_scene, backdrop, studio_lights, camera, render_settings
from helpers import mat, ellipsoid, tube, empty
from character import (build_hero, expression2, pose_bones, root_key,
                       head_squash, RELAXED, TUFT_STATES)
from props import rounded_box, cylinder, cone, key_loc, key_rot, key_scale

FPS = 30
TOTAL_FRAMES = 800
END = TOTAL_FRAMES
FLEA_S = 0.0021          # flea geometry ~0.95m long -> 2.0mm real size
BLDG_H = 180.0           # sixty storeys x 3m

def cam_key(cam, tgt, frame, loc, target, lens=None):
    cam.location = loc
    cam.keyframe_insert("location", frame=frame)
    tgt.location = target
    tgt.keyframe_insert("location", frame=frame)
    if lens:
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=frame)

def emissive(name, color, strength=1.6):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    lin = tuple(c ** 2.2 for c in color)
    bsdf.inputs["Base Color"].default_value = (*lin, 1.0)
    bsdf.inputs["Emission Color"].default_value = (*lin, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    bsdf.inputs["Roughness"].default_value = 0.5
    return m

BROWN = lambda: mat("flea", (0.42, 0.24, 0.12), 0.55, 0.12)
BROWN_D = lambda: mat("flea_d", (0.28, 0.15, 0.07), 0.6, 0.1)
BLACK = lambda: mat("black", (0.05, 0.04, 0.04), 0.35, 0.1)
GREEN = lambda: mat("grass", (0.35, 0.72, 0.32), 0.9, 0.02)
GREEN_D = lambda: mat("grass_d", (0.20, 0.55, 0.20), 0.85, 0.02)
WHITE = lambda: mat("cloud", (0.99, 0.99, 1.0), 0.95, 0.05)
CREAM = lambda: mat("bldg", (0.96, 0.82, 0.62), 0.7, 0.05)
ROOF = lambda: mat("roof", (0.85, 0.32, 0.22), 0.6, 0.08)
MELON = lambda: mat("melon", (0.16, 0.55, 0.22), 0.45, 0.15)
MELON_IN = lambda: mat("melon_in", (0.94, 0.25, 0.30), 0.5, 0.2)
DUST = lambda: mat("dust", (0.78, 0.72, 0.58), 0.95, 0.0)
COIN = lambda: mat("coin", (0.85, 0.68, 0.25), 0.32, 0.0)

# ------------------------------------------------------------------ build

def build_flea(loc):
    """Flea geometry authored ~0.95m long, scaled to a real 2mm."""
    g = empty("flea", loc)
    ellipsoid("flea_abd", (0.18, 0, 0.44), (0.28, 0.19, 0.23),
              BROWN(), parent=g)
    ellipsoid("flea_abd2", (0.30, 0, 0.42), (0.17, 0.14, 0.16),
              BROWN_D(), parent=g)
    ellipsoid("flea_thorax", (-0.08, 0, 0.44), (0.15, 0.13, 0.16),
              BROWN(), parent=g)
    ellipsoid("flea_head", (-0.26, 0, 0.42), (0.11, 0.10, 0.11),
              BROWN_D(), parent=g)
    for s in (-1, 1):
        ellipsoid(f"flea_eye{s}", (-0.33, 0.055 * s, 0.48),
                  (0.035, 0.035, 0.04), BLACK(), parent=g)
        tube(f"flea_ant{s}", [(-0.32, 0.04 * s, 0.52),
                              (-0.37, 0.06 * s, 0.57),
                              (-0.40, 0.07 * s, 0.59)],
             0.012, BROWN_D(), parent=g)
        tube(f"flea_legf{s}", [(-0.16, 0.08 * s, 0.36),
                               (-0.26, 0.20 * s, 0.18),
                               (-0.30, 0.24 * s, 0.01)],
             0.022, BROWN_D(), parent=g)
        tube(f"flea_legm{s}", [(-0.02, 0.10 * s, 0.34),
                               (-0.02, 0.26 * s, 0.16),
                               (0.02, 0.30 * s, 0.01)],
             0.024, BROWN_D(), parent=g)
        tube(f"flea_legh{s}", [(0.14, 0.10 * s, 0.40),
                               (0.34, 0.24 * s, 0.30),
                               (0.20, 0.30 * s, 0.10),
                               (0.30, 0.32 * s, 0.01)],
             0.04, BROWN(), parent=g)
    g.scale = (FLEA_S, FLEA_S, FLEA_S)
    return g

def build_coin(loc):
    """Real coin: 25mm across, 2mm thick — the flea's scale reference."""
    g = empty("coin", loc)
    cylinder("coin_body", (0, 0, 0.001), 0.0125, 0.002, COIN(),
             parent=g, vertices=40)
    cylinder("coin_face", (0, 0, 0.0021), 0.0105, 0.0004,
             mat("coin_face", (0.92, 0.76, 0.34), 0.28, 0.0),
             parent=g, vertices=40)
    return g

def build_grass_blades():
    """Real grass blades: ~4mm wide, 25-45mm tall, around the flea set."""
    blades = []
    spots = [(-0.012, 0.016, 0.040, 14), (-0.020, -0.014, 0.030, -20),
             (0.030, 0.020, 0.045, 10), (0.042, -0.016, 0.028, -14),
             (-0.006, 0.028, 0.036, 22), (0.055, 0.018, 0.038, 16),
             (0.150, 0.018, 0.042, -12), (0.185, -0.018, 0.032, 18),
             (0.215, 0.016, 0.046, 8), (0.100, -0.020, 0.030, -18)]
    for i, (x, y, h, lean) in enumerate(spots):
        b = cone(f"blade{i}", (x, y, h / 2), 0.0022, 0.0002, h,
                 GREEN_D() if i % 2 else GREEN(),
                 rot=(math.radians(lean), 0, 0))
        blades.append(b)
    return blades

def build_building(loc):
    """Sixty storeys at true scale: 180m tall, 28m square, 3m floors."""
    g = empty("building", loc)
    rounded_box("tower", (0, 0, BLDG_H / 2), (28, 28, BLDG_H), CREAM(),
                bevel=0.4, parent=g)
    rounded_box("roof", (0, 0, BLDG_H + 0.8), (30, 30, 1.6), ROOF(),
                bevel=0.3, parent=g)
    win = emissive("window", (0.55, 0.80, 0.98), 0.55)
    for r in range(60):
        for c in range(6):
            rounded_box(f"win{r}_{c}",
                        (-10.5 + c * 4.2, -14.1, 2.2 + r * 3.0),
                        (2.2, 0.25, 1.7), win, bevel=0.06, parent=g)
    rounded_box("door", (0, -14.1, 1.6), (3.2, 0.3, 3.2), BROWN_D(),
                bevel=0.1, parent=g)
    return g

def build_cloud(loc, s=1.0):
    g = empty("cloud", loc)
    for i, (x, z, r) in enumerate([(-0.55, 0, 0.34), (-0.15, 0.14, 0.46),
                                   (0.3, 0.08, 0.4), (0.65, -0.02, 0.3),
                                   (0.05, -0.1, 0.38)]):
        ellipsoid(f"cloud_p{i}", (x * s, 0, z * s), (r * s, r * 0.62 * s,
                  r * 0.72 * s), WHITE(), parent=g)
    return g

def sun_light():
    ld = bpy.data.lights.new("sun", 'SUN')
    ld.energy = 3.2
    ld.angle = math.radians(2.5)
    ld.color = (1.0, 0.97, 0.92)
    o = bpy.data.objects.new("sun", ld)
    bpy.context.collection.objects.link(o)
    o.rotation_euler = (math.radians(48), math.radians(12),
                        math.radians(-38))
    return o

def build():
    clear_scene()
    backdrop(radius=200.0, height=340.0, far=130.0)
    studio_lights()
    sun_light()
    cam, tgt = camera(loc=(0.002, -0.005, 0.002),
                      target=(0, 0, 0.0008), lens=55)
    cam.data.clip_start = 0.0004
    cam.data.clip_end = 2500.0
    cam.data.dof.use_dof = False
    C = build_hero()
    P = {}
    P['ground'] = cylinder("ground", (0, 40, -0.02), 270.0, 0.04,
                           GREEN(), vertices=64)
    P['flea'] = build_flea((0, 0, 0))
    P['coin'] = build_coin((0.017, 0.006, 0))
    P['blades'] = build_grass_blades()
    P['building'] = build_building((14, 15, 0))
    P['clouds'] = [build_cloud((-38, 55, 120), 34),
                   build_cloud((52, 70, 158), 42),
                   build_cloud((-24, 80, 196), 30),
                   build_cloud((70, 45, 96), 26)]
    P['melon'] = ellipsoid("melon", (-0.85, -0.3, 30), (0.23, 0.23, 0.29),
                           MELON())
    P['melon_splat'] = cylinder("melon_splat", (-0.85, -0.3, 0.015), 0.34,
                                0.03, MELON_IN(), vertices=28)
    P['dust'] = [ellipsoid(f"dust{i}", (0, 0, 0.1), (0.065, 0.055, 0.05),
                           DUST()) for i in range(10)]
    return cam, tgt, C, P

# ------------------------------------------------------------- anim helpers

def P_(C, frame, loc, rot=(0, 0, 0), **bones):
    merged = dict(RELAXED)
    merged.update(bones)
    pose_bones(C, frame, merged)
    root_key(C, frame, loc, rot)

def cowlick(C, frame, droop=None, spike=None):
    if C.get('tuft') is None:
        return
    kb = C['tuft'].data.shape_keys.key_blocks
    if droop is not None:
        kb['droop'].value = droop
        kb['droop'].keyframe_insert("value", frame=frame)
    if spike is not None:
        kb['spike'].value = spike
        kb['spike'].keyframe_insert("value", frame=frame)

def expr_lag(C, name, frame):
    expression2(C, name, frame)
    if C.get('tuft') is not None:
        droop, spike = TUFT_STATES[name]
        cowlick(C, frame + 3, droop * 1.18, min(spike * 1.22, 1.25))
        cowlick(C, frame + 9, droop, spike)

def blink(C, frames):
    kb = C['body'].data.shape_keys.key_blocks
    for f in frames:
        for unit in ('eye-left-closure', 'eye-right-closure'):
            if unit in kb:
                for ff, v in ((f - 3, 0.0), (f, 1.0), (f + 3, 0.0)):
                    kb[unit].value = v
                    kb[unit].keyframe_insert("value", frame=ff)

def breathe(C, f0, f1, phase=0.0):
    rig = C['rig']
    f = f0
    while f <= f1:
        t = (f - f0) / 30.0
        br = math.sin(t * 2 * math.pi / 2.4 + phase)
        if 'spine01' in rig.pose.bones:
            pb = rig.pose.bones['spine01']
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = (math.radians(1.7 * br), 0,
                                 math.radians(1.1 * math.sin(t * 1.2 + phase)))
            pb.keyframe_insert("rotation_euler", frame=f)
        f += 6

ARMS_UP = {'upperarm01.R': (158, 0, 26), 'lowerarm01.R': (-16, 0, 0),
           'upperarm01.L': (158, 0, -26), 'lowerarm01.L': (-16, 0, 0)}
CROUCH = {'upperleg01.L': (-78, 0, -15), 'upperleg01.R': (-78, 0, 15),
          'lowerleg01.L': (102, 0, 0), 'lowerleg01.R': (102, 0, 0),
          'foot.L': (-24, 0, 0), 'foot.R': (-24, 0, 0),
          'spine03': (34, 0, 0),
          'upperarm01.L': (-46, 0, -24), 'upperarm01.R': (-46, 0, 24),
          'lowerarm01.L': (-18, 0, 0), 'lowerarm01.R': (-18, 0, 0)}

# ---------------------------------------------------------------- animate

# Jump paths shared by flea and camera so tracking never drifts:
# (f0, f1, x0, x1, apex_z, facing_deg)
JUMPS = [(164, 246, 0.0, 0.200, 0.085, 180),
         (300, 348, 0.210, 0.004, 0.075, 0),
         (640, 672, 0.000, -0.058, 0.058, 0)]

def jump_pos(jump, f):
    f0, f1, x0, x1, apex, _ = jump
    t = (f - f0) / (f1 - f0)
    return (x0 + (x1 - x0) * t, 0, 4 * apex * t * (1 - t)), t

def animate_flea(P):
    """Flea at real 2mm. Jump = 0.20m (100x body), apex ~0.085m."""
    flea = P['flea']
    # (frame, loc, rot_deg, squash) — head is -x in geometry, so
    # rot_z 180 faces +x (jump direction), 0 faces -x.
    keys = [
        (1,   (0, 0, 0),              (0, 0, 168),   (1, 1, 1)),
        (26,  (0, 0, 0.00006),        (0, -4, 162),  (1, 1, 0.96)),
        (52,  (0, 0, 0),              (0, 3, 174),   (1, 1, 1)),
        (78,  (0, 0, 0.00005),        (0, -3, 166),  (1, 1, 0.97)),
        (110, (0, 0, 0),              (0, 2, 172),   (1, 1, 1)),
        (149, (0, 0, 0.00004),        (0, -2, 176),  (1, 1, 0.98)),
        (158, (0, 0, -0.0002),        (0, 8, 180),   (1.10, 1.10, 0.72)),
        (258, (0.206, 0, 0.014),      (0, -10, 186), (0.96, 0.96, 1.10)),
        (270, (0.210, 0, 0),          (0, 2, 190),   (1.08, 1.08, 0.84)),
        (284, (0.210, 0, 0.00004),    (0, -3, 196),  (1, 1, 0.97)),
        (294, (0.210, 0, -0.0002),    (0, -8, 180),  (1.10, 1.10, 0.72)),
        (360, (0.002, 0, 0.010),      (0, 8, -8),    (0.97, 0.97, 1.08)),
        (372, (0.001, 0, 0),          (0, 0, -12),   (1.06, 1.06, 0.88)),
        (618, (0.001, 0, 0.00004),    (0, -2, -16),  (1, 1, 0.98)),
        (632, (0.001, 0, -0.0002),    (0, -8, -10),  (1.10, 1.10, 0.72)),
        (684, (-0.062, 0, 0.016),     (0, 10, 8),    (0.97, 0.97, 1.08)),
        (696, (-0.064, 0, 0),         (0, 0, 12),    (1.05, 1.05, 0.90)),
        (700, (-0.064, 0, 0.00004),   (0, -2, 14),   (1, 1, 0.98)),
        (800, (-0.064, 0, 0),         (0, 0, 14),    (1, 1, 1)),
    ]
    for f, loc, rot, sq in keys:
        key_loc(flea, f, loc)
        key_rot(flea, f, rot)
        key_scale(flea, f, (FLEA_S * sq[0], FLEA_S * sq[1],
                            FLEA_S * sq[2]))
    for jump in JUMPS:
        f0, f1, x0, x1, apex, facing = jump
        for f in sorted(set(range(f0, f1 + 1, 6)) | {f1}):
            loc, t = jump_pos(jump, f)
            pitch = 32 * (1 - 2 * t)
            key_loc(flea, f, loc)
            key_rot(flea, f, (0, pitch if facing else -pitch, facing))
            sq = (0.90, 0.90, 1.22) if t == 0 else \
                 (1.16, 1.16, 0.68) if t == 1 else (1, 1, 1)
            key_scale(flea, f, (FLEA_S * sq[0], FLEA_S * sq[1],
                                FLEA_S * sq[2]))
    for i, b in enumerate(P['blades']):
        x, y, z = b.location
        key_rot(b, 1, (math.degrees(b.rotation_euler.x), 0, 0))
        key_rot(b, 400, (math.degrees(b.rotation_euler.x)
                         + (3 if i % 2 else -3), 0, 0))
        key_rot(b, 800, (math.degrees(b.rotation_euler.x), 0, 0))

def animate_hero(C, P):
    melon = P['melon']
    # Hero parked far off-set during flea scenes (not in frame, ever);
    # the f347 cut brings him in.
    P_(C, 1, (-30, 0, 0), (0, 0, 0))
    P_(C, 346, (-30, 0, 0), (0, 0, 0))
    # --- Scene 2: hero enters at the "But" turn (f347), crouches.
    expr_lag(C, 'curious', 347)
    P_(C, 347, (0, 0, 0), (0, 0, 4),
       **{'upperarm01.R': (46, 0, 20), 'lowerarm01.R': (-30, 0, 0),
          'head': (6, -12, 0), 'spine03': (4, -4, 0)})
    P_(C, 366, (0, 0, -0.04), (0, 0, 2),
       **{'upperleg01.L': (-18, 0, 4), 'upperleg01.R': (-18, 0, -4),
          'lowerleg01.L': (24, 0, 0), 'lowerleg01.R': (24, 0, 0),
          'spine03': (18, 0, 0), 'head': (-6, 0, 0),
          'upperarm01.L': (-30, 0, -28), 'upperarm01.R': (-30, 0, 28)})
    expr_lag(C, 'strained', 384)
    P_(C, 384, (0, 0, -0.30), (0, 0, 0), **{**CROUCH, 'head': (-14, 0, 0)})
    for i, f in enumerate(range(392, 435, 6)):
        j = 0.012 if i % 2 else -0.012
        P_(C, f, (j, 0, -0.44 + abs(j)), (0, 0, j * 160),
           **{**CROUCH, 'head': (-16, j * 300, 0),
              'spine03': (38, 0, j * 220)})
    # --- Scene 3: launch (f435 "you'd fly"), up past the tower.
    expr_lag(C, 'shocked', 436)
    head_squash(C, 436, 0.9, 1.16)
    head_squash(C, 458, 1.0, 1.0)
    P_(C, 442, (0.4, 0, 3.2), (-6, 0, 0),
       **{**ARMS_UP, 'upperleg01.L': (14, 0, 4), 'upperleg01.R': (10, 0, -4),
          'lowerleg01.L': (18, 0, 0), 'lowerleg01.R': (26, 0, 0),
          'head': (-12, 0, 0), 'spine03': (-8, 0, 0)})
    P_(C, 462, (2.2, -0.4, 26), (-4, 0, 2),
       **{**ARMS_UP, 'upperleg01.L': (8, 0, 5), 'upperleg01.R': (16, 0, -5),
          'lowerleg01.L': (30, 0, 0), 'lowerleg01.R': (16, 0, 0),
          'head': (-6, -14, 0)})
    P_(C, 486, (5.5, -0.8, 74), (-2, 0, -2),
       **{'upperarm01.L': (132, 0, -52), 'upperarm01.R': (132, 0, 52),
          'lowerarm01.L': (-28, 0, 0), 'lowerarm01.R': (-28, 0, 0),
          'upperleg01.L': (-12, 0, 7), 'upperleg01.R': (18, 0, -7),
          'lowerleg01.L': (36, 0, 0), 'lowerleg01.R': (22, 0, 0),
          'head': (4, -20, 0)})
    expr_lag(C, 'smile', 508)
    P_(C, 512, (9.5, -1.2, 128), (0, 0, 3),
       **{'upperarm01.L': (96, 0, -66), 'upperarm01.R': (96, 0, 66),
          'lowerarm01.L': (-34, 0, 0), 'lowerarm01.R': (-34, 0, 0),
          'upperleg01.L': (-20, 0, 8), 'upperleg01.R': (14, 0, -8),
          'lowerleg01.L': (44, 0, 0), 'lowerleg01.R': (28, 0, 0),
          'head': (10, -16, -4), 'spine03': (6, -6, 0)})
    P_(C, 540, (13.0, -1.6, 168), (0, 0, -3),
       **{'upperarm01.L': (70, 0, -74), 'upperarm01.R': (70, 0, 74),
          'lowerarm01.L': (-22, 0, 0), 'lowerarm01.R': (-22, 0, 0),
          'upperleg01.L': (-26, 0, 9), 'upperleg01.R': (8, 0, -9),
          'lowerleg01.L': (52, 0, 0), 'lowerleg01.R': (34, 0, 0),
          'head': (16, 10, 4), 'spine03': (10, 5, 0)})
    P_(C, 562, (14.5, -1.8, 184), (0, 0, 2),
       **{'upperarm01.L': (84, 0, -70), 'upperarm01.R': (84, 0, 70),
          'lowerarm01.L': (-40, 0, 0), 'lowerarm01.R': (-40, 0, 0),
          'upperleg01.L': (-18, 0, 8), 'upperleg01.R': (16, 0, -8),
          'lowerleg01.L': (40, 0, 0), 'lowerleg01.R': (24, 0, 0),
          'head': (24, -6, 0), 'spine03': (14, 0, 0)})
    # --- "The problem is landing" (f562-618): worried, starts to drop.
    expr_lag(C, 'worried', 570)
    P_(C, 592, (14.2, -1.8, 185), (4, 0, 0),
       **{'upperarm01.L': (110, 0, -60), 'upperarm01.R': (110, 0, 60),
          'lowerarm01.L': (-46, 0, 0), 'lowerarm01.R': (-46, 0, 0),
          'head': (30, 0, 0), 'spine03': (18, 0, 0),
          'upperleg01.L': (-30, 0, 8), 'upperleg01.R': (-6, 0, -8),
          'lowerleg01.L': (58, 0, 0), 'lowerleg01.R': (40, 0, 0)})
    expr_lag(C, 'shocked', 606)
    cowlick(C, 610, droop=0.0, spike=1.2)
    P_(C, 618, (13.6, -1.8, 180), (6, 0, -3),
       **{'upperarm01.L': (128, 0, -54), 'upperarm01.R': (96, 0, 64),
          'lowerarm01.L': (-52, 0, 0), 'lowerarm01.R': (-30, 0, 0),
          'head': (26, 8, 0), 'spine03': (16, 0, 4),
          'upperleg01.L': (-36, 0, 9), 'upperleg01.R': (-12, 0, -9),
          'lowerleg01.L': (64, 0, 0), 'lowerleg01.R': (44, 0, 0)})
    # --- Scene 5: re-enter already falling fast (f701), splat f722.
    fall = [(701, 8.0, 34), (708, 5.6, 20), (714, 3.4, 10),
            (719, 1.6, 3.4), (722, 0.9, 0.35)]
    for i, (f, x, z) in enumerate(fall):
        ph = i * 2.4
        P_(C, f, (x, -0.6, z), (10 + i * 2, 0, math.sin(ph) * 7),
           **{'upperarm01.L': (120 + 55 * math.sin(ph), 0, -48),
              'upperarm01.R': (120 + 55 * math.sin(ph + math.pi), 0, 48),
              'lowerarm01.L': (-30 - 24 * math.cos(ph), 0, 0),
              'lowerarm01.R': (-30 + 24 * math.cos(ph), 0, 0),
              'upperleg01.L': (-34 + 30 * math.sin(ph + 1), 0, 9),
              'upperleg01.R': (-34 + 30 * math.sin(ph + 1 + math.pi), 0, -9),
              'lowerleg01.L': (56 + 26 * math.cos(ph), 0, 0),
              'lowerleg01.R': (56 - 26 * math.cos(ph), 0, 0),
              'head': (18, math.sin(ph) * 14, 0),
              'spine03': (16, 0, math.sin(ph) * 6)})
    expr_lag(C, 'strained', 724)
    rig = C['rig']
    for f, s in ((718, (1, 1, 1)), (726, (1.3, 1.3, 0.52)),
                 (738, (1.24, 1.24, 0.6)), (752, (0.92, 0.92, 1.14)),
                 (766, (1.04, 1.04, 0.96)), (782, (1, 1, 1))):
        rig.scale = s
        rig.keyframe_insert("scale", frame=f)
    P_(C, 726, (0.55, -0.3, 0.02), (0, 0, 0),
       **{'upperleg01.L': (-22, 0, -15), 'upperleg01.R': (-22, 0, 15),
          'lowerleg01.L': (20, 0, 0), 'lowerleg01.R': (20, 0, 0),
          'spine03': (22, 0, 0), 'head': (14, 0, 0),
          'upperarm01.L': (24, 0, -72), 'upperarm01.R': (24, 0, 72),
          'lowerarm01.L': (-14, 0, 0), 'lowerarm01.R': (-14, 0, 0)})
    P_(C, 752, (0.55, -0.3, 0.16), (0, 0, -4),
       **{'upperleg01.L': (-30, 0, -12), 'upperleg01.R': (-30, 0, 12),
          'lowerleg01.L': (44, 0, 0), 'lowerleg01.R': (44, 0, 0),
          'spine03': (12, 0, 6), 'head': (6, 18, 10),
          'upperarm01.L': (44, 0, -64), 'upperarm01.R': (44, 0, 64),
          'lowerarm01.L': (-38, 0, 0), 'lowerarm01.R': (-38, 0, 0)})
    expr_lag(C, 'smile', 770)
    cowlick(C, 772, droop=0.9, spike=0.0)
    P_(C, 774, (0.55, -0.3, 0.02), (0, 0, 3),
       **{'spine03': (4, 0, -5), 'head': (2, -10, -8),
          'upperarm01.R': (64, 0, 22), 'lowerarm01.R': (-58, 0, 0),
          'upperarm01.L': (10, 0, -40), 'lowerarm01.L': (-20, 0, 0)})
    P_(C, 800, (0.55, -0.3, 0), (0, 0, 0),
       **{'spine03': (2, 0, 2), 'head': (0, -4, 3),
          'upperarm01.R': (38, 0, 58), 'lowerarm01.R': (-30, 0, 0),
          'upperarm01.L': (14, 0, -38), 'lowerarm01.L': (-24, 0, 0)})
    breathe(C, 347, 384)
    breathe(C, 508, 561, phase=1.3)
    breathe(C, 774, 800, phase=2.1)
    blink(C, [356, 512, 552, 788])

    for f, loc, rot in [(1, (-0.85, -0.3, 30), (0, 0, 0)),
                        (700, (-0.85, -0.3, 30), (0, 0, 0)),
                        (714, (-0.85, -0.3, 9), (40, 0, 20)),
                        (730, (-0.85, -0.3, 0.3), (80, 0, 40)),
                        (736, (-0.85, -0.3, 0.1), (90, 0, 45)),
                        (800, (-0.85, -0.3, 0.1), (90, 0, 45))]:
        key_loc(melon, f, loc)
        key_rot(melon, f, rot)
    key_scale(melon, 1, (1, 1, 1))
    for f, s in ((734, (1, 1, 1)), (740, (1.3, 1.3, 0.25)),
                 (800, (1.3, 1.3, 0.25))):
        key_scale(melon, f, s)
    for f, s in ((1, (0.01, 0.01, 0.01)), (734, (0.01, 0.01, 0.01)),
                 (742, (1.25, 1.25, 1)), (758, (1, 1, 1)),
                 (800, (1, 1, 1))):
        key_scale(P['melon_splat'], f, s)

    for i, d in enumerate(P['dust']):
        ang = i / len(P['dust']) * 2 * math.pi
        for f, r, z, s in ((722, 0.25, 0.08, 0.01), (732, 0.7, 0.14, 1.0),
                           (750, 1.0, 0.26, 1.35), (774, 1.15, 0.38, 0.01)):
            key_loc(d, f, (0.55 + r * math.cos(ang),
                           -0.3 + r * math.sin(ang) * 0.7, z))
            key_scale(d, f, (s, s, s * 0.85))

    for i, cl in enumerate(P['clouds']):
        x0, y0, z0 = cl.location
        key_loc(cl, 1, (x0, y0, z0))
        key_loc(cl, 800, (x0 + (6 if i % 2 else -5), y0, z0))

def animate_camera(cam, tgt):
    # --- Scene 1: flea macro. Punch-in, zoom-out reveal, track jumps.
    cam_key(cam, tgt, 1,   (0.0028, -0.0080, 0.0032), (0, 0, 0.0008), 55)
    cam_key(cam, tgt, 78,  (0.0022, -0.0060, 0.0024), (0, 0, 0.0008), 92)
    cam_key(cam, tgt, 110, (0.008, -0.028, 0.013), (0.008, 0.003, 0.0015), 56)
    cam_key(cam, tgt, 149, (0.010, -0.062, 0.030), (0.009, 0.003, 0.002), 46)
    cam_key(cam, tgt, 163, (0.0035, -0.011, 0.0045), (0, 0, 0.0008), 72)
    cam_key(cam, tgt, 258, (0.208, -0.010, 0.016), (0.206, 0, 0.014), 76)
    cam_key(cam, tgt, 270, (0.212, -0.010, 0.004), (0.210, 0, 0.001))
    cam_key(cam, tgt, 284, (0.198, -0.013, 0.005), (0.210, 0, 0.001), 66)
    cam_key(cam, tgt, 346, (0.008, -0.011, 0.0045), (0.004, 0, 0.001), 72)
    # --- CUT f347: Scene 2 hero crouch, push-in on face.
    cam_key(cam, tgt, 347, (1.3, -4.4, 1.45), (0, 0, 0.95), 50)
    cam_key(cam, tgt, 384, (0.8, -3.2, 1.15), (0, 0, 0.75), 56)
    cam_key(cam, tgt, 434, (0.45, -2.1, 1.25), (0, 0, 0.85), 68)
    # --- Scene 3: launch + tower climb, floors passing.
    cam_key(cam, tgt, 442, (1.6, -4.6, 4.2), (0.4, 0, 4.0), 50)
    cam_key(cam, tgt, 462, (3.6, -5.2, 27.5), (2.2, -0.4, 27))
    cam_key(cam, tgt, 486, (7.2, -5.6, 75.5), (5.5, -0.8, 75))
    cam_key(cam, tgt, 512, (11.4, -6.0, 129.5), (9.5, -1.2, 129))
    cam_key(cam, tgt, 540, (15.2, -6.4, 169.5), (13.0, -1.6, 169))
    # --- Apex zoom-out reveal: hero above the roof.
    cam_key(cam, tgt, 562, (9.0, -8.6, 187.5), (14.5, -1.8, 185), 50)
    cam_key(cam, tgt, 592, (10.5, -8.5, 186.5), (14.2, -1.8, 186), 58)
    cam_key(cam, tgt, 618, (11.8, -6.2, 181.5), (13.6, -1.8, 181), 70)
    # --- CUT f619: Scene 4 flea bounce cutaway (macro again).
    cam_key(cam, tgt, 619, (0.005, -0.011, 0.0045), (0.001, 0, 0.001), 72)
    cam_key(cam, tgt, 700, (-0.058, -0.012, 0.0045), (-0.064, 0, 0.001), 66)
    # --- CUT f701: Scene 5 fall, splat pull-back, grin push-in.
    cam_key(cam, tgt, 701, (10.5, -6.5, 35.5), (8.0, -0.6, 35), 50)
    cam_key(cam, tgt, 714, (6.0, -5.6, 11.5), (3.4, -0.6, 11))
    cam_key(cam, tgt, 722, (3.2, -5.0, 1.6), (0.9, -0.4, 0.8))
    cam_key(cam, tgt, 752, (2.2, -5.6, 1.9), (0.1, -0.3, 0.7), 46)
    cam_key(cam, tgt, 800, (1.5, -3.6, 1.35), (0.45, -0.3, 0.9), 56)

def animate(cam, tgt, C, P):
    animate_flea(P)
    animate_hero(C, P)
    animate_camera(cam, tgt)
    # Generated tracking keys: camera glued to the flea's jump path.
    for jump in JUMPS:
        f0, f1 = jump[0], jump[1]
        for f in sorted(set(range(f0, f1 + 1, 6)) | {f1}):
            loc, t = jump_pos(jump, f)
            cam_key(cam, tgt, f,
                    (loc[0] + 0.002, -0.0095, loc[2] + 0.002),
                    (loc[0], 0, loc[2] + 0.0008),
                    80 if t in (0, 1) else None)

# ------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=TOTAL_FRAMES)
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", type=int, default=720)
    ap.add_argument("--out", default="frames")
    ap.add_argument("--proof", default="")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:]
                             if "--" in sys.argv else [])

    cam, tgt, C, P = build()
    animate(cam, tgt, C, P)
    res_y = int(args.res * 16 / 9)
    render_settings(args.res, res_y, samples=args.samples, fps=FPS,
                    frame_end=TOTAL_FRAMES)
    sc = bpy.context.scene
    if args.proof:
        frames = [int(x) for x in os.environ.get(
            "PROOF_FRAMES", "40,130,208,330,400,486,562,656,730,790").split(",")]
        for f in frames:
            sc.frame_set(f)
            bpy.context.view_layer.update()
            sc.render.filepath = f"{args.proof}_{f:04d}.png"
            bpy.ops.render.render(write_still=True)
        print("PROOF DONE")
        return
    os.makedirs(args.out, exist_ok=True)
    sc.frame_start = args.start
    sc.frame_end = args.end
    sc.render.filepath = os.path.join(args.out, "frame_")
    bpy.ops.render.render(animation=True)

if __name__ == "__main__":
    main()
