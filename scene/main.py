"""
Hero falls through a tunnel in a stylised Earth cross-section, tumbles
weightless at the centre, pops out upside down, misses the edge, and
Shot frames updated from measured VO timings (assembly/shot_frames.json).
"""
import bpy
import sys
import os
import math
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from world import clear_scene, backdrop, studio_lights, camera, render_settings
from helpers import mat, ellipsoid, empty
from character import (build_hero, build_npc, expression2, pose_bones,
                        root_key, head_squash, RELAXED)
from props import (rounded_box, cylinder, cone, torus, text_3d,
                   key_loc, key_rot, key_scale)

FPS = 30
TOTAL_FRAMES = 928
SHOTS = [1, 88, 145, 225, 330, 479, 529, 625, 690, 738]
END = TOTAL_FRAMES

def shot_range(i):
    start = SHOTS[i - 1]
    end = (SHOTS[i] - 1) if i < len(SHOTS) else END
    return start, end

def show(obj, first, last):
    for f, hidden in ((1, first > 1), (first, False), (last + 1, True)):
        if f > END + 1:
            continue
        obj.hide_render = hidden
        obj.hide_viewport = hidden
        obj.keyframe_insert("hide_render", frame=f)
        obj.keyframe_insert("hide_viewport", frame=f)
    obj.hide_render = first > 1
    obj.hide_viewport = first > 1

def show_group(objs, first, last):
    for o in objs:
        if o:
            show(o, first, last)

def all_children(obj):
    out = [obj]
    for c in obj.children:
        out += all_children(c)
    return out

def cam_key(cam, tgt, frame, loc, target, lens=None):
    cam.location = loc
    cam.keyframe_insert("location", frame=frame)
    tgt.location = target
    tgt.keyframe_insert("location", frame=frame)
    if lens:
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=frame)

WHITE = lambda: mat("white", (0.96, 0.97, 0.98), 0.5, 0.1)
DARK = lambda: mat("dark", (0.10, 0.12, 0.18), 0.55, 0.1)
OCEAN = lambda: mat("ocean", (0.10, 0.42, 0.85), 0.38, 0.2)
LAND = lambda: mat("land", (0.22, 0.68, 0.32), 0.55, 0.15)
MANTLE = lambda: mat("mantle", (0.85, 0.32, 0.10), 0.5, 0.3, (0.7, 0.2, 0.05))
CORE = lambda: mat("core", (0.98, 0.62, 0.12), 0.4, 0.4, (0.9, 0.45, 0.05))
INNER = lambda: mat("inner", (1.0, 0.85, 0.30), 0.35, 0.4, (1.0, 0.7, 0.15))
TUNNEL = lambda: mat("tunnel", (0.08, 0.09, 0.16), 0.8, 0.0)
RIM = lambda: mat("rim", (0.98, 0.78, 0.15), 0.5, 0.2)
ROCK = lambda: mat("rock", (0.45, 0.34, 0.26), 0.8, 0.05)

def make_earth(name, loc, radius=1.42):
    """Layered cross-section: flattened clay spheres, tunnel slot."""
    g = empty(name, loc)
    layers = [(radius, OCEAN(), 0.30), (radius * 0.74, MANTLE(), 0.34),
              (radius * 0.48, CORE(), 0.38), (radius * 0.27, INNER(), 0.42)]
    parts = []
    for i, (r, m, d) in enumerate(layers):
        parts.append(ellipsoid(f"{name}_layer{i}", (0, 0.05 - 0.045 * i, 0),
                               (r, d / 2, r), m, parent=g))
    # continent blobs hugging the crust ring
    for i, (a, rr, s) in enumerate([(40, 0.87, 0.20), (105, 0.90, 0.16),
                                    (155, 0.86, 0.23), (220, 0.89, 0.18),
                                    (290, 0.87, 0.21), (335, 0.91, 0.15)]):
        ar = math.radians(a)
        parts.append(ellipsoid(
            f"{name}_land{i}",
            (radius * rr * 0.94 * math.cos(ar), -0.13, radius * rr * 0.94 * math.sin(ar)),
            (s * 0.85, 0.05, s * 0.64), LAND(), parent=g))
    # tunnel slot + rims top/bottom
    parts.append(rounded_box(f"{name}_tunnel", (0, -0.32, 0),
                             (0.36, 0.10, radius * 2.0), TUNNEL(),
                             bevel=0.05, parent=g))
    for sz in (-1, 1):
        parts.append(torus(f"{name}_rim{sz}", (0, -0.38, sz * radius * 0.97),
                           0.21, 0.05, RIM(), parent=g,
                           rot=(math.radians(90), 0, 0)))
    return g, parts

