"""
What if you could jump like a flea?
Style-bible build: hero fills frame (55-85% height), one continuous
world, camera always gliding, grounded feet + contact shadows,
continuous acting, no counters/labels, hero alone (no NPC).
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
from props import rounded_box, cylinder, key_loc, key_rot, key_scale

FPS = 30
TOTAL_FRAMES = 800
END = TOTAL_FRAMES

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
WHITE = lambda: mat("cloud", (0.99, 0.99, 1.0), 0.95, 0.05)
CREAM = lambda: mat("bldg", (0.96, 0.82, 0.62), 0.7, 0.05)
ROOF = lambda: mat("roof", (0.85, 0.32, 0.22), 0.6, 0.08)
MELON = lambda: mat("melon", (0.16, 0.55, 0.22), 0.45, 0.15)
MELON_IN = lambda: mat("melon_in", (0.94, 0.25, 0.30), 0.5, 0.2)
DUST = lambda: mat("dust", (0.78, 0.72, 0.58), 0.95, 0.0)

# ------------------------------------------------------------------ build

def build_flea(loc):
    g = empty("flea", loc)
    parts = []
    parts.append(ellipsoid("flea_abd", (0.18, 0, 0.44), (0.28, 0.19, 0.23),
                           BROWN(), parent=g))
    parts.append(ellipsoid("flea_abd2", (0.30, 0, 0.42), (0.17, 0.14, 0.16),
                           BROWN_D(), parent=g))
    parts.append(ellipsoid("flea_thorax", (-0.08, 0, 0.44), (0.15, 0.13, 0.16),
                           BROWN(), parent=g))
    parts.append(ellipsoid("flea_head", (-0.26, 0, 0.42), (0.11, 0.10, 0.11),
                           BROWN_D(), parent=g))
    for s in (-1, 1):
        parts.append(ellipsoid(f"flea_eye{s}", (-0.33, 0.055 * s, 0.48),
                               (0.035, 0.035, 0.04), BLACK(), parent=g))
        parts.append(tube(f"flea_ant{s}", [(-0.32, 0.04 * s, 0.52),
                                           (-0.40, 0.08 * s, 0.60),
                                           (-0.45, 0.10 * s, 0.63)],
                          0.012, BROWN_D(), parent=g))
    for s in (-1, 1):
        parts.append(tube(f"flea_legf{s}", [(-0.16, 0.08 * s, 0.36),
                                            (-0.26, 0.20 * s, 0.18),
                                            (-0.30, 0.24 * s, 0.01)],
                          0.022, BROWN_D(), parent=g))
        parts.append(tube(f"flea_legm{s}", [(-0.02, 0.10 * s, 0.34),
                                            (-0.02, 0.26 * s, 0.16),
                                            (0.02, 0.30 * s, 0.01)],
                          0.024, BROWN_D(), parent=g))
        parts.append(tube(f"flea_legh{s}", [(0.14, 0.10 * s, 0.40),
                                            (0.34, 0.24 * s, 0.30),
                                            (0.20, 0.30 * s, 0.10),
                                            (0.30, 0.32 * s, 0.01)],
                          0.04, BROWN(), parent=g))
    return g

def build_building(loc, height=9.0):
    g = empty("building", loc)
    rounded_box("tower", (0, 0, height / 2), (1.7, 1.7, height), CREAM(),
                bevel=0.06, parent=g)
    rounded_box("roof", (0, 0, height + 0.14), (1.95, 1.95, 0.28), ROOF(),
                bevel=0.05, parent=g)
    win = emissive("window", (0.55, 0.80, 0.98), 0.55)
    for r in range(11):
        for c in range(3):
            rounded_box(f"win{r}_{c}", (-0.5 + c * 0.5, -0.86, 0.85 + r * 0.74),
                        (0.3, 0.04, 0.42), win, bevel=0.015, parent=g)
    rounded_box("door", (0, -0.86, 0.42), (0.44, 0.05, 0.84), BROWN_D(),
                bevel=0.02, parent=g)
    return g

def build_cloud(loc, s=1.0):
    g = empty("cloud", loc)
    for i, (x, z, r) in enumerate([(-0.55, 0, 0.34), (-0.15, 0.14, 0.46),
                                   (0.3, 0.08, 0.4), (0.65, -0.02, 0.3),
                                   (0.05, -0.1, 0.38)]):
        ellipsoid(f"cloud_p{i}", (x * s, 0, z * s), (r * s, r * 0.62 * s,
                  r * 0.72 * s), WHITE(), parent=g)
    return g

def build():
    clear_scene()
    backdrop(radius=20.0, height=18.0)
    studio_lights()
    cam, tgt = camera(loc=(0.95, -3.7, 1.35), target=(0.18, 0, 0.82), lens=50)
    C = build_hero()
    P = {}
    P['ground'] = cylinder("ground", (0, 1.5, 0.004), 8.0, 0.022, GREEN(),
                           vertices=56)
    P['flea'] = build_flea((0.62, 0.05, 0))
    P['building'] = build_building((1.95, 2.3, 0), height=9.0)
    P['clouds'] = [build_cloud((-2.6, 2.6, 6.4), 1.15),
                   build_cloud((1.9, 3.2, 7.6), 1.35),
                   build_cloud((-1.2, 3.6, 8.6), 1.0),
                   build_cloud((3.4, 2.4, 5.6), 0.9)]
    P['melon'] = ellipsoid("melon", (-0.52, -0.18, 5.2), (0.23, 0.23, 0.29),
                           MELON())
    P['melon_splat'] = cylinder("melon_splat", (-0.52, -0.18, 0.015), 0.34,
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

def animate(cam, tgt, C, P):
    flea, melon = P['flea'], P['melon']

    expr_lag(C, 'curious', 1)
    P_(C, 1, (-0.25, 0, 0), (0, 0, 6),
       **{'upperarm01.R': (52, 0, 18), 'lowerarm01.R': (-24, 0, 0),
          'head': (4, -14, 0)})
    P_(C, 26, (-0.25, 0, 0.012), (0, 0, 4),
       **{'upperarm01.R': (66, 0, 14), 'lowerarm01.R': (-10, 0, 0),
          'head': (6, -26, 4), 'spine03': (4, -6, 0)})
    expr_lag(C, 'smile', 40)
    P_(C, 52, (-0.25, 0, 0), (0, 0, 6),
       **{'upperarm01.R': (40, 0, 26), 'lowerarm01.R': (-38, 0, 0),
          'upperarm01.L': (24, 0, -30), 'head': (2, -8, -3)})
    P_(C, 78, (-0.25, 0, 0.01), (0, 0, 8),
       **{'upperarm01.R': (58, 0, 16), 'lowerarm01.R': (-16, 0, 0),
          'head': (8, -30, 3), 'spine03': (6, -8, 0)})
    P_(C, 104, (-0.18, 0, -0.10), (0, 0, 10),
       **{'upperleg01.L': (-26, 0, 4), 'upperleg01.R': (-26, 0, -4),
          'lowerleg01.L': (34, 0, 0), 'lowerleg01.R': (34, 0, 0),
          'spine03': (26, -10, 0), 'head': (10, -18, 0),
          'upperarm01.R': (72, 0, 8), 'lowerarm01.R': (-30, 0, 0),
          'upperarm01.L': (-20, 0, -34)})
    expr_lag(C, 'curious', 112)
    P_(C, 132, (-0.18, 0, -0.12), (0, 0, 10),
       **{'upperleg01.L': (-30, 0, 4), 'upperleg01.R': (-30, 0, -4),
          'lowerleg01.L': (38, 0, 0), 'lowerleg01.R': (38, 0, 0),
          'spine03': (30, -12, 2), 'head': (12, -22, -4),
          'upperarm01.R': (80, 0, 4), 'lowerarm01.R': (-44, 0, 0),
          'upperarm01.L': (-26, 0, -30)})
    P_(C, 158, (-0.2, 0, -0.06), (0, 0, 8),
       **{'upperleg01.L': (-16, 0, 4), 'upperleg01.R': (-16, 0, -4),
          'lowerleg01.L': (20, 0, 0), 'lowerleg01.R': (20, 0, 0),
          'spine03': (16, -8, 0), 'head': (6, -24, 0),
          'upperarm01.R': (62, 0, 12), 'lowerarm01.R': (-24, 0, 0)})
    expr_lag(C, 'shocked', 172)
    head_squash(C, 172, 1.1, 0.9)
    head_squash(C, 184, 0.94, 1.1)
    head_squash(C, 198, 1.0, 1.0)
    P_(C, 178, (-0.34, 0, 0.02), (0, 0, 2),
       **{'spine03': (-8, 6, 0), 'head': (-16, -20, 0),
          'upperarm01.L': (38, 0, -52), 'upperarm01.R': (38, 0, 52),
          'lowerarm01.L': (-30, 0, 0), 'lowerarm01.R': (-30, 0, 0)})
    P_(C, 205, (-0.34, 0, 0), (0, 0, -4),
       **{'spine03': (-10, 10, 0), 'head': (-26, 6, 0),
          'upperarm01.L': (52, 0, -58), 'upperarm01.R': (52, 0, 58),
          'lowerarm01.L': (-36, 0, 0), 'lowerarm01.R': (-36, 0, 0)})
    P_(C, 238, (-0.3, 0, 0), (0, 0, -8),
       **{'spine03': (-4, 8, 0), 'head': (-8, 30, 0),
          'upperarm01.L': (30, 0, -48), 'upperarm01.R': (30, 0, 48),
          'lowerarm01.L': (-24, 0, 0), 'lowerarm01.R': (-24, 0, 0)})
    expr_lag(C, 'smile', 252)
    P_(C, 266, (-0.22, 0, 0), (0, 0, 0),
       **{'head': (2, 12, -4), 'upperarm01.R': (34, 0, 30),
          'lowerarm01.R': (-52, 0, 0)})
    expr_lag(C, 'strained', 292)
    P_(C, 292, (-0.1, 0, -0.30), (0, 0, 0),
       **{**CROUCH, 'head': (-14, 0, 0)})
    for i, f in enumerate(range(300, 349, 6)):
        j = 0.012 if i % 2 else -0.012
        P_(C, f, (-0.1 + j, 0, -0.44 + abs(j)), (0, 0, j * 160),
           **{**CROUCH, 'head': (-16, j * 300, 0),
              'spine03': (38, 0, j * 220)})
    expr_lag(C, 'shocked', 350)
    head_squash(C, 350, 0.9, 1.16)
    head_squash(C, 372, 1.0, 1.0)
    P_(C, 356, (-0.02, 0, 0.55), (-6, 0, 0),
       **{**ARMS_UP, 'upperleg01.L': (14, 0, 4), 'upperleg01.R': (10, 0, -4),
          'lowerleg01.L': (18, 0, 0), 'lowerleg01.R': (26, 0, 0),
          'head': (-12, 0, 0), 'spine03': (-8, 0, 0)})
    P_(C, 386, (0.18, 0, 2.5), (-4, 0, 0),
       **{**ARMS_UP, 'upperleg01.L': (8, 0, 5), 'upperleg01.R': (16, 0, -5),
          'lowerleg01.L': (30, 0, 0), 'lowerleg01.R': (16, 0, 0),
          'head': (-6, -14, 0)})
    P_(C, 420, (0.34, 0, 4.7), (-2, 0, 2),
       **{'upperarm01.L': (132, 0, -52), 'upperarm01.R': (132, 0, 52),
          'lowerarm01.L': (-28, 0, 0), 'lowerarm01.R': (-28, 0, 0),
          'upperleg01.L': (-12, 0, 7), 'upperleg01.R': (18, 0, -7),
          'lowerleg01.L': (36, 0, 0), 'lowerleg01.R': (22, 0, 0),
          'head': (4, -20, 0)})
    expr_lag(C, 'smile', 452)
    P_(C, 458, (0.44, 0, 6.55), (0, 0, 3),
       **{'upperarm01.L': (96, 0, -66), 'upperarm01.R': (96, 0, 66),
          'lowerarm01.L': (-34, 0, 0), 'lowerarm01.R': (-34, 0, 0),
          'upperleg01.L': (-20, 0, 8), 'upperleg01.R': (14, 0, -8),
          'lowerleg01.L': (44, 0, 0), 'lowerleg01.R': (28, 0, 0),
          'head': (10, -16, -4), 'spine03': (6, -6, 0)})
    P_(C, 498, (0.5, 0, 7.25), (0, 0, -3),
       **{'upperarm01.L': (70, 0, -74), 'upperarm01.R': (70, 0, 74),
          'lowerarm01.L': (-22, 0, 0), 'lowerarm01.R': (-22, 0, 0),
          'upperleg01.L': (-26, 0, 9), 'upperleg01.R': (8, 0, -9),
          'lowerleg01.L': (52, 0, 0), 'lowerleg01.R': (34, 0, 0),
          'head': (16, 10, 4), 'spine03': (10, 5, 0)})
    P_(C, 540, (0.52, 0, 7.05), (0, 0, 2),
       **{'upperarm01.L': (84, 0, -70), 'upperarm01.R': (84, 0, 70),
          'lowerarm01.L': (-40, 0, 0), 'lowerarm01.R': (-40, 0, 0),
          'upperleg01.L': (-18, 0, 8), 'upperleg01.R': (16, 0, -8),
          'lowerleg01.L': (40, 0, 0), 'lowerleg01.R': (24, 0, 0),
          'head': (24, -6, 0), 'spine03': (14, 0, 0)})
    expr_lag(C, 'worried', 566)
    P_(C, 578, (0.5, 0, 6.6), (4, 0, 0),
       **{'upperarm01.L': (110, 0, -60), 'upperarm01.R': (110, 0, 60),
          'lowerarm01.L': (-46, 0, 0), 'lowerarm01.R': (-46, 0, 0),
          'head': (30, 0, 0), 'spine03': (18, 0, 0),
          'upperleg01.L': (-30, 0, 8), 'upperleg01.R': (-6, 0, -8),
          'lowerleg01.L': (58, 0, 0), 'lowerleg01.R': (40, 0, 0)})
    expr_lag(C, 'shocked', 606)
    cowlick(C, 610, droop=0.0, spike=1.2)
    fall = [(612, 5.7), (640, 4.6), (666, 3.3), (690, 2.0), (708, 1.0),
            (720, 0.28)]
    for i, (f, z) in enumerate(fall):
        ph = i * 2.2
        P_(C, f, (0.46 - i * 0.03, 0, z), (10 + i * 2, 0, math.sin(ph) * 7),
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
    expr_lag(C, 'strained', 722)
    rig = C['rig']
    for f, s in ((718, (1, 1, 1)), (724, (1.3, 1.3, 0.52)),
                 (736, (1.24, 1.24, 0.6)), (750, (0.92, 0.92, 1.14)),
                 (764, (1.04, 1.04, 0.96)), (780, (1, 1, 1))):
        rig.scale = s
        rig.keyframe_insert("scale", frame=f)
    P_(C, 724, (0.28, 0, 0.02), (0, 0, 0),
       **{'upperleg01.L': (-22, 0, -15), 'upperleg01.R': (-22, 0, 15),
          'lowerleg01.L': (20, 0, 0), 'lowerleg01.R': (20, 0, 0),
          'spine03': (22, 0, 0), 'head': (14, 0, 0),
          'upperarm01.L': (24, 0, -72), 'upperarm01.R': (24, 0, 72),
          'lowerarm01.L': (-14, 0, 0), 'lowerarm01.R': (-14, 0, 0)})
    P_(C, 750, (0.28, 0, 0.16), (0, 0, -4),
       **{'upperleg01.L': (-30, 0, -12), 'upperleg01.R': (-30, 0, 12),
          'lowerleg01.L': (44, 0, 0), 'lowerleg01.R': (44, 0, 0),
          'spine03': (12, 0, 6), 'head': (6, 18, 10),
          'upperarm01.L': (44, 0, -64), 'upperarm01.R': (44, 0, 64),
          'lowerarm01.L': (-38, 0, 0), 'lowerarm01.R': (-38, 0, 0)})
    expr_lag(C, 'smile', 768)
    cowlick(C, 770, droop=0.9, spike=0.0)
    P_(C, 772, (0.28, 0, 0.02), (0, 0, 3),
       **{'spine03': (4, 0, -5), 'head': (2, -10, -8),
          'upperarm01.R': (64, 0, 22), 'lowerarm01.R': (-58, 0, 0),
          'upperarm01.L': (10, 0, -40), 'lowerarm01.L': (-20, 0, 0)})
    P_(C, 800, (0.28, 0, 0), (0, 0, 0),
       **{'spine03': (2, 0, 2), 'head': (0, -4, 3),
          'upperarm01.R': (38, 0, 58), 'lowerarm01.R': (-30, 0, 0),
          'upperarm01.L': (14, 0, -38), 'lowerarm01.L': (-24, 0, 0)})
    breathe(C, 1, 266)
    breathe(C, 452, 565, phase=1.3)
    breathe(C, 772, 800, phase=2.1)
    blink(C, [58, 148, 262, 472, 532, 786])

    for f, loc, rot, scl in [
            (1, (0.62, 0.05, 0), (0, 0, 12), (1, 1, 1)),
            (60, (0.62, 0.05, 0.012), (0, 0, 16), (1, 1, 0.97)),
            (120, (0.62, 0.05, 0), (0, 0, 10), (1, 1, 1)),
            (158, (0.62, 0.05, -0.05), (0, -8, 12), (1.08, 1.08, 0.78)),
            (170, (0.60, 0.05, 0.1), (0, 24, 12), (0.92, 0.92, 1.18)),
            (190, (0.1, 0.12, 1.85), (0, 38, 20), (1, 1, 1)),
            (212, (-0.85, 0.2, 2.75), (0, 6, 28), (1, 1, 1)),
            (234, (-1.75, 0.28, 1.7), (0, -34, 34), (1, 1, 1)),
            (252, (-2.25, 0.34, 0.02), (0, -6, 38), (1.14, 1.14, 0.72)),
            (266, (-2.35, 0.36, 0.42), (0, 14, 42), (0.96, 0.96, 1.08)),
            (282, (-2.48, 0.38, 0.0), (0, 0, 46), (1.06, 1.06, 0.86)),
            (300, (-2.48, 0.38, 0.0), (0, 0, 46), (1, 1, 1)),
            (800, (-2.48, 0.38, 0.0), (0, 0, 46), (1, 1, 1))]:
        key_loc(flea, f, loc)
        key_rot(flea, f, tuple(math.radians(a) for a in rot))
        key_scale(flea, f, scl)

    for f, loc, rot in [(1, (-0.52, -0.18, 5.2), (0, 0, 0)),
                        (688, (-0.52, -0.18, 5.2), (0, 0, 0)),
                        (712, (-0.52, -0.18, 2.6), (40, 0, 20)),
                        (730, (-0.52, -0.18, 0.3), (80, 0, 40)),
                        (736, (-0.52, -0.18, 0.1), (90, 0, 45)),
                        (800, (-0.52, -0.18, 0.1), (90, 0, 45))]:
        key_loc(melon, f, loc)
        key_rot(melon, f, tuple(math.radians(a) for a in rot))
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
        for f, r, z, s in ((720, 0.25, 0.08, 0.01), (730, 0.7, 0.14, 1.0),
                           (748, 1.0, 0.26, 1.35), (772, 1.15, 0.38, 0.01)):
            key_loc(d, f, (0.28 + r * math.cos(ang),
                           r * math.sin(ang) * 0.7, z))
            key_scale(d, f, (s, s, s * 0.85))

    for i, cl in enumerate(P['clouds']):
        x0, y0, z0 = cl.location
        key_loc(cl, 1, (x0, y0, z0))
        key_loc(cl, 800, (x0 + (0.7 if i % 2 else -0.6), y0, z0))

    cam_key(cam, tgt, 1, (0.55, -3.8, 1.3), (0.1, 0, 0.8), 50)
    cam_key(cam, tgt, 90, (0.4, -3.4, 1.18), (0.12, 0, 0.76))
    cam_key(cam, tgt, 165, (0.3, -3.2, 1.02), (0.18, 0, 0.68))
    cam_key(cam, tgt, 212, (0.1, -3.3, 1.7), (-0.35, 0.1, 1.55))
    cam_key(cam, tgt, 266, (-0.15, -3.35, 1.3), (-0.2, 0, 0.85))
    cam_key(cam, tgt, 348, (0.25, -3.05, 1.0), (-0.05, 0, 0.62))
    cam_key(cam, tgt, 360, (0.2, -3.45, 2.2), (0.05, 0, 2.05))
    cam_key(cam, tgt, 386, (0.1, -3.6, 3.3), (0.35, 0, 3.25))
    cam_key(cam, tgt, 440, (0.25, -3.7, 6.3), (0.55, 0, 6.35))
    cam_key(cam, tgt, 510, (0.45, -3.75, 7.9), (0.62, 0, 7.85))
    cam_key(cam, tgt, 578, (0.85, -3.5, 7.25), (0.5, 0, 7.2))
    cam_key(cam, tgt, 650, (0.7, -3.45, 5.2), (0.42, 0, 5.15))
    cam_key(cam, tgt, 708, (0.62, -3.4, 1.75), (0.34, 0, 1.7))
    cam_key(cam, tgt, 738, (0.55, -3.35, 1.15), (0.1, 0, 0.62))
    cam_key(cam, tgt, 800, (0.42, -3.15, 1.25), (0.12, 0, 0.8))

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
            "PROOF_FRAMES", "30,130,200,330,400,510,640,730,790").split(",")]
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
