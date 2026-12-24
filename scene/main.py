"""
Sprint scene.

Standing rules applied:
1. Real scale always: hero 1.75m, car 4.4m, cones 0.5m, trees 3-4m.
   Camera moves/zooms/cuts to the subject; nothing resized.
2. Hero only when the scene needs him (he is the subject throughout;
   no NPC — script needs none).
3. Zoom in/out as storytelling + scene changes per beat, cut on words.
4. GROUNDING: hands planted in start pose, sprint foot-strikes with
   dust + contact shadow, face-plant skid in full ground contact.
   Action feels real: anticipation crouch, explosive launch, gait
   cycle with flight phase, slide-out with windmill + dust burst.

790 frames @30fps = 26.3s. Beats from VO word timings (atempo 1.16):
hook 1, launch 78, faster-than-cars 189, But 234, corner 384,
feet slide 461, face-plant 508, overheat 602, collapse 624,
fastest-alive 683.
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
TOTAL_FRAMES = 790
END = TOTAL_FRAMES

def cam_key(cam, tgt, frame, loc, target, lens=None):
    cam.location = loc
    cam.keyframe_insert("location", frame=frame)
    tgt.location = target
    tgt.keyframe_insert("location", frame=frame)
    if lens:
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=frame)

GREEN = lambda: mat("grass", (0.35, 0.72, 0.32), 0.9, 0.02)
GREEN_D = lambda: mat("grass_d", (0.20, 0.55, 0.20), 0.85, 0.02)
TRACK = lambda: mat("track", (0.82, 0.62, 0.42), 0.95, 0.0)
WHITE = lambda: mat("cloud", (0.99, 0.99, 1.0), 0.95, 0.05)
ORANGE = lambda: mat("cone", (0.95, 0.45, 0.12), 0.6, 0.05)
RED = lambda: mat("car", (0.85, 0.18, 0.16), 0.35, 0.05)
GLASS = lambda: mat("glass", (0.55, 0.80, 0.98), 0.25, 0.0)
BLACK = lambda: mat("black", (0.06, 0.06, 0.07), 0.7, 0.0)
DUST = lambda: mat("dust", (0.80, 0.72, 0.56), 0.95, 0.0)
STEAM = lambda: mat("steam", (0.97, 0.98, 1.0), 0.95, 0.0)
BARK = lambda: mat("bark", (0.45, 0.30, 0.18), 0.9, 0.0)

# ------------------------------------------------------------------ build

def build_car(loc):
    """Real-scale clay car: 4.4m long, 1.8m wide, 1.45m tall."""
    g = empty("car", loc)
    rounded_box("car_body", (0, 0, 0.55), (4.4, 1.8, 0.75), RED(),
                bevel=0.18, parent=g)
    rounded_box("car_cab", (-0.2, 0, 1.12), (2.2, 1.65, 0.62), GLASS(),
                bevel=0.22, parent=g)
    rounded_box("car_roof", (-0.2, 0, 1.46), (2.0, 1.6, 0.1), RED(),
                bevel=0.05, parent=g)
    for i, (x, y) in enumerate([(1.45, 0.82), (1.45, -0.82),
                                (-1.45, 0.82), (-1.45, -0.82)]):
        cylinder(f"wheel{i}", (x, y, 0.34), 0.34, 0.24, BLACK(),
                 parent=g, rot=(math.radians(90), 0, 0), vertices=24)
        cylinder(f"hub{i}", (x, y * 1.02, 0.34), 0.16, 0.26, WHITE(),
                 parent=g, rot=(math.radians(90), 0, 0), vertices=18)
    return g

def build_cone(loc):
    g = empty("cone", loc)
    cone("cone_body", (0, 0, 0.25), 0.19, 0.045, 0.5, ORANGE(), parent=g)
    cylinder("cone_band", (0, 0, 0.27), 0.125, 0.11, WHITE(), parent=g,
             vertices=20)
    rounded_box("cone_base", (0, 0, 0.02), (0.42, 0.42, 0.04), ORANGE(),
                bevel=0.02, parent=g)
    return g

def build_tree(loc, s=1.0):
    g = empty("tree", loc)
    cylinder("trunk", (0, 0, 0.8 * s), 0.14 * s, 1.6 * s, BARK(),
             parent=g, vertices=12)
    for i, (x, z, r) in enumerate([(0, 2.2, 1.05), (-0.7, 1.8, 0.75),
                                   (0.7, 1.85, 0.8), (0.1, 2.8, 0.7)]):
        ellipsoid(f"leaf{i}", (x * s, 0, z * s),
                  (r * s, r * 0.85 * s, r * 0.9 * s),
                  GREEN_D() if i % 2 else GREEN(), parent=g)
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
    backdrop(radius=320.0, height=220.0, far=240.0)
    studio_lights()
    sun_light()
    cam, tgt = camera(loc=(1.6, -4.2, 1.3), target=(0, 0, 0.8), lens=52)
    cam.data.clip_start = 0.05
    cam.data.clip_end = 1200.0
    cam.data.dof.use_dof = False
    C = build_hero()
    P = {}
    P['ground'] = cylinder("ground", (45, 30, -0.02), 400.0, 0.04,
                           GREEN(), vertices=64)
    # dirt track strip the hero runs on (real scale, 3m wide)
    P['track'] = rounded_box("track", (45, 0, 0.005), (130, 3.2, 0.03),
                             TRACK(), bevel=0.01)
    P['startline'] = rounded_box("startline", (0.55, 0, 0.025),
                                 (0.18, 3.2, 0.02), WHITE(), bevel=0.005)
    P['car'] = build_car((8.7, 2.9, 0))
    P['cones'] = [build_cone((x, -1.9, 0)) for x in
                  (6, 18, 30, 42, 54, 66, 78)]
    # corner cones arc (the turn he fails)
    P['corner'] = [build_cone((86 + 7 * math.sin(a), -1.9 + 7 * (1 - math.cos(a)), 0))
                   for a in (0.15, 0.45, 0.75, 1.05, 1.35)]
    P['trees'] = [build_tree((x, 8.5 + (i % 3) * 2.5, 0), 0.9 + 0.15 * (i % 3))
                  for i, x in enumerate((-6, 10, 26, 44, 62, 80, 98))]
    P['clouds'] = [build_cloud((-20, 60, 42), 26),
                   build_cloud((40, 75, 55), 34),
                   build_cloud((95, 65, 46), 28)]
    P['dust'] = [ellipsoid(f"dust{i}", (0, 0, -1), (0.11, 0.09, 0.08),
                           DUST()) for i in range(14)]
    P['steam'] = [ellipsoid(f"steam{i}", (0, 0, -1), (0.09, 0.08, 0.09),
                            STEAM()) for i in range(8)]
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

# Hero root x over time (visual sprint speed, stride-matched).
# (frame, x) — launch accel to f160, cruise, corner, slide decel.
X_KEYS = [(1, 0.0), (78, 0.0), (96, 1.6), (118, 5.2), (140, 10.2),
          (160, 15.4), (234, 37.6), (320, 63.4), (383, 82.3),
          (430, 96.4), (461, 105.7), (485, 111.5), (508, 115.6),
          (540, 119.0), (575, 120.6), (640, 121.2), (790, 121.2)]

def hero_x(f):
    for (f0, x0), (f1, x1) in zip(X_KEYS, X_KEYS[1:]):
        if f0 <= f <= f1:
            t = (f - f0) / max(f1 - f0, 1)
            return x0 + (x1 - x0) * t
    return X_KEYS[-1][1]

def gait_pose(phase, amp=1.0, lean=16.0):
    """Sprint gait. phase 0..1 = full cycle (2 steps).
    Leg x negative = thigh forward. Knee bends on swing-through."""
    s = math.sin(phase * 2 * math.pi)
    c = math.cos(phase * 2 * math.pi)
    bones = {}
    for side, ph in (('L', phase), ('R', phase + 0.5)):
        a = math.sin(ph * 2 * math.pi)          # -1 back .. 1 front
        swing = max(0.0, math.cos(ph * 2 * math.pi))  # leg moving fwd
        bones[f'upperleg01.{side}'] = (-58 * amp * a, 0,
                                       -3 if side == 'L' else 3)
        bones[f'lowerleg01.{side}'] = ((14 + 86 * swing) * amp, 0, 0)
        bones[f'foot.{side}'] = ((-16 - 22 * max(0.0, -a)) * amp, 0, 0)
        # arms opposite to same-side leg, elbows bent ~90
        bones[f'upperarm01.{side}'] = (52 * amp * a, 0,
                                       -14 if side == 'L' else 14)
        bones[f'lowerarm01.{side}'] = (-78 - 26 * a * amp, 0, 0)
    bones['spine03'] = (lean, 0, 5 * s)
    bones['head'] = (-lean * 0.55, 6 * c, 0)
    bob = 0.045 * abs(math.sin(phase * 2 * math.pi)) - 0.035
    return bones, bob

START_POSE = {  # sprinter "set": hands planted, hips up, one knee down-ish
    'upperleg01.L': (-96, 0, -6), 'lowerleg01.L': (118, 0, 0),
    'foot.L': (-30, 0, 0),
    'upperleg01.R': (-38, 0, 6), 'lowerleg01.R': (96, 0, 0),
    'foot.R': (-46, 0, 0),
    'spine03': (52, 0, 0), 'head': (-30, 0, 0),
    'upperarm01.L': (58, 0, -16), 'lowerarm01.L': (-6, 0, 0),
    'upperarm01.R': (58, 0, 16), 'lowerarm01.R': (-6, 0, 0)}

def animate_hero(C, P):
    # --- Scene 1 hook: sprinter start, hands ON the ground.
    expr_lag(C, 'curious', 1)
    P_(C, 1, (0, 0, -0.60), (0, 0, 90), **START_POSE)
    P_(C, 30, (0, 0, -0.58), (0, 0, 90),
       **{**START_POSE, 'head': (-38, -14, 0)})   # glance at camera
    expr_lag(C, 'strained', 52)
    P_(C, 52, (0, 0, -0.46), (0, 0, 90),
       **{**START_POSE, 'head': (-24, 0, 0),
          'upperleg01.R': (-52, 0, 6), 'spine03': (56, 0, 0)})
    for i, f in enumerate(range(58, 78, 5)):       # tremble anticipation
        j = 0.008 if i % 2 else -0.008
        P_(C, f, (j, 0, -0.46 + abs(j)), (0, 0, 90),
           **{**START_POSE, 'head': (-24, j * 400, 0),
              'upperleg01.R': (-52, 0, 6), 'spine03': (56, 0, j * 300)})
    # --- Launch (f78 "hits"): explosive drive out of the blocks.
    expr_lag(C, 'shocked', 80)
    cowlick(C, 84, droop=0.0, spike=1.2)
    P_(C, 84, (0.55, 0, -0.30), (0, 0, 90),
       **{'upperleg01.L': (34, 0, -4), 'lowerleg01.L': (12, 0, 0),
          'foot.L': (-38, 0, 0),
          'upperleg01.R': (-84, 0, 4), 'lowerleg01.R': (96, 0, 0),
          'spine03': (44, 0, 0), 'head': (-26, 0, 0),
          'upperarm01.L': (86, 0, -18), 'lowerarm01.L': (-70, 0, 0),
          'upperarm01.R': (-38, 0, 18), 'lowerarm01.R': (-88, 0, 0)})
    # --- Sprint gait f92-460: procedural cycle, root tracks X_KEYS.
    # Facing +X = root rot_z -90 (character forward is -Y in rig space
    # as authored; verified in proofs).
    for f in range(92, 461, 2):
        t = (f - 92) / 14.0
        amp = min(1.0, 0.55 + (f - 92) / 90.0)
        lean = 24 - 8 * min(1.0, (f - 92) / 120.0)
        bones, bob = gait_pose(t % 1.0, amp, lean)
        if 234 <= f <= 300:      # glance back: no tail?!
            bones['head'] = (-6, -52, 0)
            bones['spine03'] = (lean, -18, bones['spine03'][2])
        elif 307 <= f <= 362:    # look at hands/feet: no claws?!
            bones['head'] = (26, 18, 0)
            bones['upperarm01.R'] = (64, 0, 30)
            bones['lowerarm01.R'] = (-96, 0, 0)
        P_(C, f, (hero_x(f), 0, bob), (0, 0, 90), **bones)
    expr_lag(C, 'smile', 150)
    expr_lag(C, 'worried', 236)
    expr_lag(C, 'shocked', 400)
    # --- Corner slide-out f461-508: feet go, windmill, face-plant.
    slide = [(466, 0.02, 0.02, 18), (476, 0.10, 0.10, 34),
             (486, 0.22, 0.22, 52), (496, 0.36, 0.38, 68),
             (506, 0.48, 0.52, 80)]
    for i, (f, z, y, pitch) in enumerate(slide):
        ph = i * 2.2
        P_(C, f, (hero_x(f), y, z), (pitch, 0, 90 - i * 4),
           **{'upperarm01.L': (120 + 60 * math.sin(ph), 0, -52),
              'upperarm01.R': (120 + 60 * math.sin(ph + math.pi), 0, 52),
              'lowerarm01.L': (-34 - 26 * math.cos(ph), 0, 0),
              'lowerarm01.R': (-34 + 26 * math.cos(ph), 0, 0),
              'upperleg01.L': (-52, 0, -14), 'upperleg01.R': (-30, 0, 14),
              'lowerleg01.L': (24, 0, 0), 'lowerleg01.R': (58, 0, 0),
              'spine03': (10, 0, 8 * math.sin(ph)),
              'head': (-18, 12 * math.sin(ph), 0)})
    expr_lag(C, 'strained', 510)
    # face-plant skid: prone, full ground contact, decelerating
    PRONE = {'upperleg01.L': (6, 0, -7), 'upperleg01.R': (-4, 0, 7),
             'lowerleg01.L': (18, 0, 0), 'lowerleg01.R': (30, 0, 0),
             'foot.L': (24, 0, 0), 'foot.R': (24, 0, 0),
             'spine03': (6, 0, 0), 'head': (28, 22, 0),
             'upperarm01.L': (96, 0, -58), 'lowerarm01.L': (-22, 0, 0),
             'upperarm01.R': (30, 0, 66), 'lowerarm01.R': (-38, 0, 0)}
    P_(C, 514, (hero_x(514), 0.58, 0.16), (88, 0, 86), **PRONE)
    P_(C, 545, (hero_x(545), 0.66, 0.16), (88, 0, 84),
       **{**PRONE, 'head': (20, 34, 0)})
    P_(C, 575, (hero_x(575), 0.66, 0.20), (84, 0, 84),
       **{**PRONE, 'head': (-8, 30, 0),
          'upperarm01.L': (70, 0, -50), 'lowerarm01.L': (-64, 0, 0),
          'upperarm01.R': (70, 0, 50), 'lowerarm01.R': (-64, 0, 0)})
    # --- Stagger up, overheat, collapse f590-680.
    expr_lag(C, 'worried', 592)
    P_(C, 600, (hero_x(600), 0.6, -0.34), (0, 0, 80),
       **{'upperleg01.L': (-64, 0, -10), 'upperleg01.R': (-40, 0, 10),
          'lowerleg01.L': (84, 0, 0), 'lowerleg01.R': (66, 0, 0),
          'spine03': (38, 0, 6), 'head': (16, 0, 8),
          'upperarm01.L': (44, 0, -44), 'upperarm01.R': (44, 0, 44),
          'lowerarm01.L': (-40, 0, 0), 'lowerarm01.R': (-40, 0, 0)})
    P_(C, 622, (hero_x(622), 0.55, -0.06), (0, 0, 96),
       **{'upperleg01.L': (-16, 0, -9), 'upperleg01.R': (8, 0, 9),
          'lowerleg01.L': (22, 0, 0), 'lowerleg01.R': (14, 0, 0),
          'spine03': (20, 0, -10), 'head': (22, -16, -12),
          'upperarm01.L': (18, 0, -58), 'upperarm01.R': (30, 0, 52),
          'lowerarm01.L': (-30, 0, 0), 'lowerarm01.R': (-52, 0, 0)})
    expr_lag(C, 'sleepy', 632)
    cowlick(C, 640, droop=1.1, spike=0.0)
    # collapse flat on his back, legs flop
    SUPINE = {'upperleg01.L': (-8, 0, -11), 'upperleg01.R': (4, 0, 11),
              'lowerleg01.L': (26, 0, 0), 'lowerleg01.R': (12, 0, 0),
              'foot.L': (30, 0, 0), 'foot.R': (30, 0, 0),
              'spine03': (2, 0, 0), 'head': (-6, 14, 0),
              'upperarm01.L': (12, 0, -72), 'lowerarm01.L': (-18, 0, 0),
              'upperarm01.R': (12, 0, 72), 'lowerarm01.R': (-18, 0, 0)}
    P_(C, 652, (hero_x(652), 0.5, 0.24), (-72, 0, 90),
       **{**SUPINE, 'head': (10, 20, 0)})
    P_(C, 676, (hero_x(676), 0.5, 0.18), (-88, 0, 90), **SUPINE)
    # --- Payoff: dazed grin + thumbs-up from the ground.
    expr_lag(C, 'smile', 692)
    P_(C, 700, (hero_x(700), 0.5, 0.18), (-88, 0, 90),
       **{**SUPINE, 'head': (-16, 6, 0),
          'upperarm01.R': (88, 0, 26), 'lowerarm01.R': (-24, 0, 0)})
    P_(C, 745, (hero_x(745), 0.5, 0.18), (-88, 0, 90),
       **{**SUPINE, 'head': (-18, -4, 0),
          'upperarm01.R': (96, 0, 20), 'lowerarm01.R': (-16, 0, 0),
          'upperleg01.L': (-24, 0, -11), 'lowerleg01.L': (44, 0, 0)})
    P_(C, 790, (hero_x(790), 0.5, 0.18), (-88, 0, 90),
       **{**SUPINE, 'head': (-14, 2, 0),
          'upperarm01.R': (92, 0, 22), 'lowerarm01.R': (-20, 0, 0)})
    blink(C, [40, 210, 560, 720])

    # car drives slowly; hero overtakes it around f200
    car = P['car']
    for f in (1, 200, 400, 790):
        key_loc(car, f, (8.7 + 0.115 * f, 2.9, 0.02 * math.sin(f * 0.7)))
    # dust kicked at foot strikes during sprint + slide burst
    for i, d in enumerate(P['dust']):
        f0 = 100 + i * 26
        if f0 < 460:
            x = hero_x(f0)
            for f, loc, s in ((f0, (x - 0.5, 0.15, 0.06), 0.4),
                              (f0 + 9, (x - 1.1, 0.25, 0.16), 1.15),
                              (f0 + 20, (x - 1.7, 0.3, 0.3), 0.01)):
                key_loc(d, f, loc)
                key_scale(d, f, (s, s, s * 0.8))
        key_scale(d, 1, (0.01, 0.01, 0.01))
        key_loc(d, 1, (0, 0, -1))
    for i, d in enumerate(P['dust'][:10]):
        ang = i / 10 * 2 * math.pi
        cx, cy = hero_x(520), 0.6
        for f, r, z, s in ((510, 0.3, 0.08, 0.01), (526, 0.95, 0.2, 1.5),
                           (552, 1.35, 0.38, 1.1), (584, 1.5, 0.55, 0.01)):
            key_loc(d, f, (cx + r * math.cos(ang),
                           cy + r * math.sin(ang) * 0.7, z))
            key_scale(d, f, (s, s, s * 0.8))
    # steam puffs off his head while overheating
    for i, s_obj in enumerate(P['steam']):
        f0 = 596 + i * 11
        x = hero_x(f0)
        for f, loc, s in ((f0, (x, 0.55, 1.7), 0.18),
                          (f0 + 16, (x - 0.15, 0.5, 2.0), 0.65),
                          (f0 + 30, (x - 0.3, 0.45, 2.5), 0.01)):
            key_loc(s_obj, f, loc)
            key_scale(s_obj, f, (s, s, s))
        key_scale(s_obj, 1, (0.01, 0.01, 0.01))
        key_loc(s_obj, 1, (0, 0, -1))
    for i, cl in enumerate(P['clouds']):
        x0, y0, z0 = cl.location
        key_loc(cl, 1, (x0, y0, z0))
        key_loc(cl, 790, (x0 + (7 if i % 2 else -6), y0, z0))

def animate_camera(cam, tgt):
    # Scene 1 hook: push-in on start pose.
    cam_key(cam, tgt, 1, (2.6, -4.6, 1.5), (0.1, 0, 0.55), 50)
    cam_key(cam, tgt, 52, (1.9, -3.4, 1.15), (0.1, 0, 0.5), 58)
    cam_key(cam, tgt, 77, (1.6, -2.9, 1.0), (0.15, 0, 0.5), 64)
    # Dense tracking keys glued to hero x (sparse keys lost him).
    # (frame, cam_dx, cam_y, cam_z, tgt_dx, tgt_y, tgt_z, lens)
    track = [(92, 2.0, -6.2, 1.4, 0.0, 0.0, 0.95, 50),
             (150, 1.4, -6.8, 1.35, 0.2, 0.3, 0.95, 56),
             (234, 1.2, -6.4, 1.35, 0.2, 0.3, 0.95, 62),
             (320, 1.2, -7.0, 1.35, 0.2, 0.3, 0.95, 54),
             (383, 1.4, -7.2, 1.45, 0.4, 0.3, 0.9, 50),
             (384, 3.0, -9.5, 2.6, 1.2, 0.4, 0.8, 44),
             (440, 2.0, -7.5, 1.9, 0.4, 0.3, 0.85, 52),
             (500, 2.2, -6.6, 1.5, 0.7, 0.45, 0.6, 56),
             (545, 2.4, -6.0, 1.35, 0.8, 0.6, 0.4, 58),
             (600, 2.2, -6.2, 1.6, 0.2, 0.55, 0.75, 54),
             (660, 1.2, -5.8, 1.45, -0.8, 0.5, 0.35, 56),
             (790, 0.8, -4.8, 1.2, -0.8, 0.5, 0.35, 62)]
    def lerp_track(f):
        for a, b in zip(track, track[1:]):
            if a[0] <= f <= b[0]:
                if b[0] - a[0] <= 1:
                    return b[1:]
                t = (f - a[0]) / (b[0] - a[0])
                return tuple(a[i] + (b[i] - a[i]) * t for i in range(1, 8))
        return track[-1][1:]
    for f in range(84, 791, 4):
        dx, cy, cz, tdx, ty, tz, lens = lerp_track(f)
        cam_key(cam, tgt, f, (hero_x(f) + dx, cy, cz),
                (hero_x(f) + tdx, ty, tz), lens)

def animate(cam, tgt, C, P):
    animate_hero(C, P)
    animate_camera(cam, tgt)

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