def counter_display(name, loc, values, board_w=1.38, text_size=0.30):
    g = empty(name, loc)
    board = rounded_box(name + "_board", (0, 0.06, 0), (board_w, 0.10, 0.60),
                        DARK(), bevel=0.05, parent=g)
    texts = []
    for i, v in enumerate(values):
        t = text_3d(f"{name}_val{i}", v, (0, -0.02, 0), text_size, WHITE(),
                    parent=g)
        approx_w = len(v) * text_size * 0.60
        if approx_w > board_w - 0.18:
            t.scale.x = (board_w - 0.18) / approx_w
        texts.append(t)
    return g, [board], texts

def spin_values(texts, frames, end):
    for i, t in enumerate(texts):
        first = frames[i]
        last = frames[i + 1] - 1 if i + 1 < len(frames) else end
        show(t, first, last)

def build():
    clear_scene()
    backdrop()
    studio_lights()
    cam, tgt = camera(loc=(0.2, -4.6, 1.7), target=(0, 0, 1.2), lens=52)
    C = build_hero()
    N = build_npc(female=True)

    earth_g, earth_parts = make_earth("earth", (0.62, 0.85, 1.58), 1.42)
    # ground hole for pop-out shots: rock disc + dark hole + rim
    hole_g = empty("hole", (0.35, 0.15, 0.02))
    hole_parts = [
        cylinder("hole_rock", (0, 0, 0), 0.85, 0.10, ROCK(), parent=hole_g,
                 vertices=44),
        cylinder("hole_dark", (0, 0, 0.045), 0.42, 0.05, TUNNEL(),
                 parent=hole_g, vertices=40),
        torus("hole_rim", (0, 0, 0.08), 0.44, 0.06, RIM(), parent=hole_g),
    ]
    for i in range(7):
        a = i * 0.9 + 0.4
        hole_parts.append(ellipsoid(
            f"pebble{i}", (0.72 * math.cos(a), 0.72 * math.sin(a), 0.07),
            (0.09, 0.08, 0.06), ROCK(), parent=hole_g))

    # speed counter (shots 4 and 6 reuse with different values via 2 boards)
    spd4, spd4_board, spd4_texts = counter_display(
        "spd4", (-0.30, 0.55, 2.62),
        ["2,000", "12,000", "24,000", "35,000 km/h"])
    spd6, spd6_board, spd6_texts = counter_display(
        "spd6", (-0.30, 0.55, 2.62),
        ["35,000", "22,000", "9,000", "0 km/h"])

    # speed streaks around the tunnel (shots 3-4, 6)
    streaks = []
    for i in range(14):
        x = 0.62 + (-0.85 + (i % 7) * 0.28)
        z = 0.35 + (i // 7) * 1.9 + (i % 3) * 0.35
        s = rounded_box(f"streak{i}", (x, 0.35, z), (0.02, 0.02, 0.38),
                        WHITE(), bevel=0.015)
        streaks.append(s)

    # centre core glow sphere + floating dust (shot 5)
    core_g = empty("core_glow", (0.15, 0.95, 1.55))
    core_parts = [ellipsoid("core_big", (0, 0.25, 0), (1.02, 0.45, 1.02),
                            CORE(), parent=core_g),
                  ellipsoid("core_hot", (0, -0.10, 0), (0.58, 0.30, 0.58),
                            INNER(), parent=core_g)]
    dust = []
    for i in range(16):
        a = i * 2.4
        r = 0.9 + (i % 4) * 0.28
        dust.append(ellipsoid(
            f"dust{i}", (0.15 + r * math.cos(a), 0.25,
                         1.55 + r * 0.72 * math.sin(a)),
            (0.035, 0.035, 0.035), WHITE()))

    string = cylinder("yoyo_string", (0.62, 0.45, 3.62), 0.016, 1.1,
                      DARK(), vertices=12)
    tally_g, tally_board, tally_texts = counter_display(
        "tally10", (-0.60, 0.55, 2.62), ["1", "2", "3", "4"],
        board_w=0.85, text_size=0.36)

    P = dict(earth=earth_g, earth_parts=earth_parts, hole=hole_parts,
             spd4_board=spd4_board, spd4_texts=spd4_texts,
             spd6_board=spd6_board, spd6_texts=spd6_texts,
             streaks=streaks, core=core_parts, dust=dust,
             string=[string], tally_board=tally_board,
             tally_texts=tally_texts)
    return cam, tgt, C, N, P

def npc_objects(N):
    return [N[k] for k in ('body', 'rig', 'eyes', 'brows', 'teeth', 'hair',
                           'suit', 'shoes') if N.get(k)]

def P_(C, frame, loc, rot=(0, 0, 0), **bones):
    merged = dict(RELAXED)
    merged.update(bones)
    pose_bones(C, frame, merged)
    root_key(C, frame, loc, rot)

ARMS_UP = {'upperarm01.R': (150, 0, 26), 'lowerarm01.R': (-24, 0, 0),
           'upperarm01.L': (150, 0, -26), 'lowerarm01.L': (-24, 0, 0)}
ARMS_OUT = {'upperarm01.R': (55, 0, 62), 'lowerarm01.R': (-30, 0, 0),
            'upperarm01.L': (55, 0, -62), 'lowerarm01.L': (-30, 0, 0)}

def animate(cam, tgt, C, N, P):
    S = [shot_range(i) for i in range(1, 11)]

    show_group(P['earth_parts'], S[0][0], S[3][1])
    # earth returns shots 6 and 10 (second window via re-key: use two groups
    # trick — instead keep earth visible 6..10 except core shot handled by
    # camera framing; simpler: visible all except shot 5)
    show_group(P['hole'], S[6][0], S[8][1])
    show_group(P['spd4_board'], *S[3])
    show_group(P['spd6_board'], *S[5])
    show_group(P['streaks'], S[2][0], S[3][1])
    show_group(P['core'], *S[4])
    show_group(P['dust'], *S[4])
    show_group(P['string'], *S[9])
    show_group(P['tally_board'], *S[9])
    show_group(npc_objects(N), S[6][0], END)
    # earth second/third windows: overwrite keys by adding explicit keys
    for o in P['earth_parts']:
        for f, hidden in ((S[4][0], True), (S[5][0], False),
                          (S[6][0], True), (S[9][0], False)):
            o.hide_render = hidden
            o.hide_viewport = hidden
            o.keyframe_insert("hide_render", frame=f)
            o.keyframe_insert("hide_viewport", frame=f)
    # streaks again in shot 6
    for o in P['streaks']:
        for f, hidden in ((S[5][0], False), (S[5][1] + 1, True)):
            o.hide_render = hidden
            o.hide_viewport = hidden
            o.keyframe_insert("hide_render", frame=f)
            o.keyframe_insert("hide_viewport", frame=f)

    spin_values(P['spd4_texts'],
                [S[3][0], S[3][0] + 28, S[3][0] + 56, S[3][0] + 82], S[3][1])
    spin_values(P['spd6_texts'],
                [S[5][0], S[5][0] + 16, S[5][0] + 30, S[5][0] + 42], S[5][1])
    spin_values(P['tally_texts'],
                [S[9][0] + 10, S[9][0] + 62, S[9][0] + 114, S[9][0] + 162], END)

    # streaks stream upward (falling illusion), looped
    for i, s in enumerate(P['streaks']):
        x, y, z0 = s.location
        for base in (S[2][0], S[5][0]):
            f = base + (i * 7) % 40
            while f < base + 150:
                key_loc(s, f, (x, y, 0.25))
                key_loc(s, min(f + 26, END), (x, y, 3.15))
                f += 30

    # core pulse (shot 5)
    for f in range(S[4][0], S[4][1] + 1, 24):
        key_scale(P['core'][1], f, 1.0)
        key_scale(P['core'][1], min(f + 12, END), 1.09)
    for i, d in enumerate(P['dust']):
        x, y, z = d.location
        key_loc(d, S[4][0], (x, y, z))
        key_loc(d, S[4][1], (x + 0.10 * math.sin(i), y, z + 0.16))

    animate_hero(C, S)
    animate_npc(N, S)
    animate_camera(cam, tgt, S)

def animate_hero(C, S):
    # Shot 1: beside Earth, peers into tunnel, points, confident smile.
    P_(C, S[0][0], (-0.62, -0.15, 0), (0, 0, -14),
       **{'upperarm01.L': (12, 0, -84), 'lowerarm01.L': (-10, 0, 0),
          'head': (10, -22, 0), 'spine03': (6, 0, -4)})
    expression2(C, 'smile', S[0][0])
    P_(C, S[0][0] + 55, (-0.62, -0.15, 0), (0, 0, -14),
       **{'upperarm01.L': (18, 0, -88), 'lowerarm01.L': (-18, 0, 0),
          'head': (16, -26, 6), 'spine03': (10, 0, -4)})
    expression2(C, 'curious', S[0][0] + 58)
    kb = C['tuft'].data.shape_keys.key_blocks
    for f, v in ((S[0][0] + 62, 0.35), (S[0][0] + 70, 0.05),
                 (S[0][0] + 78, 0.35), (S[0][0] + 88, 0.10)):
        kb['droop'].value = v
        kb['droop'].keyframe_insert("value", frame=f)
    P_(C, S[0][1], (-0.52, -0.15, 0.06), (0, 0, -10),
       **{'upperarm01.R': (110, 0, 30), 'lowerarm01.R': (-30, 0, 0),
          'upperarm01.L': (60, 0, -40), 'lowerarm01.L': (-30, 0, 0),
          'upperleg01.R': (24, 0, -4), 'lowerleg01.R': (-30, 0, 0),
          'head': (8, -18, 0)})
    expression2(C, 'curious', S[0][1])

    # Shot 2: centre, wagging finger "nope", arms crossed at end.
    P_(C, S[1][0], (-0.55, -0.2, 0), (0, 0, 6),
       **{'upperarm01.R': (78, 0, 30), 'lowerarm01.R': (-52, 0, 0),
          'wrist.R': (0, 0, 26), 'head': (0, 14, -6)})
    expression2(C, 'smile', S[1][0] + 4)
    for f, wz in ((S[1][0] + 14, -30), (S[1][0] + 22, 30),
                  (S[1][0] + 30, -30), (S[1][0] + 38, 30)):
        P_(C, f, (-0.55, -0.2, 0), (0, 0, 6),
           **{'upperarm01.R': (78, 0, 30), 'lowerarm01.R': (-52, 0, 0),
              'wrist.R': (0, 0, wz), 'head': (0, -wz // 3, -6)})
    P_(C, S[1][1], (-0.55, -0.2, 0), (0, 0, 4),
       **{'upperarm01.R': (36, 0, -24), 'lowerarm01.R': (-96, 0, 0),
          'upperarm01.L': (36, 0, 24), 'lowerarm01.L': (-96, 0, 0),
          'head': (-6, 0, 8), 'spine03': (-4, 0, 0)})
    expression2(C, 'smile', S[1][1])

    # Shot 3: falling in tunnel, arms up, accelerating downward loop.
    for f, z in ((S[2][0], 1.55), (S[2][0] + 42, 0.55),
                 (S[2][0] + 46, 1.65), (S[2][0] + 80, 0.45),
                 (S[2][0] + 84, 1.70), (S[2][1], 0.35)):
        P_(C, f, (0.62, 0.30, z), (0, 0, 0),
           **dict(ARMS_UP, **{'head': (-12, 0, 0), 'spine03': (-6, 0, 0),
                              'upperleg01.R': (14, 0, -6),
                              'lowerleg01.R': (-22, 0, 0),
                              'upperleg01.L': (-8, 0, 6),
                              'lowerleg01.L': (-12, 0, 0)}))
    expression2(C, 'curious', S[2][0] + 6)
    expression2(C, 'shocked', S[2][0] + 48)
    head_squash(C, S[2][0] + 46, 1.0, 1.0)
    head_squash(C, S[2][0] + 54, 0.90, 1.16)
    head_squash(C, S[2][0] + 66, 1.0, 1.0)
    expression2(C, 'shocked', S[2][1])

    # Shot 4: faster fall, counter climbs, full cartoon take, cheeks flap.
    for f, z in ((S[3][0], 1.70), (S[3][0] + 30, 0.30),
                 (S[3][0] + 34, 1.75), (S[3][0] + 62, 0.25),
                 (S[3][0] + 66, 1.75), (S[3][1], 0.45)):
        P_(C, f, (0.62, 0.30, z), (0, 0, 0),
           **dict(ARMS_OUT, **{'head': (-16, 0, 0), 'spine03': (-8, 0, 0),
                               'upperleg01.R': (20, 0, -10),
                               'lowerleg01.R': (-30, 0, 0),
                               'upperleg01.L': (-14, 0, 10),
                               'lowerleg01.L': (-18, 0, 0)}))
    expression2(C, 'shocked', S[3][0] + 4)
    expression2(C, 'shocked', S[3][1])

    # Shot 5: centre — slow weightless tumble 0->180 (flip), serene.
    for f, ry, x, z in ((S[4][0], 0, -0.15, 0.63), (S[4][0] + 45, 55, -0.86, 1.00),
                        (S[4][0] + 90, 120, -0.90, 1.94), (S[4][1], 180, -0.15, 2.37)):
        P_(C, f, (x, 0.05, z), (0, ry, 0),
           **{'upperarm01.R': (70, 0, 55), 'lowerarm01.R': (-38, 0, 0),
              'upperarm01.L': (40, 0, -70), 'lowerarm01.L': (-55, 0, 0),
              'upperleg01.R': (26, 0, -8), 'lowerleg01.R': (-42, 0, 0),
              'upperleg01.L': (-10, 0, 8), 'lowerleg01.L': (-24, 0, 0),
              'head': (-6, 10, 8)})
    expression2(C, 'shocked', S[4][0] + 4)
    expression2(C, 'smile', S[4][0] + 52)
    expression2(C, 'smile', S[4][1])

    # Shot 6: inverted, rising and slowing through tunnel.
    for f, z in ((S[5][0], 2.37), (S[5][0] + 20, 2.78),
                 (S[5][0] + 38, 3.08), (S[5][1], 3.22)):
        P_(C, f, (0.62, 0.30, z), (0, 180, 0),
           **dict(ARMS_OUT, **{'head': (10, 0, 0),
                               'upperleg01.R': (16, 0, -8),
                               'lowerleg01.R': (-26, 0, 0)}))
    expression2(C, 'curious', S[5][0] + 8)
    expression2(C, 'worried', S[5][1] - 16)
    expression2(C, 'worried', S[5][1])

    # Shot 7: pops out upside down above hole, shocked, gap tooth.
    P_(C, S[6][0], (0.35, 0.05, 1.35), (0, 180, 0),
       **dict(ARMS_UP, **{'head': (-10, 0, 0)}))
    P_(C, S[6][0] + 20, (0.35, 0.05, 2.42), (0, 180, 0),
       **dict(ARMS_OUT, **{'head': (-14, 0, 0),
                           'upperleg01.R': (22, 0, -10),
                           'lowerleg01.R': (-36, 0, 0),
                           'upperleg01.L': (-12, 0, 10),
                           'lowerleg01.L': (-20, 0, 0)}))
    expression2(C, 'shocked', S[6][0] + 18)
    head_squash(C, S[6][0] + 16, 1.12, 0.88)
    head_squash(C, S[6][0] + 24, 0.90, 1.16)
    head_squash(C, S[6][0] + 36, 1.0, 1.0)
    P_(C, S[6][1], (0.35, 0.05, 2.22), (0, 180, 0),
       **dict(ARMS_OUT, **{'head': (-8, 16, 0)}))
    expression2(C, 'shocked', S[6][1])

    # Shot 8: scrabbles for the rim, fingertips miss.
    for f, x, z in ((S[7][0], 0.35, 2.22), (S[7][0] + 24, 0.62, 2.08),
                    (S[7][0] + 46, 0.78, 1.92), (S[7][1], 0.72, 1.80)):
        P_(C, f, (x, 0.05, z), (0, 180, 0),
           **{'upperarm01.R': (165, 0, 18), 'lowerarm01.R': (-14, 0, 0),
              'upperarm01.L': (150, 0, -30), 'lowerarm01.L': (-34, 0, 0),
              'head': (14, -18, 0), 'spine03': (8, 0, 0)})
    expression2(C, 'strained', S[7][0] + 10)
    expression2(C, 'worried', S[7][1] - 12)
    expression2(C, 'worried', S[7][1])

    # Shot 9: falls straight back in.
    P_(C, S[8][0], (0.55, 0.05, 1.82), (0, 180, 0),
       **dict(ARMS_UP, **{'head': (-12, 0, 0)}))
    expression2(C, 'shocked', S[8][0] + 4)
    P_(C, S[8][0] + 26, (0.40, 0.08, 0.95), (0, 180, 0),
       **dict(ARMS_UP, **{'head': (-16, 0, 0)}))
    P_(C, S[8][1], (0.38, 0.10, -0.35), (0, 180, 0),
       **dict(ARMS_UP, **{'head': (-16, 0, 0)}))
    expression2(C, 'shocked', S[8][1])

    keys = [(S[9][0], 2.78, 180), (S[9][0] + 34, 1.72, 180),
            (S[9][0] + 68, 2.82, 180), (S[9][0] + 102, 1.72, 180),
            (S[9][0] + 136, 2.82, 180), (S[9][0] + 166, 1.78, 180),
            (END, 2.74, 180)]
    for f, z, ry in keys:
        P_(C, f, (0.62, 0.28, z), (0, ry, 0),
           **dict(ARMS_OUT, **{'head': (6, 18, 10),
                               'upperleg01.R': (18, 0, -8),
                               'lowerleg01.R': (-30, 0, 0)}))
    expression2(C, 'worried', S[9][0] + 6)
    expression2(C, 'strained', S[9][0] + 102)
    expression2(C, 'worried', END)

    for f in (60, 200, 380, 560, 700, 860):
        kb = C['body'].data.shape_keys.key_blocks
        for unit in ('eye-left-closure', 'eye-right-closure'):
            if unit in kb:
                for ff, v in ((f - 3, 0.0), (f, 1.0), (f + 3, 0.0)):
                    kb[unit].value = v
                    kb[unit].keyframe_insert("value", frame=ff)

def animate_npc(N, S):
    # Female NPC: waves at pop-out, reaches during grab, shrugs, counts.
    for f in range(S[6][0], S[6][1] + 1, 16):
        P_(N, f, (1.35, -0.05, 0), (0, 0, 16),
           **{'upperarm01.L': (0, 0, 92), 'lowerarm01.L': (-18, 0, 24),
              'head': (-10, -14, 0)})
        P_(N, min(f + 8, S[6][1]), (1.35, -0.05, 0), (0, 0, 16),
           **{'upperarm01.L': (0, 0, 92), 'lowerarm01.L': (-18, 0, -24),
              'head': (-10, -14, 0)})
    expression2(N, 'smile', S[6][0] + 8)
    P_(N, S[7][0], (1.30, -0.05, 0), (0, 0, 14),
       **{'upperarm01.R': (14, 0, 84), 'lowerarm01.R': (-12, 0, 0),
          'upperarm01.L': (40, 0, -48), 'lowerarm01.L': (-34, 0, 0),
          'head': (-14, -16, 0), 'spine03': (-6, 0, 6)})
    expression2(N, 'worried', S[7][0] + 10)
    P_(N, S[7][1], (1.28, -0.05, 0), (0, 0, 12),
       **{'upperarm01.R': (20, 0, 88), 'lowerarm01.R': (-8, 0, 0),
          'head': (-16, -14, 0)})
    expression2(N, 'worried', S[7][1])
    # shrug as he falls back
    P_(N, S[8][0], (1.30, -0.05, 0), (0, 0, 8),
       **{'upperarm01.L': (38, 0, 52), 'lowerarm01.L': (-64, 0, 0),
          'upperarm01.R': (38, 0, -52), 'lowerarm01.R': (-64, 0, 0),
          'head': (6, -10, 10)})
    expression2(N, 'worried', S[8][0] + 8)
    P_(N, S[8][1], (1.30, -0.05, 0), (0, 0, 8),
       **{'upperarm01.L': (38, 0, 52), 'lowerarm01.L': (-64, 0, 0),
          'upperarm01.R': (38, 0, -52), 'lowerarm01.R': (-64, 0, 0),
          'head': (10, -6, 12)})
    # counting passes on fingers (shot 10), Earth behind
    for i, f in enumerate((S[9][0] + 12, S[9][0] + 64, S[9][0] + 116,
                           S[9][0] + 164)):
        P_(N, f, (-0.74, -0.15, 0), (0, 0, -12),
           **{'upperarm01.R': (72, 0, 26), 'lowerarm01.R': (-58, 0, 0),
              'wrist.R': (0, 0, -14 - i * 8), 'head': (-8, 16, 0)})
        expression2(N, 'curious' if i < 3 else 'smile', f + 4)
    P_(N, END, (-0.74, -0.15, 0), (0, 0, -12),
       **{'upperarm01.R': (72, 0, 26), 'lowerarm01.R': (-58, 0, 0),
          'head': (-6, 14, 6)})
    expression2(N, 'smile', END)

def animate_camera(cam, tgt, S):
    shots_cam = [
        ((0.05, -5.9, 1.90), (0.10, 0.2, 1.35), (-0.02, -5.2, 1.82), (0.05, 0.2, 1.32), 50),
        ((-0.15, -4.4, 1.70), (-0.35, 0.1, 1.25), (-0.05, -3.9, 1.65), (-0.45, 0.1, 1.30), 54),
        ((0.35, -5.4, 1.90), (0.45, 0.4, 1.45), (0.25, -4.9, 1.80), (0.50, 0.4, 1.35), 50),
        ((0.15, -4.7, 1.85), (0.35, 0.4, 1.45), (0.05, -4.2, 1.78), (0.42, 0.4, 1.40), 52),
        ((-0.30, -5.1, 1.85), (-0.05, 0.2, 1.40), (-0.05, -4.6, 1.78), (-0.05, 0.2, 1.42), 52),
        ((0.30, -5.3, 1.90), (0.45, 0.4, 1.40), (0.20, -4.8, 1.82), (0.50, 0.4, 1.45), 50),
        ((0.55, -5.0, 1.95), (0.55, 0.1, 1.25), (0.40, -4.5, 1.88), (0.55, 0.1, 1.32), 50),
        ((0.45, -4.6, 1.85), (0.60, 0.1, 1.20), (0.35, -4.1, 1.80), (0.62, 0.1, 1.15), 52),
        ((0.40, -4.8, 1.80), (0.55, 0.1, 1.05), (0.30, -4.4, 1.72), (0.55, 0.1, 0.95), 50),
        ((0.05, -6.3, 2.05), (0.15, 0.3, 1.48), (-0.02, -5.7, 1.98), (0.15, 0.3, 1.45), 48),
    ]
    for i, (a, b) in enumerate(S):
        sl, st, el, et, lens = shots_cam[i]
        cam_key(cam, tgt, a, sl, st, lens)
        cam_key(cam, tgt, b, el, et, lens)

def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=TOTAL_FRAMES)
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--out", default="frames")
    ap.add_argument("--res", type=int, default=1080)
    ap.add_argument("--proof", default="")
    args = ap.parse_args(argv)

    cam, tgt, C, N, P = build()
    animate(cam, tgt, C, N, P)
    render_settings(args.res, int(args.res * 16 / 9), samples=args.samples,
                    fps=FPS, frame_end=TOTAL_FRAMES)
    sc = bpy.context.scene
    sc.cycles.seed = 0
    sc.cycles.use_animated_seed = False
    os.makedirs(args.out, exist_ok=True)
    if args.proof:
        for f in [int(x) for x in args.proof.split(",") if x]:
            sc.frame_set(f)
            sc.render.filepath = os.path.join(args.out, f"proof_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
            print(f"proof frame {f} done", flush=True)
        return
    sc.frame_start = args.start
    sc.frame_end = args.end
    sc.render.filepath = os.path.join(args.out, "frame_")
    sc.render.use_file_extension = True
    bpy.ops.render.render(animation=True)
    print(f"rendered {args.start}-{args.end}", flush=True)

if __name__ == "__main__":
    main()
