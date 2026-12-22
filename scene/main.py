"""
One day on a sulphuric planet.
Planetary scale throughout: vast curved horizon, layered sulphuric
cloud decks, giant sun disc, oversized props; hero tiny in wide shots.
Human movement: easing, anticipation, follow-through, idle breathing,
weight shifts, cowlick lag. Shot frames from measured VO timings.
"""
import bpy
import sys
import os
import math
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from world import clear_scene, sulphur_sky, sulphur_lights, camera, render_settings
from helpers import mat, ellipsoid, empty
from character import (build_hero, build_npc, expression2, pose_bones,
                       root_key, head_squash, RELAXED, TUFT_STATES)
from props import (rounded_box, cylinder, cone, torus, text_3d,
                   key_loc, key_rot, key_scale)

FPS = 30
TOTAL_FRAMES = 1080
# shot starts from VO word timings (atempo 1.16): What/First/Second/
# But/So/And(heat)/acid/pressure/Happy
SHOTS = [1, 96, 245, 423, 629, 717, 859, 894, 1000]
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

def cam_key(cam, tgt, frame, loc, target, lens=None):
    cam.location = loc
    cam.keyframe_insert("location", frame=frame)
    tgt.location = target
    tgt.keyframe_insert("location", frame=frame)
    if lens:
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=frame)

