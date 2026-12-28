"""blender -b -P rend2.py -- <json> <print> <view> [width] [samples] [body: black|bone]"""
import bpy, json, math, sys
from mathutils import Vector
A=sys.argv[sys.argv.index('--')+1:]; NAME,PRINT,VIEW=A[0],A[1],A[2]; W=int(A[3]) if len(A)>3 else 900; SPP=int(A[4]) if len(A)>4 else 64; BODY=A[5] if len(A)>5 else 'black'
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=SPP; sc.cycles.use_denoising=False
sc.cycles.max_bounces=8; sc.cycles.transparent_max_bounces=16; sc.cycles.sample_clamp_indirect=2.0; sc.render.threads_mode='FIXED'; sc.render.threads=2
sc.view_settings.view_transform='Filmic'; sc.view_settings.look='Medium High Contrast'
S=0.01
def mat(n,col,rough,spec=0.5,coat=0.0):
    m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Specular IOR Level'].default_value=spec
    b.inputs['Coat Weight'].default_value=coat; b.inputs['Coat Roughness'].default_value=0.03; return m
def glassm(n):
    m=bpy.data.materials.new(n); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear()
    o=nt.nodes.new('ShaderNodeOutputMaterial'); mx=nt.nodes.new('ShaderNodeMixShader'); fr=nt.nodes.new('ShaderNodeFresnel'); fr.inputs['IOR'].default_value=1.49
    tr=nt.nodes.new('ShaderNodeBsdfTransparent'); gl=nt.nodes.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value=0.015
    nt.links.new(fr.outputs[0],mx.inputs[0]); nt.links.new(tr.outputs[0],mx.inputs[1]); nt.links.new(gl.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],o.inputs[0]); return m
def printm(path):
    m=bpy.data.materials.new('print'); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear()
    o=nt.nodes.new('ShaderNodeOutputMaterial'); mx=nt.nodes.new('ShaderNodeMixShader'); tr=nt.nodes.new('ShaderNodeBsdfTransparent')
    pb=nt.nodes.new('ShaderNodeBsdfPrincipled'); pb.inputs['Base Color'].default_value=(0.003,0.003,0.003,1); pb.inputs['Roughness'].default_value=0.5
    im=nt.nodes.new('ShaderNodeTexImage'); im.image=bpy.data.images.load(path); im.extension='CLIP'; im.interpolation='Cubic'
    inv=nt.nodes.new('ShaderNodeMath'); inv.operation='SUBTRACT'; inv.inputs[0].default_value=1.0; mul=nt.nodes.new('ShaderNodeMath'); mul.operation='MULTIPLY'
    nt.links.new(im.outputs['Color'],inv.inputs[1]); nt.links.new(inv.outputs[0],mul.inputs[0]); nt.links.new(im.outputs['Alpha'],mul.inputs[1])
    nt.links.new(mul.outputs[0],mx.inputs[0]); nt.links.new(tr.outputs[0],mx.inputs[1]); nt.links.new(pb.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],o.inputs[0]); return m
bodycol=(0.011,0.011,0.011) if BODY=='black' else (0.80,0.78,0.72)
M={'satin':mat('satin',bodycol,0.40,0.42),'gloss':glassm('glass'),'soft':mat('soft',(0.018,0.018,0.018) if BODY=='black' else (0.05,0.05,0.05),0.75,0.2)}
d=json.load(open(f'/tmp/mass/{NAME}.json'))
def P(x,y,z): return (x*S,-z*S,y*S)
for k,g in d.items():
    if k.startswith('_'): continue
    me=bpy.data.meshes.new(k); me.from_pydata([P(*v) for v in g['v']],[],g['f']); me.update()
    o=bpy.data.objects.new(k,me); sc.collection.objects.link(o); o.data.materials.append(M[k])
    if k=='satin':
        bv=o.modifiers.new('b','BEVEL'); bv.width=0.18*S; bv.segments=2; bv.limit_method='ANGLE'; bv.angle_limit=math.radians(30)
