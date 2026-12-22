"""
world.py — sky-blue studio void, lighting, camera, render settings.
gliding camera, saturated colour.
"""
import bpy
import math

BLUE = tuple(c ** 2.2 for c in (0.55, 0.80, 0.98))        # backdrop base (linear-ish, tuned by eye)
BLUE_DEEP = tuple(c ** 2.2 for c in (0.30, 0.62, 0.95))

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.curves, bpy.data.materials,
                  bpy.data.cameras, bpy.data.lights):
        for item in list(block):
            if item.users == 0:
                block.remove(item)

def backdrop(radius=14.0, height=9.0, low=None, high=None, far=8.7):
    """Curved cyclorama: floor sweeping up into wall, seamless blue.
    Gradient via shader: lighter at horizon, deeper up top."""
    # profile points (y, z): floor from front to back, curve up
    prof = [(-8.0, 0.0), (3.0, 0.0), (5.0, 0.01), (6.4, 0.10), (7.4, 0.45),
            (8.1, 1.2), (8.5, 2.4), (8.65, 4.0), (8.7, height)]
    if far != 8.7:  # push the wall far back for planetary-scale shots
        prof = [(-30.0, -0.5), (10.0, -0.5), (far * 0.55, 0.0),
                (far * 0.78, 0.6), (far * 0.90, 2.2), (far * 0.97, 5.0),
                (far, height * 0.55), (far, height)]
    verts, faces = [], []
    xs = [-radius, radius]
    for (y, z) in prof:
        for x in xs:
            verts.append((x, y, z))
    for j in range(len(prof) - 1):
        a, b, c, d = j * 2, j * 2 + 1, j * 2 + 3, j * 2 + 2
        faces.append((a, b, c, d))
    me = bpy.data.meshes.new("backdrop")
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new("backdrop", me)
    bpy.context.collection.objects.link(o)
    m = bpy.data.materials.new("backdrop_mat")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.95
    # gradient by world Z
    tex = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*(low or BLUE), 1)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (*(high or BLUE_DEEP), 1)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = 0.16 if far == 8.7 else 0.045
    nt.links.new(tex.outputs["Object"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], mul.inputs[0])
    nt.links.new(mul.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    o.data.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    return o

def world_light(strength=0.55):
    w = bpy.data.worlds["World"]
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.55, 0.78, 1.0, 1.0)
    bg.inputs["Strength"].default_value = strength

def area_light(name, loc, energy, size, color=(1, 1, 1), target=(0, 0, 1.1)):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.shape = 'DISK'
    ld.size = size
    ld.color = color
    o = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(o)
    o.location = loc
    con = o.constraints.new('TRACK_TO')
    tgt = bpy.data.objects.new(name + "_tgt", None)
    bpy.context.collection.objects.link(tgt)
    tgt.location = target
    con.target = tgt
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'
    return o

def studio_lights():
    world_light(0.32)
    area_light("key", (-2.6, -3.2, 3.4), 380, 2.6, (1.0, 0.97, 0.92))
    area_light("fill", (2.8, -2.6, 1.6), 130, 3.2, (0.88, 0.94, 1.0))
    area_light("rim", (1.6, 2.6, 3.2), 420, 2.0, (0.9, 0.96, 1.0))
    area_light("top", (0, -0.6, 4.6), 110, 3.0, (1, 1, 1))

def camera(name="cam", loc=(0, -4.4, 1.45), target=(0, 0, 1.05), lens=55,
           fstop=3.2):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = fstop
    o = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(o)
    o.location = loc
    tgt = bpy.data.objects.new(name + "_tgt", None)
    bpy.context.collection.objects.link(tgt)
    tgt.location = target
    con = o.constraints.new('TRACK_TO')
    con.target = tgt
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'
    cd.dof.focus_object = tgt
    bpy.context.scene.camera = o
    return o, tgt

def render_settings(res_x=1080, res_y=1920, samples=96, fps=30,
                    frame_end=1050, denoise=True):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.03
    sc.cycles.use_denoising = denoise
    if denoise:
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 3
    sc.cycles.transparent_max_bounces = 4
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.fps = fps
    sc.frame_start = 1
    sc.frame_end = frame_end
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Punchy'
    sc.view_settings.exposure = 0.0
    return sc


SULPHUR_LOW = tuple(c ** 2.2 for c in (1.0, 0.82, 0.48))   # sulphur haze
SULPHUR_HIGH = tuple(c ** 2.2 for c in (0.88, 0.52, 0.24))  # deep orange sky

def sulphur_sky():
    """Enormous sulphuric sky: wall 46m back, 30m tall, so the planet
    dwarfs the character in every wide shot."""
    return backdrop(radius=60.0, height=30.0, low=SULPHUR_LOW,
                    high=SULPHUR_HIGH, far=46.0)

def sulphur_lights():
    w = bpy.data.worlds["World"]
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (1.0, 0.62, 0.30, 1.0)
    bg.inputs["Strength"].default_value = 0.62
    area_light("key", (-3.2, -4.0, 4.2), 780, 3.0, (1.0, 0.90, 0.74))
    area_light("fill", (3.4, -3.2, 1.8), 260, 3.6, (1.0, 0.82, 0.62))
    area_light("rim", (2.0, 3.2, 3.8), 560, 2.4, (1.0, 0.78, 0.48))
    area_light("top", (0, -0.8, 5.4), 130, 3.4, (1, 0.95, 0.88))