def emissive(name, color, strength=2.2):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    lin = tuple(c ** 2.2 for c in color)
    bsdf.inputs["Base Color"].default_value = (*lin, 1.0)
    bsdf.inputs["Emission Color"].default_value = (*lin, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    bsdf.inputs["Roughness"].default_value = 0.5
    return m

WHITE = lambda: mat("white", (0.97, 0.96, 0.92), 0.5, 0.1)
DARK = lambda: mat("dark", (0.14, 0.10, 0.08), 0.55, 0.1)
ROCK = lambda: mat("vrock", (0.55, 0.36, 0.20), 0.85, 0.03)
ROCK_D = lambda: mat("vrock_d", (0.38, 0.24, 0.14), 0.9, 0.02)
ROCK_FAR = lambda: mat("vrock_far", (0.90, 0.64, 0.37), 0.95, 0.0)
GROUND = lambda: mat("vground", (0.88, 0.60, 0.32), 0.92, 0.02)
CLOUD = lambda: mat("vcloud", (1.0, 0.89, 0.62), 0.95, 0.05)
CLOUD_D = lambda: mat("vcloud_d", (0.97, 0.74, 0.42), 0.95, 0.05)
SUN_M = lambda: emissive("vsun", (1.0, 0.78, 0.32), 3.2)
LAVA = lambda: emissive("vlava", (1.0, 0.40, 0.07), 1.6)
ACID = lambda: emissive("vacid", (0.60, 0.95, 0.28), 1.1)
RED = lambda: mat("vred", (0.92, 0.16, 0.12), 0.4, 0.15)
CREAM = lambda: mat("vcream", (0.99, 0.92, 0.78), 0.55, 0.2)
PINK = lambda: mat("vpink", (0.96, 0.45, 0.62), 0.5, 0.2)
CHOCO = lambda: mat("vchoco", (0.36, 0.20, 0.12), 0.55, 0.15)
TEAL = lambda: mat("vteal", (0.05, 0.45, 0.50), 0.5, 0.15)

# ------------------------------------------------------------------ build

def build():
    clear_scene()
    sulphur_sky()
    sulphur_lights()
    cam, tgt = camera(loc=(1.5, -13.0, 3.2), target=(0, 0, 1.4), lens=42)
    C = build_hero()
    N = build_npc(female=True)
    P = {}

    # ---- planetary ground: giant sphere, surface curving away
    ground = ellipsoid("ground", (0, 26, -79.55), (85, 85, 80), GROUND(),
                       subdiv=1)
    # noise bump on ground so light plays across the plain
    nt = ground.data.materials[0].node_tree
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 5.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.35
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"],
                 nt.nodes["Principled BSDF"].inputs["Normal"])
    P['ground'] = [ground]

    # ---- distant volcanoes + spires (huge, hazed by distance colour)
    far = []
    for i, (x, y, r, h) in enumerate([(-17, 30, 7.5, 6.5), (14, 34, 9, 8),
                                      (-6, 40, 11, 9.5), (24, 26, 5.5, 4.6),
                                      (-26, 24, 6, 5.2), (5, 44, 13, 11)]):
        v = cone(f"volcano{i}", (x, y, h / 2 - 0.4), r, r * 0.22, h,
                 ROCK_FAR())
        v.modifiers.clear()
        far.append(v)
        far.append(ellipsoid(f"vtop{i}", (x, y, h - 0.35),
                             (r * 0.20, r * 0.20, 0.28), LAVA()))
    for i, (x, y, h) in enumerate([(-8.5, 13, 3.4), (9.5, 15, 4.2),
                                   (-13, 18, 5.0), (16, 19, 5.6)]):
        sp = cone(f"spire{i}", (x, y, h / 2 - 0.2), 1.15, 0.12, h,
                  ROCK_D())
        sp.modifiers.clear()
        far.append(sp)
    P['far'] = far

    # ---- mid rocks + lava cracks near hero (still big vs him)
    mid = []
    for i, (x, y, s) in enumerate([(-3.4, 2.6, 0.85), (3.8, 3.4, 1.1),
                                   (-5.2, 5.5, 1.5), (6.0, 6.5, 1.8),
                                   (2.6, 1.8, 0.45), (-2.2, 1.4, 0.38)]):
        mid.append(ellipsoid(f"rock{i}", (x, y, s * 0.42),
                             (s, s * 0.8, s * 0.62), ROCK()))
    for i, (x, y, rz, ln) in enumerate([(-1.8, 2.2, 24, 3.2),
                                        (2.4, 3.0, -38, 4.0),
                                        (0.4, 5.2, 70, 5.0)]):
        crack = rounded_box(f"lava{i}", (x, y, 0.015), (0.30, ln*0.62, 0.03),
                            LAVA(), bevel=0.05, rot=(0, 0, math.radians(rz)))
        mid.append(crack)
    P['mid'] = mid

    # ---- layered sulphuric cloud decks (drifting, parallax)
    clouds = []
    cloud_specs = [(-9, 26, 10.5, 9, 2.6, 1.5), (8, 30, 12.5, 11, 3.0, 1.7),
                   (-2, 36, 15, 14, 3.6, 2.0), (15, 22, 8.6, 7, 2.2, 1.2),
                   (-16, 20, 8.0, 7.5, 2.4, 1.3), (3, 24, 9.4, 8, 2.4, 1.35),
                   (-6, 17, 6.8, 5.5, 1.8, 0.95), (11, 16, 6.2, 5, 1.7, 0.9)]
    for i, (x, y, z, sx, sy, sz) in enumerate(cloud_specs):
        m = CLOUD() if i % 2 == 0 else CLOUD_D()
        clouds.append(ellipsoid(f"cloud{i}", (x, y + 9, z + 3.6), (sx, sy, sz * 0.62), m))
        clouds.append(ellipsoid(f"cloud{i}b", (x + sx * 0.45, y + 9.6,
                                                z + 3.6 + sz * 0.4),
                                (sx * 0.55, sy * 0.8, sz * 0.5), m))
    P['clouds'] = clouds

    # ---- giant sun disc + halo (shot 2 rises in the west)
    sun_g = empty("sun", (-9.5, 34, 2.2))
    sun_disc = cylinder("sun_disc", (0, 0, 0), 5.2, 0.4, SUN_M(),
                        parent=sun_g, rot=(math.radians(90), 0, 0),
                        vertices=48)
    sun_halo = cylinder("sun_halo", (0, 0.8, 0), 7.4, 0.2,
                        emissive("vhalo", (1.0, 0.70, 0.28), 1.2),
                        parent=sun_g, rot=(math.radians(90), 0, 0),
                        vertices=48)
    # compass markers: W / E giant letters on horizon (shot 2)
    west = text_3d("west", "W", (-5.6, 10, 2.4), 1.5, WHITE())
    east = text_3d("east", "E", (5.6, 10, 2.4), 1.5, WHITE())
    P['sun'] = [sun_disc, sun_halo]
    P['sun_g'] = sun_g
    P['compass'] = [west, east]

    # ---- giant calendar (shot 3): board 2.6m tall, flipping pages
    cal_g = empty("calendar", (2.05, 1.15, 0))
    cal_parts = [rounded_box("cal_board", (0, 0.10, 1.45), (1.9, 0.12, 2.9),
                             DARK(), bevel=0.06, parent=cal_g),
                 rounded_box("cal_page", (0, 0.0, 1.38), (1.68, 0.05, 2.55),
                             CREAM(), bevel=0.04, parent=cal_g),
                 text_3d("cal_title", "DAY", (0, -0.06, 2.42), 0.42, RED(),
                         parent=cal_g)]
    cal_texts = []
    for i, v in enumerate(["1", "47", "118", "196", "243"]):
        t = text_3d(f"cal_val{i}", v, (0, -0.07, 1.35), 0.95, DARK(),
                    parent=cal_g)
        cal_texts.append(t)
    flip_pages = []
    for i in range(6):
        pg = rounded_box(f"flip{i}", (0, -0.05, 2.62), (1.68, 0.02, 2.45),
                         CREAM(), bevel=0.03, parent=cal_g)
        # pivot at top edge: shift geometry down via origin trick
        pg.location = (0, -0.05, 2.62)
        flip_pages.append(pg)
    P['cal'] = cal_parts
    P['cal_texts'] = cal_texts
    P['flip'] = flip_pages
    P['cal_g'] = cal_g

    # ---- giant planet + orbit ring (shot 4)
    planet_g = empty("planet", (0.4, 13.5, 4.6))
    planet = ellipsoid("planet_ball", (0, 0, 0), (5.6, 5.6, 5.6),
                       mat("vplanet", (0.94, 0.62, 0.28), 0.7, 0.05),
                       parent=planet_g)
    bands = []
    for i, (z, r) in enumerate([(2.2, 5.15), (0.4, 5.58), (-1.6, 5.32),
                                (-3.2, 4.55)]):
        bands.append(torus(f"band{i}", (0, 0, z), r, 0.42,
                           CLOUD() if i % 2 else CLOUD_D(), parent=planet_g))
    orbit = torus("orbit", (0, 0, 0), 8.6, 0.07, WHITE(), parent=planet_g,
                  rot=(math.radians(72), 0, math.radians(-14)))
    year_g = empty("year_counter", (-2.5, 2.2, 3.35))
    year_board = rounded_box("year_board", (0, 0.08, 0), (2.5, 0.12, 1.05),
                             DARK(), bevel=0.06, parent=year_g)
    year_texts = []
    for i, v in enumerate(["YEAR 40", "YEAR 130", "YEAR 225"]):
        year_texts.append(text_3d(f"year_val{i}", v, (0, -0.04, 0), 0.52,
                                  WHITE(), parent=year_g))
    P['planet'] = [planet] + bands + [orbit]
    P['planet_g'] = planet_g
    P['year_board'] = [year_board]
    P['year_texts'] = year_texts

    # ---- giant cake (shots 5 + 9)
    cake_g = empty("cake", (1.55, 0.55, 0))
    cake_parts = [
        cylinder("cake_plate", (0, 0, 0.06), 1.25, 0.12, WHITE(),
                 parent=cake_g, vertices=44),
        cylinder("cake_l1", (0, 0, 0.42), 1.02, 0.62, CHOCO(),
                 parent=cake_g, vertices=44),
        cylinder("cake_l2", (0, 0, 0.94), 0.78, 0.52, PINK(),
                 parent=cake_g, vertices=44),
        cylinder("cake_l3", (0, 0, 1.38), 0.54, 0.44, CREAM(),
                 parent=cake_g, vertices=44),
    ]
    flames = []
    for i, (x, y) in enumerate([(-0.30, 0.10), (0.0, -0.16), (0.30, 0.10),
                                (-0.15, 0.30), (0.17, 0.28)]):
        cake_parts.append(cylinder(f"candle{i}", (x, y, 1.74), 0.045, 0.30,
                                   TEAL() if i % 2 else RED(),
                                   parent=cake_g, vertices=16))
        fl = ellipsoid(f"flame{i}", (x, y, 1.98), (0.055, 0.055, 0.11),
                       emissive("vflame", (1.0, 0.70, 0.16), 2.6), parent=cake_g)
        flames.append(fl)
    for _o in cake_parts:
        _o.modifiers.clear()
    P['cake'] = cake_parts
    P['flames'] = flames
    P['cake_g'] = cake_g

    # ---- giant thermometer (shot 6)
    th_g = empty("thermo", (2.15, 1.0, 0))
    th_parts = [rounded_box("th_board", (0, 0.10, 1.75), (0.95, 0.12, 3.5),
                            WHITE(), bevel=0.08, parent=th_g),
                cylinder("th_tube", (0, -0.02, 1.95), 0.13, 2.9,
                         mat("vglass", (0.92, 0.95, 0.96), 0.25, 0.1),
                         parent=th_g, vertices=24),
                ellipsoid("th_bulb", (0, -0.02, 0.42), (0.30, 0.30, 0.34),
                          RED(), parent=th_g),
                text_3d("th_label", "464°C", (0, -0.08, 3.38), 0.46, RED(),
                        parent=th_g)]
    mercury = cylinder("th_mercury", (0, -0.13, 0.55), 0.085, 0.3, RED(),
                       parent=th_g, vertices=20)
    P['thermo'] = th_parts
    P['mercury'] = mercury

    # heat waves + sweat (shot 6)
    heat = []
    for i in range(7):
        heat.append(torus(f"heat{i}", (-1.1 + (i % 4) * 0.75, 0.5,
                                       0.5 + (i // 4) * 0.9),
                          0.09, 0.014, emissive("vheat", (1.0, 0.52, 0.18), 0.7),
                          rot=(math.radians(90), 0, 0)))
    sweat = []
    for i in range(6):
        sweat.append(ellipsoid(f"sweat{i}", (0, 0, 0), (0.035, 0.035, 0.055),
                               mat("vsweat", (0.55, 0.82, 1.0), 0.15, 0.3)))
    P['heat'] = heat
    P['sweat'] = sweat

    # ---- acid virga (shot 7): streaks dissolve ABOVE the ground
    acid = []
    for i in range(22):
        x = -2.6 + (i % 8) * 0.72 + (0.18 if i // 8 == 1 else 0)
        z = 3.4 + (i // 8) * 0.9
        acid.append(rounded_box(f"acid{i}", (x, 0.9, z), (0.045, 0.045, 0.85),
                                ACID(), bevel=0.02,
                                rot=(0, math.radians(9), 0)))
    puffs = []
    for i in range(8):
        puffs.append(ellipsoid(f"puff{i}", (-2.2 + i * 0.62, 0.85, 1.42 + (i % 3) * 0.22),
                               (0.16, 0.13, 0.10),
                               mat("vpuff", (0.78, 0.95, 0.55), 0.95, 0.0)))
    overhang = ellipsoid("overhang", (-0.55, 1.7, 2.75), (1.15, 0.75, 0.34),
                         ROCK_D())
    P['acid'] = acid
    P['puffs'] = puffs
    P['overhang'] = [overhang]

    # ---- giant pressure gauge (shot 8)
    pg_g = empty("gauge", (2.3, 1.1, 0))
    pg_parts = [cylinder("pg_body", (0, 0, 2.05), 1.05, 0.28, DARK(),
                         parent=pg_g, rot=(math.radians(90), 0, 0),
                         vertices=44),
                cylinder("pg_face", (0, -0.16, 2.05), 0.92, 0.06, CREAM(),
                         parent=pg_g, rot=(math.radians(90), 0, 0),
                         vertices=44),
                cylinder("pg_pole", (0, 0.05, 0.55), 0.09, 1.1, DARK(),
                         parent=pg_g, vertices=16),
                text_3d("pg_label", "92x", (0, -0.24, 1.52), 0.46, RED(),
                        parent=pg_g)]
    needle = rounded_box("pg_needle", (0, -0.22, 2.05), (0.07, 0.05, 0.78),
                         RED(), bevel=0.03, parent=pg_g)
    P['gauge'] = pg_parts
    P['needle'] = needle
    P['gauge_g'] = pg_g

    return cam, tgt, C, N, P

def npc_objects(N):
    return [N[k] for k in ('body', 'rig', 'eyes', 'brows', 'teeth', 'hair',
                           'suit', 'shoes') if N.get(k)]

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
    """Expression now, cowlick follows 3 frames later with overshoot."""
    expression2(C, name, frame)
    if C.get('tuft') is not None:
        droop, spike = TUFT_STATES[name]
        # re-key cowlick with lag + overshoot (overwrites expression2 keys)
        cowlick(C, frame + 3, droop * 1.18, min(spike * 1.22, 1.25))
        cowlick(C, frame + 9, droop, spike)

def idle(C, f0, f1, loc, phase=0.0, amp=1.0):
    """Breathing + weight shift overlay on spine01/head/root bob.
    Only call where pose keys don't fight these channels."""
    rig = C['rig']
    f = f0
    while f <= f1:
        t = (f - f0) / 30.0
        br = math.sin(t * 2 * math.pi / 2.6 + phase)      # breath ~2.6s
        sw = math.sin(t * 2 * math.pi / 5.2 + phase * 1.7)  # weight shift
        if 'spine01' in rig.pose.bones:
            pb = rig.pose.bones['spine01']
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = (math.radians(1.6 * br * amp), 0,
                                 math.radians(1.3 * sw * amp))
            pb.keyframe_insert("rotation_euler", frame=f)
        rig.location = (loc[0] + 0.018 * sw * amp, loc[1],
                        loc[2] + 0.008 * br * amp)
        rig.keyframe_insert("location", frame=f)
        f += 6

def blink(C, frames):
    kb = C['body'].data.shape_keys.key_blocks
    for f in frames:
        for unit in ('eye-left-closure', 'eye-right-closure'):
            if unit in kb:
                for ff, v in ((f - 3, 0.0), (f, 1.0), (f + 3, 0.0)):
                    kb[unit].value = v
                    kb[unit].keyframe_insert("value", frame=ff)

def walk(C, f0, f1, p_from, p_to, yaw=0):
    """Walk cycle: leg swing, arm counter-swing, bob, forward lean."""
    steps = max(2, round((f1 - f0) / 13))
    for i in range(steps * 2 + 1):
        f = f0 + round(i * (f1 - f0) / (steps * 2))
        u = i / (steps * 2)
        ph = i * math.pi  # half-cycle per key
        swing = 26 * math.sin(ph)
        x = p_from[0] + (p_to[0] - p_from[0]) * u
        y = p_from[1] + (p_to[1] - p_from[1]) * u
        bob = 0.035 * abs(math.sin(ph))
        P_(C, f, (x, y, bob), (0, 0, yaw),
           **{'upperleg01.R': (swing, 0, -3),
              'lowerleg01.R': (-max(0, -swing) * 1.15 - 6, 0, 0),
              'upperleg01.L': (-swing, 0, 3),
              'lowerleg01.L': (-max(0, swing) * 1.15 - 6, 0, 0),
              'upperarm01.R': (-swing * 0.75, 0, 34),
              'lowerarm01.R': (-20 - max(0, swing) * 0.4, 0, 0),
              'upperarm01.L': (swing * 0.75, 0, -34),
              'lowerarm01.L': (-20 - max(0, -swing) * 0.4, 0, 0),
              'spine03': (5, 0, 2.5 * math.sin(ph)),
              'head': (-3, 4 * math.sin(ph), 0)})

ARMS_UP = {'upperarm01.R': (148, 0, 30), 'lowerarm01.R': (-22, 0, 0),
           'upperarm01.L': (148, 0, -30), 'lowerarm01.L': (-22, 0, 0)}

# ---------------------------------------------------------------- animate

def animate(cam, tgt, C, N, P):
    S = [shot_range(i) for i in range(1, 10)]

    show_group(P['sun'], S[1][0], S[1][1])
    show_group(P['compass'], S[1][0], S[1][1])
    show_group(P['cal'], S[2][0], S[2][1])
    show_group(P['flip'], S[2][0], S[2][1])
    show_group(P['planet'], S[3][0], S[3][1])
    show_group(P['year_board'], S[3][0], S[3][1])
    show_group(P['cake'], S[4][0], S[4][1])
    show_group(P['flames'], S[4][0], S[4][1])
    show_group(P['thermo'], S[5][0], S[5][1])
    show_group([P['mercury']], S[5][0], S[5][1])
    show_group(P['heat'], S[5][0], S[5][1])
    show_group(P['sweat'], S[5][0], S[5][1])
    show_group(P['acid'], S[6][0], S[6][1])
    show_group(P['puffs'], S[6][0], S[6][1])
    show_group(P['overhang'], S[6][0], S[6][1])
    show_group(P['gauge'], S[7][0], S[7][1])
    show_group([P['needle']], S[7][0], S[7][1])
    # cake returns for finale
    for o in P['cake'] + P['flames']:
        for f, hidden in ((S[8][0], False),):
            o.hide_render = hidden
            o.hide_viewport = hidden
            o.keyframe_insert("hide_render", frame=f)
            o.keyframe_insert("hide_viewport", frame=f)
    show_group(npc_objects(N), S[1][0], END)

    # counters
    def spin(texts, frames, end):
        for i, t in enumerate(texts):
            first = frames[i]
            last = frames[i + 1] - 1 if i + 1 < len(frames) else end
            show(t, first, last)
    spin(P['cal_texts'], [S[2][0], S[2][0] + 42, S[2][0] + 84,
                          S[2][0] + 126, S[2][0] + 152], S[2][1])
    spin(P['year_texts'], [S[3][0] + 30, S[3][0] + 95, S[3][0] + 140],
         S[3][1])

    # clouds drift slowly (parallax life)
    for i, cl in enumerate(P['clouds']):
        x, y, z = cl.location
        drift = 1.6 + (i % 4) * 0.7
        key_loc(cl, 1, (x, y, z))
        key_loc(cl, END, (x + drift, y, z))

    # calendar pages flip
    for i, pg in enumerate(P['flip']):
        f0 = S[2][0] + 18 + i * 26
        key_rot(pg, f0, (0, 0, 0))
        key_rot(pg, f0 + 9, (-58, 0, 0))
        key_rot(pg, f0 + 17, (-112, 0, 0))
        key_loc(pg, f0, (0, -0.05, 2.62))
        key_loc(pg, f0 + 17, (0, -0.05, 0.55))

    # sun rises in the WEST (left), big and slow
    key_loc(P['sun_g'], S[1][0], (-9.5, 34, 0.8))
    key_loc(P['sun_g'], S[1][0] + 70, (-9.5, 34, 3.9))
    key_loc(P['sun_g'], S[1][1], (-9.5, 34, 5.6))

    # planet slow rotation feel via band drift + orbit
    key_rot(P['planet_g'], S[3][0], (0, 0, 0))
    key_rot(P['planet_g'], S[3][1], (0, 0, 7))

    # thermometer mercury climbs to the top
    key_scale(P['mercury'], S[5][0] + 8, (1, 1, 1))
    key_loc(P['mercury'], S[5][0] + 8, (0, -0.13, 0.55))
    key_scale(P['mercury'], S[5][0] + 62, (1, 1, 8.6))
    key_loc(P['mercury'], S[5][0] + 62, (0, -0.13, 1.72))
    key_scale(P['mercury'], S[5][1], (1, 1, 9.2))
    key_loc(P['mercury'], S[5][1], (0, -0.13, 1.81))

    # heat waves rise + fade scale loop
    for i, h in enumerate(P['heat']):
        x, y, z = h.location
        f = S[5][0] + (i * 9) % 40
        while f < S[5][1] - 24:
            key_loc(h, f, (x, y, z))
            key_scale(h, f, 0.75)
            key_loc(h, f + 24, (x + 0.12, y, z + 1.15))
            key_scale(h, f + 24, 1.25)
            f += 30

    # acid streaks fall and dissolve above ground (virga)
    for i, a in enumerate(P['acid']):
        x, y, z = a.location
        f = S[6][0] + (i * 5) % 26
        while f < S[6][1] - 18:
            key_loc(a, f, (x, y, z))
            key_scale(a, f, 1.0)
            key_loc(a, f + 17, (x - 0.22, y, z - 1.85))
            key_scale(a, f + 17, (0.45, 0.45, 0.35))
            f += 24
    for i, pf in enumerate(P['puffs']):
        x, y, z = pf.location
        key_scale(pf, S[6][0] + i * 3, 0.7)
        key_scale(pf, S[6][0] + 20 + i * 3, 1.25)
        key_loc(pf, S[6][0], (x, y, z))
        key_loc(pf, S[6][1], (x - 0.5, y, z + 0.22))

    # gauge needle sweeps to red
    key_rot(P['needle'], S[7][0] + 6, (0, 118, 0))
    key_loc(P['needle'], S[7][0] + 6, (0, -0.22, 2.05))
    key_rot(P['needle'], S[7][0] + 44, (0, -96, 0))
    key_rot(P['needle'], S[7][0] + 56, (0, -108, 0))
    key_rot(P['needle'], S[7][1], (0, -100, 0))

    # candle flames flicker; blown out in finale
    for i, fl in enumerate(P['flames']):
        f = S[4][0]
        while f < S[4][1]:
            key_scale(fl, f, (1, 1, 1 + 0.16 * math.sin(f * 0.9 + i * 2.1)))
            f += 5
        key_scale(fl, S[8][0], 1.0)
        key_scale(fl, S[8][0] + 34, 1.12)
        key_scale(fl, S[8][0] + 44, (0.25, 0.25, 0.1))
        key_scale(fl, S[8][0] + 52, 0.001)
        key_scale(fl, END, 0.001)

    animate_hero(C, S)
    animate_npc(N, S)
    animate_camera(cam, tgt, S)
    blink(C, [70, 210, 390, 560, 700, 845, 960])
    blink(N, [180, 480, 760, 1010])

    # bezier everywhere (no linear robot motion)
    for obj in bpy.data.objects:
        if obj.animation_data and obj.animation_data.action:
            for fc in obj.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'BEZIER'
                    kp.handle_left_type = 'AUTO_CLAMPED'
                    kp.handle_right_type = 'AUTO_CLAMPED'

def animate_hero(C, S):
    # S1 hook: tiny on vast plain, walks in, looks around, curious
    walk(C, S[0][0], S[0][0] + 52, (-2.3, 0.4, 0), (-0.55, 0.15, 0), yaw=-18)
    P_(C, S[0][0] + 58, (-0.55, 0.15, 0.02), (0, 0, -6),
       **{'spine03': (4, 0, 0), 'head': (-8, -20, 4)})
    expr_lag(C, 'curious', S[0][0] + 56)
    P_(C, S[0][0] + 78, (-0.55, 0.15, 0), (0, 0, 10),
       **{'upperarm01.R': (64, 0, 42), 'lowerarm01.R': (-16, 0, 0),
          'head': (-14, 24, -5), 'spine03': (-3, 0, 3)})
    P_(C, S[0][1], (-0.55, 0.15, 0), (0, 0, 4),
       **{'upperarm01.R': (30, 0, 40), 'lowerarm01.R': (-26, 0, 0),
          'head': (-10, 8, 0)})
    expr_lag(C, 'smile', S[0][1] - 8)
    idle(C, S[0][0] + 56, S[0][1], (-0.55, 0.15, 0), phase=0.4)

    # S2 sun rises west: point east (expecting), sun comes up west,
    # head whips around, confused, cowlick wiggle
    P_(C, S[1][0], (-0.7, 0.1, 0), (0, 0, 22),
       **{'upperarm01.L': (72, 0, -58), 'lowerarm01.L': (-8, 0, 0),
          'head': (-16, 34, 0), 'spine03': (-4, 0, -4)})
    expr_lag(C, 'smile', S[1][0] + 4)
    P_(C, S[1][0] + 46, (-0.7, 0.1, 0), (0, 0, 22),
       **{'upperarm01.L': (66, 0, -52), 'lowerarm01.L': (-20, 0, 0),
          'head': (-10, 18, 6)})
    expr_lag(C, 'curious', S[1][0] + 48)
    # whip turn to the west (anticipation dip, fast turn, settle)
    P_(C, S[1][0] + 62, (-0.7, 0.1, -0.03), (0, 0, 30),
       **{'spine03': (7, 0, 0), 'head': (4, 30, 0),
          'upperleg01.R': (10, 0, -5), 'lowerleg01.R': (-16, 0, 0)})
    P_(C, S[1][0] + 74, (-0.7, 0.1, 0.03), (0, 0, -34),
       **{'upperarm01.R': (84, 0, 46), 'lowerarm01.R': (-10, 0, 0),
          'upperarm01.L': (24, 0, -44), 'lowerarm01.L': (-38, 0, 0),
          'head': (-18, -30, -6), 'spine03': (-5, 0, 5)})
    expr_lag(C, 'shocked', S[1][0] + 72)
    head_squash(C, S[1][0] + 70, 1.0, 1.0)
    head_squash(C, S[1][0] + 78, 0.90, 1.17)
    head_squash(C, S[1][0] + 92, 1.0, 1.0)
    # confused head tilt + cowlick wiggle
    P_(C, S[1][0] + 104, (-0.7, 0.1, 0), (0, 0, -28),
       **{'upperarm01.R': (58, 0, 40), 'lowerarm01.R': (-44, 0, 0),
          'head': (-12, -22, 14), 'spine03': (2, 0, 6)})
    expr_lag(C, 'worried', S[1][0] + 102)
    for f, d in ((S[1][0] + 108, 0.55), (S[1][0] + 116, 0.12),
                 (S[1][0] + 124, 0.55), (S[1][0] + 134, 0.25)):
        cowlick(C, f, droop=d, spike=0.0)
    P_(C, S[1][1], (-0.7, 0.1, 0), (0, 0, -24),
       **{'upperarm01.R': (44, 0, 38), 'lowerarm01.R': (-30, 0, 0),
          'head': (-14, -18, 8)})
    idle(C, S[1][0] + 104, S[1][1], (-0.7, 0.1, 0), phase=1.2)

    # S3 calendar: watches pages flip, foot tap, slumps as 243 lands
    P_(C, S[2][0], (-0.85, 0.05, 0), (0, 0, -16),
       **{'upperarm01.R': (52, 0, 44), 'lowerarm01.R': (-18, 0, 0),
          'head': (-12, -24, 0)})
    expr_lag(C, 'curious', S[2][0] + 6)
    for i, f in enumerate(range(S[2][0] + 30, S[2][0] + 140, 18)):
        tap = 16 if i % 2 == 0 else 2
        P_(C, f, (-0.85, 0.05, 0), (0, 0, -16),
           **{'upperleg01.R': (tap, 0, -4), 'lowerleg01.R': (-tap - 4, 0, 0),
              'upperarm01.R': (46, 0, 40), 'lowerarm01.R': (-30, 0, 0),
              'upperarm01.L': (18, 0, -42), 'lowerarm01.L': (-52, 0, 0),
              'head': (-8 + (i % 3) * 3, -20, 5), 'spine03': (3, 0, 2)})
    expr_lag(C, 'worried', S[2][0] + 96)
    # slump on 243
    P_(C, S[2][0] + 150, (-0.85, 0.05, -0.04), (0, 0, -12),
       **{'spine03': (16, 0, 0), 'head': (22, -8, 0),
          'upperarm01.R': (8, 0, 36), 'lowerarm01.R': (-8, 0, 0),
          'upperarm01.L': (8, 0, -36), 'lowerarm01.L': (-8, 0, 0),
          'upperleg01.R': (8, 0, -5), 'lowerleg01.R': (-14, 0, 0),
          'upperleg01.L': (8, 0, 5), 'lowerleg01.L': (-14, 0, 0)})
    expr_lag(C, 'sleepy', S[2][0] + 152)
    P_(C, S[2][1], (-0.85, 0.05, -0.02), (0, 0, -10),
       **{'spine03': (12, 0, 0), 'head': (16, -4, 6)})
    idle(C, S[2][0] + 152, S[2][1], (-0.85, 0.05, -0.03), phase=2.0,
         amp=0.7)

    # S4 year 225: perks up, counts on fingers, mind-blown at 225
    P_(C, S[3][0], (-1.15, -0.1, 0), (0, 0, 8),
       **{'spine03': (8, 0, 0), 'head': (10, 10, 0)})
    expr_lag(C, 'curious', S[3][0] + 10)
    P_(C, S[3][0] + 34, (-1.15, -0.1, 0.02), (0, 0, 6),
       **{'upperarm01.R': (70, 0, 30), 'lowerarm01.R': (-58, 0, 0),
          'wrist.R': (0, 0, -18), 'head': (-6, 18, -6),
          'spine03': (-3, 0, 0)})
    for i, f in enumerate((S[3][0] + 62, S[3][0] + 88, S[3][0] + 114)):
        P_(C, f, (-1.15, -0.1, 0.01 * (i % 2)), (0, 0, 6),
           **{'upperarm01.R': (72, 0, 30), 'lowerarm01.R': (-60, 0, 0),
              'wrist.R': (0, 0, -30 - i * 14),
              'head': (-8, 20, -8 + i * 4), 'spine03': (-4, 0, 2)})
    # mind-blown: crouch anticipation, jump, arms up, squash land
    P_(C, S[3][0] + 138, (-1.15, -0.1, -0.09), (0, 0, 4),
       **{'spine03': (14, 0, 0), 'head': (12, 6, 0),
          'upperleg01.R': (26, 0, -6), 'lowerleg01.R': (-38, 0, 0),
          'upperleg01.L': (26, 0, 6), 'lowerleg01.L': (-38, 0, 0),
          'upperarm01.R': (-16, 0, 40), 'upperarm01.L': (-16, 0, -40)})
    P_(C, S[3][0] + 150, (-1.15, -0.1, 0.34), (0, 0, 2),
       **dict(ARMS_UP, **{'head': (-16, 0, 0), 'spine03': (-8, 0, 0),
                          'upperleg01.R': (30, 0, -10),
                          'lowerleg01.R': (-44, 0, 0),
                          'upperleg01.L': (-12, 0, 10),
                          'lowerleg01.L': (-26, 0, 0)}))
    expr_lag(C, 'shocked', S[3][0] + 146)
    head_squash(C, S[3][0] + 148, 0.90, 1.18)
    P_(C, S[3][0] + 164, (-1.15, -0.1, -0.06), (0, 0, 4),
       **{'spine03': (12, 0, 0), 'head': (10, 4, 0),
          'upperleg01.R': (22, 0, -6), 'lowerleg01.R': (-34, 0, 0),
          'upperleg01.L': (22, 0, 6), 'lowerleg01.L': (-34, 0, 0),
          'upperarm01.R': (60, 0, 52), 'lowerarm01.R': (-30, 0, 0),
          'upperarm01.L': (60, 0, -52), 'lowerarm01.L': (-30, 0, 0)})
    head_squash(C, S[3][0] + 164, 1.13, 0.87)
    head_squash(C, S[3][0] + 178, 1.0, 1.0)
    P_(C, S[3][1], (-1.15, -0.1, 0), (0, 0, 6),
       **{'upperarm01.R': (44, 0, 44), 'lowerarm01.R': (-24, 0, 0),
          'head': (-12, 14, 0)})
    expr_lag(C, 'smile', S[3][1] - 14)
    idle(C, S[3][0] + 178, S[3][1], (-1.15, -0.1, 0), phase=0.8)

    # S5 celebration: celebration bounce beside giant cake, claps, points sun
    base = (-0.35, -0.15, 0)
    for i, f in enumerate(range(S[4][0], S[4][0] + 58, 14)):
        up = i % 2 == 0
        P_(C, f, (base[0], base[1], 0.16 if up else -0.05), (0, 0, -8),
           **dict(ARMS_UP if up else
                  {'upperarm01.R': (36, 0, 48), 'lowerarm01.R': (-40, 0, 0),
                   'upperarm01.L': (36, 0, -48),
                   'lowerarm01.L': (-40, 0, 0)},
                  **{'head': (-14 if up else 6, 0, 0),
                     'spine03': (-6 if up else 10, 0, 0),
                     'upperleg01.R': (24 if up else 18, 0, -7),
                     'lowerleg01.R': (-38 if up else -28, 0, 0),
                     'upperleg01.L': (-8 if up else 18, 0, 7),
                     'lowerleg01.L': (-24 if up else -28, 0, 0)}))
    expr_lag(C, 'smile', S[4][0] + 6)
    # point at still-up sun, grin
    P_(C, S[4][0] + 66, base, (0, 0, -20),
       **{'upperarm01.R': (96, 0, 38), 'lowerarm01.R': (-6, 0, 0),
          'head': (-20, -26, 0), 'spine03': (-6, 0, 4)})
    P_(C, S[4][1], base, (0, 0, -14),
       **{'upperarm01.R': (70, 0, 40), 'lowerarm01.R': (-22, 0, 0),
          'head': (-14, -16, 6)})
    expr_lag(C, 'smile', S[4][1] - 6)
    idle(C, S[4][0] + 66, S[4][1], base, phase=1.6, amp=1.2)

    # S6 heat: fans himself faster, wipes brow, cowlick wilts, sweat
    base = (-0.5, 0.0, 0)
    P_(C, S[5][0], base, (0, 0, 6),
       **{'spine03': (6, 0, 0), 'head': (8, 10, 0)})
    expr_lag(C, 'worried', S[5][0] + 14)
    f = S[5][0] + 30
    i = 0
    while f < S[5][1] - 26:
        fast = f > S[5][0] + 78
        P_(C, f, (base[0], base[1], 0.01 * (i % 2)), (0, 0, 6),
           **{'upperarm01.R': (88, 0, 34),
              'lowerarm01.R': (-96 if i % 2 == 0 else -38, 0, 0),
              'wrist.R': (0, 0, 34 if i % 2 == 0 else -30),
              'upperarm01.L': (14, 0, -40), 'lowerarm01.L': (-24, 0, 0),
              'head': (10, 14, 8), 'spine03': (9, 0, 3)})
        f += 7 if fast else 10
        i += 1
    # wipe brow, tongue-out strain
    P_(C, S[5][1] - 20, base, (0, 0, 4),
       **{'upperarm01.L': (118, 0, -30), 'lowerarm01.L': (-128, 0, 0),
          'head': (16, -6, -8), 'spine03': (12, 0, -3)})
    expr_lag(C, 'strained', S[5][1] - 24)
    cowlick(C, S[5][0] + 40, droop=0.45, spike=0.0)
    cowlick(C, S[5][0] + 84, droop=0.85, spike=0.0)
    cowlick(C, S[5][1], droop=1.0, spike=0.0)
    P_(C, S[5][1], base, (0, 0, 4),
       **{'spine03': (14, 0, 0), 'head': (18, 0, 6),
          'upperarm01.R': (10, 0, 36), 'lowerarm01.L': (10, 0, -36)})
    # sweat drops arc off his head
    for i, sw in enumerate(C_sweat):
        f0 = S[5][0] + 44 + i * 13
        sx = -0.5 + (0.16 if i % 2 else -0.16)
        key_loc(sw, f0, (sx, -0.12, 1.62))
        key_scale(sw, f0, 0.4)
        key_loc(sw, f0 + 9, (sx + (0.34 if i % 2 else -0.34), -0.2, 1.78))
        key_scale(sw, f0 + 9, 1.0)
        key_loc(sw, f0 + 18, (sx + (0.52 if i % 2 else -0.52), -0.24, 1.30))
        key_scale(sw, f0 + 18, 0.7)

    # S7 acid virga: dodges side to side under overhang, looks up
    for i, f in enumerate((S[6][0], S[6][0] + 12, S[6][0] + 24)):
        x = -0.55 + (-0.34 if i % 2 == 0 else 0.30)
        P_(C, f, (x, -0.1, 0.02 if i == 1 else -0.03),
           (0, 0, -14 if i % 2 == 0 else 16),
           **{'upperarm01.R': (104, 0, 44), 'lowerarm01.R': (-118, 0, 0),
              'upperarm01.L': (104, 0, -44), 'lowerarm01.L': (-118, 0, 0),
              'head': (-24, -12 if i % 2 == 0 else 14, 0),
              'spine03': (-6, 0, 6 if i % 2 == 0 else -6),
              'upperleg01.R': (20, 0, -8), 'lowerleg01.R': (-30, 0, 0),
              'upperleg01.L': (-10, 0, 8), 'lowerleg01.L': (-18, 0, 0)})
    expr_lag(C, 'worried', S[6][0] + 6)
    P_(C, S[6][1], (-0.55, -0.1, 0), (0, 0, 0),
       **{'upperarm01.R': (88, 0, 40), 'lowerarm01.R': (-104, 0, 0),
          'upperarm01.L': (88, 0, -40), 'lowerarm01.L': (-104, 0, 0),
          'head': (-20, 0, 8), 'spine03': (-4, 0, 0)})
    expr_lag(C, 'strained', S[6][1] - 8)

    # S8 pressure: squashed flat by invisible weight, pop back overshoot
    base = (-0.75, 0.0, 0)
    P_(C, S[7][0], base, (0, 0, 6), **{'head': (-8, 16, 0)})
    expr_lag(C, 'curious', S[7][0] + 8)
    rig = C['rig']
    for f, sc in ((S[7][0] + 18, (1, 1, 1)), (S[7][0] + 40, (1.16, 1.10, 0.72)),
                  (S[7][0] + 58, (1.34, 1.18, 0.52)),
                  (S[7][0] + 72, (1.38, 1.20, 0.48)),
                  (S[7][0] + 84, (0.86, 0.92, 1.22)),
                  (S[7][0] + 94, (1.05, 1.02, 0.94)),
                  (S[7][1], (1, 1, 1))):
        rig.scale = sc
        rig.keyframe_insert("scale", frame=f)
    P_(C, S[7][0] + 44, base, (0, 0, 6),
       **{'spine03': (18, 0, 0), 'head': (20, 8, 0),
          'upperarm01.R': (26, 0, 58), 'lowerarm01.R': (-44, 0, 0),
          'upperarm01.L': (26, 0, -58), 'lowerarm01.L': (-44, 0, 0),
          'upperleg01.R': (30, 0, -12), 'lowerleg01.R': (-46, 0, 0),
          'upperleg01.L': (30, 0, 12), 'lowerleg01.L': (-46, 0, 0)})
    expr_lag(C, 'strained', S[7][0] + 40)
    P_(C, S[7][0] + 86, (base[0], base[1], 0.22), (0, 0, 2),
       **dict(ARMS_UP, **{'head': (-18, 0, 0), 'spine03': (-10, 0, 0),
                          'upperleg01.R': (26, 0, -9),
                          'lowerleg01.R': (-40, 0, 0),
                          'upperleg01.L': (-10, 0, 9),
                          'lowerleg01.L': (-22, 0, 0)}))
    expr_lag(C, 'shocked', S[7][0] + 82)
    P_(C, S[7][1], base, (0, 0, 5),
       **{'spine03': (6, 0, 0), 'head': (8, 10, 6),
          'upperarm01.R': (34, 0, 44), 'lowerarm01.R': (-30, 0, 0)})
    expr_lag(C, 'worried', S[7][1] - 8)
    cowlick(C, S[7][0] + 60, droop=0.9, spike=0.0)
    cowlick(C, S[7][0] + 88, droop=0.0, spike=1.1)
    cowlick(C, S[7][1], droop=0.35, spike=0.1)

    # S9 finale: blow candles, grin at camera, wave, still morning
    base = (-0.55, -0.35, 0)
    P_(C, S[8][0], base, (0, 0, -18),
       **{'spine03': (10, 0, 0), 'head': (4, -20, 0),
          'upperarm01.R': (40, 0, 42), 'lowerarm01.R': (-36, 0, 0)})
    expr_lag(C, 'smile', S[8][0] + 6)
    # big inhale (anticipation) then blow
    P_(C, S[8][0] + 26, (base[0], base[1], 0.02), (0, 0, -18),
       **{'spine03': (-7, 0, 0), 'head': (-14, -18, 0),
          'upperarm01.R': (22, 0, 52), 'upperarm01.L': (22, 0, -52)})
    P_(C, S[8][0] + 40, (base[0] + 0.12, base[1], 0.0), (0, 0, -22),
       **{'spine03': (20, 0, 0), 'head': (16, -22, 0),
          'upperarm01.R': (-8, 0, 44), 'upperarm01.L': (-8, 0, -44)})
    expr_lag(C, 'strained', S[8][0] + 38)
    # turn to camera, gap-tooth grin, wave
    P_(C, S[8][0] + 56, base, (0, 0, 4),
       **{'upperarm01.R': (128, 0, 36), 'lowerarm01.R': (-18, 0, 22),
          'head': (-6, 6, -6), 'spine03': (-3, 0, 0)})
    expr_lag(C, 'smile', S[8][0] + 54)
    for i, f in enumerate((S[8][0] + 64, S[8][0] + 72)):
        P_(C, f, base, (0, 0, 4),
           **{'upperarm01.R': (128, 0, 36),
              'lowerarm01.R': (-18, 0, -26 if i == 0 else 26),
              'head': (-6, 6, -6 if i == 0 else 6)})
    P_(C, END, base, (0, 0, 2),
       **{'upperarm01.R': (96, 0, 42), 'lowerarm01.R': (-24, 0, 0),
          'head': (-8, 2, 4), 'spine03': (-2, 0, 0)})
    expr_lag(C, 'smile', END - 6)
    idle(C, S[8][0] + 56, END, base, phase=0.2, amp=1.1)

C_sweat = []

def animate_npc(N, S):
    # S2: shrugs at backwards sunrise
    P_(N, S[1][0], (0.42, 0.35, 0), (0, 0, -14),
       **{'head': (-12, -18, 0)})
    expr_lag(N, 'curious', S[1][0] + 30)
    P_(N, S[1][0] + 84, (0.42, 0.35, 0.03), (0, 0, -10),
       **{'upperarm01.L': (42, 0, 54), 'lowerarm01.L': (-66, 0, 0),
          'upperarm01.R': (42, 0, -54), 'lowerarm01.R': (-66, 0, 0),
          'head': (-8, -12, 12), 'spine03': (-3, 0, 4)})
    expr_lag(N, 'smile', S[1][0] + 88)
    P_(N, S[1][1], (0.42, 0.35, 0), (0, 0, -12),
       **{'head': (-10, -14, 6)})
    idle(N, S[1][0], S[1][1], (0.42, 0.35, 0), phase=2.4)
    # S3: walks past calendar, glances, keeps walking (time passes)
    walk(N, S[2][0] + 10, S[2][0] + 120, (4.4, 2.9, 0), (-4.0, 2.9, 0),
         yaw=96)
    expr_lag(N, 'calm', S[2][0] + 40)
    P_(N, S[2][1], (-4.2, 2.9, 0), (0, 0, 90), **{'head': (0, 20, 0)})
    # S4: tiny beside planet, waves up at hero
    P_(N, S[3][0], (0.9, 0.6, 0), (0, 0, -20),
       **{'upperarm01.L': (130, 0, 40), 'lowerarm01.L': (-20, 0, 24),
          'head': (-18, -16, 0)})
    for i, f in enumerate((S[3][0] + 60, S[3][0] + 120)):
        P_(N, f, (0.9, 0.6, 0.02), (0, 0, -20),
           **{'upperarm01.L': (130, 0, 40),
              'lowerarm01.L': (-20, 0, -26 if i == 0 else 26),
              'head': (-18, -16, 0)})
    expr_lag(N, 'smile', S[3][0] + 40)
    P_(N, S[3][1], (0.9, 0.6, 0), (0, 0, -16),
       **{'head': (-14, -12, 0)})
    idle(N, S[3][0], S[3][1], (0.9, 0.6, 0), phase=1.0)
    # S5: claps beside cake
    for i, f in enumerate(range(S[4][0], S[4][0] + 62, 11)):
        P_(N, f, (-1.30, 0.3, 0.02 * (i % 2)), (0, 0, -24),
           **{'upperarm01.R': (66, 0, 18 if i % 2 else 34),
              'lowerarm01.R': (-52, 0, 0),
              'upperarm01.L': (66, 0, -18 if i % 2 else -34),
              'lowerarm01.L': (-52, 0, 0),
              'head': (-8, 18, 5 if i % 2 else -5),
              'spine03': (-3, 0, 0)})
    expr_lag(N, 'smile', S[4][0] + 8)
    P_(N, S[4][1], (-1.30, 0.3, 0), (0, 0, -20),
       **{'head': (-10, 16, 0)})
    idle(N, S[4][0] + 62, S[4][1], (-1.30, 0.3, 0), phase=3.0, amp=1.2)
    # S6: fans herself too, wilts
    f = S[5][0] + 36
    i = 0
    while f < S[5][1] - 14:
        P_(N, f, (1.35, 0.25, 0), (0, 0, -18),
           **{'upperarm01.L': (86, 0, -34),
              'lowerarm01.L': (-94 if i % 2 == 0 else -40, 0, 0),
              'head': (10, -12, -7), 'spine03': (9, 0, -3)})
        f += 9
        i += 1
    expr_lag(N, 'strained', S[5][0] + 70)
    P_(N, S[5][1], (1.35, 0.25, 0), (0, 0, -16),
       **{'spine03': (13, 0, 0), 'head': (16, -6, -5)})
    # S7: ducks under overhang other side
    P_(N, S[6][0], (0.85, 0.3, -0.04), (0, 0, 14),
       **{'upperarm01.L': (100, 0, -42), 'lowerarm01.L': (-112, 0, 0),
          'upperarm01.R': (100, 0, 42), 'lowerarm01.R': (-112, 0, 0),
          'head': (-20, 12, 0), 'spine03': (8, 0, 0),
          'upperleg01.R': (24, 0, -8), 'lowerleg01.R': (-36, 0, 0),
          'upperleg01.L': (24, 0, 8), 'lowerleg01.L': (-36, 0, 0)})
    expr_lag(N, 'worried', S[6][0] + 8)
    P_(N, S[6][1], (0.85, 0.3, -0.02), (0, 0, 12),
       **{'head': (-16, 10, -6), 'spine03': (6, 0, 0)})
    # S8: watches squash, hands on cheeks, then laughs
    P_(N, S[7][0], (1.25, 0.2, 0), (0, 0, -20),
       **{'head': (-6, -18, 0)})
    expr_lag(N, 'curious', S[7][0] + 16)
    P_(N, S[7][0] + 52, (1.25, 0.2, 0.02), (0, 0, -18),
       **{'upperarm01.L': (92, 0, -30), 'lowerarm01.L': (-124, 0, 0),
          'upperarm01.R': (92, 0, 30), 'lowerarm01.R': (-124, 0, 0),
          'head': (-4, -14, 0), 'spine03': (4, 0, 0)})
    expr_lag(N, 'shocked', S[7][0] + 50)
    P_(N, S[7][1], (1.25, 0.2, 0), (0, 0, -16),
       **{'spine03': (10, 0, 0), 'head': (14, -10, 8),
          'upperarm01.L': (30, 0, -48), 'lowerarm01.L': (-70, 0, 0)})
    expr_lag(N, 'smile', S[7][0] + 90)
    # S9: claps, waves at camera
    for i, f in enumerate(range(S[8][0] + 8, S[8][0] + 52, 11)):
        P_(N, f, (-1.20, 0.25, 0.02 * (i % 2)), (0, 0, -22),
           **{'upperarm01.R': (64, 0, 20 if i % 2 else 34),
              'lowerarm01.R': (-50, 0, 0),
              'upperarm01.L': (64, 0, -20 if i % 2 else -34),
              'lowerarm01.L': (-50, 0, 0),
              'head': (-8, 16, 4 if i % 2 else -4)})
    expr_lag(N, 'smile', S[8][0] + 12)
    P_(N, END, (-1.20, 0.25, 0), (0, 0, -14),
       **{'upperarm01.L': (124, 0, -38), 'lowerarm01.L': (-20, 0, -20),
          'head': (-8, 10, -5)})
    idle(N, S[8][0] + 52, END, (-1.20, 0.25, 0), phase=0.6, amp=1.1)

def animate_camera(cam, tgt, S):
    # (start loc, start tgt, end loc, end tgt, lens) — wide = planet
    # dwarfs hero; closer only for acting beats, props still oversized
    shots_cam = [
        ((1.7, -11.5, 3.1), (0, 1.2, 1.5), (0.6, -8.8, 2.6), (-0.3, 0.7, 1.3), 40),
        ((-0.4, -8.6, 2.5), (-1.6, 3.0, 2.2), (0.3, -7.2, 2.3), (-1.2, 2.0, 1.9), 42),
        ((0.3, -8.8, 2.6), (0.7, 0.8, 1.5), (-0.3, -7.6, 2.3), (0.65, 0.6, 1.45), 44),
        ((1.8, -12.5, 3.4), (0, 3.0, 2.4), (0.6, -9.0, 2.8), (0, 2.0, 2.1), 40),
        ((0.1, -8.4, 2.5), (0.7, 0.6, 1.25), (-0.4, -7.0, 2.2), (0.65, 0.4, 1.2), 44),
        ((-0.1, -8.8, 2.6), (0.75, 0.6, 1.6), (0.3, -7.6, 2.4), (0.75, 0.5, 1.55), 46),
        ((0.3, -6.8, 2.2), (0, 0.7, 1.5), (-0.2, -5.6, 2.0), (0, 0.5, 1.4), 44),
        ((0.1, -8.6, 2.5), (0.8, 0.7, 1.4), (-0.3, -7.2, 2.25), (0.75, 0.5, 1.3), 44),
        ((-0.1, -6.2, 2.1), (0.6, 0.3, 1.15), (0.2, -9.2, 2.9), (0.65, 0.9, 1.45), 42),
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
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--out", default="frames")
    ap.add_argument("--res", type=int, default=1080)
    ap.add_argument("--proof", default="")
    args = ap.parse_args(argv)

    cam, tgt, C, N, P = build()
    global C_sweat
    C_sweat = P['sweat']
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