x0,y0,x1,y1=d['_face']['bounds']; z=d['_face']['z']+0.03
me=bpy.data.meshes.new('print'); me.from_pydata([P(x0,y0,z),P(x1,y0,z),P(x1,y1,z),P(x0,y1,z)],[],[(0,1,2,3)]); me.update()
uv=me.uv_layers.new(name='uv'); 
for i,c in enumerate([(0,0),(1,0),(1,1),(0,1)]): uv.data[i].uv=c
o=bpy.data.objects.new('print',me); sc.collection.objects.link(o); o.data.materials.append(printm(f'/tmp/mass/print_{PRINT}.png'))
def light(loc,at,sx,sy,power,col=(1,1,1)):
    l=bpy.data.lights.new('l','AREA'); l.shape='RECTANGLE'; l.size=sx; l.size_y=sy; l.energy=power; l.color=col
    o=bpy.data.objects.new('l',l); o.location=loc; o.rotation_euler=(Vector(at)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(o)
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(0.012,0.012,0.012,1)
gm=mat('g',(0.008,0.008,0.008),0.22,0.5)
bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,-0.2035-0.004)); bpy.context.object.data.materials.append(gm)
light((0.0,-1.2,3.2),(0,0.2,0),5.0,0.9,260)          # top strip: draws the chamfer line
light((-3.4,-1.6,0.9),(0,0.2,0.1),0.5,2.6,150)       # left edge
light((3.6,0.6,0.8),(0,0.4,0.1),0.5,2.6,120)         # right edge
light((0,3.4,1.4),(0,0.3,0.1),5.0,0.5,160)           # rim from behind
def card(loc,at,sx,sy,strength,flip=False):
    # a gradient card: seen only in reflections, it gives the glass a soft sweep instead of a hard bar
    bpy.ops.mesh.primitive_plane_add(size=1,location=loc); o=bpy.context.object; o.scale=(sx,sy,1)
    o.rotation_euler=(Vector(at)-Vector(loc)).to_track_quat('Z','Y').to_euler()
    m=bpy.data.materials.new('card'); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear()
    out=nt.nodes.new('ShaderNodeOutputMaterial'); em=nt.nodes.new('ShaderNodeEmission'); tc=nt.nodes.new('ShaderNodeTexCoord'); sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    ramp=nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position=0.15 if not flip else 0.0; ramp.color_ramp.elements[1].position=1.0 if not flip else 0.85
    if flip: ramp.color_ramp.elements[0].color=(1,1,1,1); ramp.color_ramp.elements[1].color=(0,0,0,1)
    mul=nt.nodes.new('ShaderNodeMath'); mul.operation='MULTIPLY'; mul.inputs[1].default_value=strength
    nt.links.new(tc.outputs['UV'],sep.inputs[0]); nt.links.new(sep.outputs['X'],ramp.inputs[0]); nt.links.new(ramp.outputs[0],mul.inputs[0]); nt.links.new(mul.outputs[0],em.inputs['Strength']); nt.links.new(em.outputs[0],out.inputs[0])
    o.data.materials.append(m); o.visible_camera=False; o.visible_diffuse=False
CARD={'hero':((4.2,-4.6,1.4),(0,0,0.1),7,4,1.6),'low':((3.6,-5.2,0.9),(0,0,0.1),7,3.5,1.6),'front':((0,-7,3.2),(0,0,0.1),6,3.2,1.3),'q':((-4,5,2.0),(0,0,0.1),7,4,1.2),'side':((9,-3,2),(0.7,0.5,0),6,4,1.0),'top':((0,-3,8),(0,0.5,0),6,5,0.8)}
card(*CARD[VIEW])
cam=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
V={'hero':((-2.7,-3.9,1.05),(0.05,0.35,0.0),85,0.6),'front':((0,-9,0.25),(0,0,0.02),200,0.4),'side':((9,0.5,0.1),(0,0.5,0.05),200,0.45),'top':((0.0,0.5,9),(0,0.5,0),200,0.85),'q':((3.2,3.6,1.3),(0,0.2,0.0),85,0.6),'low':((-1.9,-4.2,0.12),(0.0,0.3,0.03),100,0.5)}
loc,at,fl,asp=V[VIEW]
co.location=loc; co.rotation_euler=(Vector(at)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); cam.lens=fl; cam.sensor_width=36
sc.render.resolution_x=W; sc.render.resolution_y=int(W*asp); sc.render.filepath=f'/tmp/mass/{NAME}_{PRINT}_{VIEW}_{BODY}.png'; sc.render.image_settings.file_format='PNG'
bpy.ops.render.render(write_still=True)
