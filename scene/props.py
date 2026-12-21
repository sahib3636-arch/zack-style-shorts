"""
props.py — primitive-built props with bevels and clay materials.
Everything procedural; no external assets.
"""
import bpy
import math
from mathutils import Vector
from helpers import mat, ellipsoid, lathe, tube, _finish

def rounded_box(name, loc, size, material, bevel=0.03, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.object
    o.name = name
    o.dimensions = size
    o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bev = o.modifiers.new("bevel", 'BEVEL')
    bev.width = min(bevel, min(size) * 0.45)
    bev.segments = 4
    _finish(o, material, subdiv=1)
    if parent:
        o.parent = parent
    return o

def cylinder(name, loc, radius, depth, material, parent=None, rot=(0, 0, 0),
             vertices=40):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius,
                                        depth=depth, location=loc)
    o = bpy.context.object
    o.name = name
    o.rotation_euler = rot
    _finish(o, material, subdiv=1)
    if parent:
        o.parent = parent
    return o

def cone(name, loc, r1, r2, depth, material, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=40, radius1=r1, radius2=r2,
                                    depth=depth, location=loc)
    o = bpy.context.object
    o.name = name
    o.rotation_euler = rot
    _finish(o, material, subdiv=1)
    if parent:
        o.parent = parent
    return o

def torus(name, loc, major, minor, material, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_segments=48, minor_segments=20,
                                     major_radius=major, minor_radius=minor,
                                     location=loc)
    o = bpy.context.object
    o.name = name
    o.rotation_euler = rot
    _finish(o, material, subdiv=1)
    if parent:
        o.parent = parent
    return o

def text_3d(name, body, loc, size, material, parent=None, rot=(math.radians(90), 0, 0),
            extrude=0.012, align='CENTER'):
    """3D text facing -Y (toward camera) by default."""
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.size = size
    cu.align_x = align
    cu.align_y = 'CENTER'
    cu.extrude = extrude
    cu.bevel_depth = extrude * 0.35
    cu.bevel_resolution = 3
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    if material:
        cu.materials.append(material)
    if parent:
        o.parent = parent
    return o

def heart(name, loc, scale, material, parent=None):
    """Stylised clay heart: two spheres + tapered cone, merged look."""
    g = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(g)
    g.location = loc
    if parent:
        g.parent = parent
    s = scale
    ellipsoid(name + "_l", (-0.30 * s, 0, 0.28 * s), (0.34 * s, 0.30 * s, 0.34 * s),
              material, parent=g)
    ellipsoid(name + "_r", (0.30 * s, 0, 0.28 * s), (0.34 * s, 0.30 * s, 0.34 * s),
              material, parent=g)
    body = lathe(name + "_body",
                 [(0.001, -0.85 * s), (0.16 * s, -0.55 * s), (0.38 * s, -0.15 * s),
                  (0.52 * s, 0.22 * s), (0.40 * s, 0.48 * s), (0.001, 0.55 * s)],
                 material, parent=g)
    body.scale = (1.0, 0.72, 1.0)
    return g

def arrow(name, loc, length, material, parent=None, rot=(0, 0, 0)):
    g = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(g)
    g.location = loc
    g.rotation_euler = rot
    if parent:
        g.parent = parent
    cylinder(name + "_shaft", (0, 0, length * 0.32), 0.035, length * 0.64,
             material, parent=g)
    cone(name + "_head", (0, 0, length * 0.82), 0.11, 0.0, length * 0.36,
         material, parent=g)
    return g

def key_loc(obj, frame, loc):
    obj.location = loc
    obj.keyframe_insert("location", frame=frame)

def key_rot(obj, frame, rot_deg):
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    obj.keyframe_insert("rotation_euler", frame=frame)

def key_scale(obj, frame, s):
    obj.scale = (s, s, s) if isinstance(s, (int, float)) else s
    obj.keyframe_insert("scale", frame=frame)

def set_interp(obj, mode='BEZIER'):
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = mode
