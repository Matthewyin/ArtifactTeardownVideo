"""由 Blender 工厂启动，禁用自动脚本。每帧从装配基准求值。"""
import bpy
import bmesh
import sys
import json
import math
import hashlib
import struct
import numpy as np
from math import sin, cos, pi, radians
from mathutils import Vector as V, Matrix as M
from mathutils.bvhtree import BVHTree
from pathlib import Path

job=json.loads(Path(sys.argv[-1]).read_text())
parts=job["components"]["parts"]
unit={"m":1,"cm":.01,"mm":.001}[job["components"]["unit"]]
byid={p["id"]:p for p in parts}
scene=bpy.context.scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene.render.engine="CYCLES"
scene.cycles.samples=job["samples"]
scene.cycles.max_bounces=3
scene.cycles.use_denoising=True
scene.render.threads_mode="FIXED"
scene.render.threads=5
scene.render.film_transparent=True
W,H=job["size"]
wide=W>H
scene.render.resolution_x=W
scene.render.resolution_y=H
scene.render.pixel_aspect_x=scene.render.pixel_aspect_y=1
scene.render.resolution_percentage=100
scene.render.fps=30
scene.view_layers[0].use_pass_object_index=True
scene.world.color=(.3,.32,.36)
scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.27,.29,.34,1)
# 线性基色、金属度、粗糙度
library={
 "jade":("97b79a",0,.24),"bronze":("987248",.78,.38),"ceramic":("d4e0dc",0,.19),
 "gold":("f4b856",1,.22),"silver":("e4e6e9",1,.21),"iron":("79736f",.86,.46),
 "lacquer":("821e16",0,.18),"wood":("834320",0,.58),"fabric":("9f7755",0,.9),
 "metal":("8ea7b6",.88,.28),"plastic":("c45335",0,.35),"rubber":("212429",0,.78),
 "glass":("aaddf0",0,.09),"pcb":("106546",.17,.42),"brass":("db9e42",.85,.25)}
def color(h):
    return tuple((x/255)**2.2 for x in bytes.fromhex(h))+(1,)

def material(p):
    kind=p["material"]
    h,m,r=library[kind]
    mat=bpy.data.materials.new(p["id"])
    mat.use_nodes=True
    tree=mat.node_tree
    def node(n):return tree.nodes.new("ShaderNode"+n)
    def link(a,b):tree.links.new(a,b)
    b=tree.nodes.get("Principled BSDF").inputs
    b["Metallic"].default_value=m
    b["Roughness"].default_value=r
    if kind=="jade":
        b["Subsurface Weight"].default_value=.18
        b["Subsurface Scale"].default_value=.004
    if kind=="glass":b["Transmission Weight"].default_value=.91
    noise=node("TexNoise")
    noise.inputs["Scale"].default_value=14
    noise.inputs["Detail"].default_value=6
    ramp=node("ValToRGB")
    ramp.color_ramp.elements[0].color=color(h)
    ramp.color_ramp.elements[0].position=.39
    ramp.color_ramp.elements[1].position=.63
    ramp.color_ramp.elements[1].color=color("327366" if kind=="bronze" else "b8986a")
    link(noise.outputs["Fac"],ramp.inputs[0])
    ctrl=node("MixRGB")
    ctrl.name="CTRL_PATINA"
    ctrl.inputs[1].default_value=color(h)
    link(ramp.outputs[0],ctrl.inputs[2])
    link(ctrl.outputs[0],b["Base Color"])
    bump=node("Bump")
    bump.inputs["Distance"].default_value=.0004
    bump.inputs["Strength"].default_value=p.get("wear",.14)
    link(noise.outputs["Fac"],bump.inputs["Height"])
    link(bump.outputs[0],b["Normal"])
    if p.get("texture"):
        tex=node("TexImage")
        tex.image=bpy.data.images.load(str(Path(p["texture"]).resolve()))
        link(tex.outputs[0],b["Base Color"])
    return mat

def involute(p):
    # 直齿圆柱齿轮，标准齿顶高一个模数、齿根高 1.25 个模数。
    z,m=p["teeth"],p["module"]
    pitch=m*z/2
    pressure=radians(p["pressure"])
    root=pitch-1.25*m
    rb=pitch*cos(pressure)
    tip=pitch+m
    half=pi/(2*z)-p["backlash"]/(4*pitch)
    def angle(r):
        a=math.acos(min(1,rb/r))
        return half+math.tan(pressure)-pressure-math.tan(a)+a
    flank=[(root,angle(root))]
    for r in np.linspace(max(rb,root)+.00001,tip,13):flank.append((r,angle(r)))
    for tooth in range(z):
        a=2*pi*tooth/z+p.get("phase",0)
        for r,b in flank:yield a-b,r/tip
        for r,b in reversed(flank):yield a+b,r/tip

def ring(p):
    teeth=p.get("teeth",0)
    profile=list(involute(p)) if teeth else [(2*pi*j/96,1) for j in range(96)]
    n=len(profile)
    vertices=[]
    faces=[]
    for j,(angle,radius) in enumerate(profile):
        x,y=cos(angle),sin(angle)
        if p["shape"]=="cong":radius=1/max(abs(x),abs(y))
        for r,z in [(radius,-1),(radius,1),(p.get("bore",.4),1),(p.get("bore",.4),-1)]:
            vertices.append((r*x,r*y,z))
        for k in range(4):
            a=j*4+k
            b=j*4+(k+1)%4
            faces.append((a,(a+4)%(n*4),(b+4)%(n*4),b))
    mesh=bpy.data.meshes.new(p["id"])
    mesh.from_pydata(vertices,[],faces)
    obj=bpy.data.objects.new(p["id"],mesh)
    scene.collection.objects.link(obj)
    return obj

def imported(p):
    path=Path(p["file"]).resolve()
    ext=path.suffix.lower()
    before=set(bpy.data.objects)
    if ext==".blend":
        with bpy.data.libraries.load(str(path),link=False) as (src,dst):
            dst.meshes=[p["mesh"]]
        obj=bpy.data.objects.new("piece",dst.meshes[0])
        scene.collection.objects.link(obj)
    elif ext==".obj":bpy.ops.wm.obj_import(filepath=str(path))
    elif ext==".fbx":bpy.ops.import_scene.fbx(filepath=str(path),use_anim=False,use_image_search=False)
    elif ext==".glb":bpy.ops.import_scene.gltf(filepath=str(path))
    else:raise ValueError(ext)
    created=list(set(bpy.data.objects)-before)
    meshes=[o for o in created if o.type=="MESH" and ("mesh" not in p or o.name==p["mesh"] or ext==".blend")]
    if not meshes:raise ValueError("缺指定网格")
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        mat=o.matrix_world.copy()
        o.parent=None
        o.matrix_world=mat
        o.select_set(True)
    for o in created:
        if o not in meshes:bpy.data.objects.remove(o,do_unlink=True)
    bpy.context.view_layer.objects.active=meshes[0]
    if len(meshes)>1:bpy.ops.object.join()
    obj=meshes[0]
    obj.animation_data_clear()
    obj.modifiers.clear()
    obj.constraints.clear()
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    return obj

def clip(bm,plane):
    cut=bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
        plane_co=V(plane[0])*unit,plane_no=V(plane[1]),clear_outer=True,dist=1e-7)
    edges=[e for e in cut["geom_cut"] if isinstance(e,bmesh.types.BMEdge) and e.is_boundary]
    if edges:bmesh.ops.holes_fill(bm,edges=edges)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))

def build(p):
    if p.get("file"):o=imported(p)
    elif p["shape"] in ("ring","gear","cong"):o=ring(p)
    else:
        {"box":bpy.ops.mesh.primitive_cube_add,"sphere":bpy.ops.mesh.primitive_uv_sphere_add,
         "cylinder":bpy.ops.mesh.primitive_cylinder_add,"cone":bpy.ops.mesh.primitive_cone_add}[p["shape"]]()
        o=bpy.context.object
    o.name=p["object"]
    bm=bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(M.Rotation(radians(p.get("yaw",0)),4,'Z'))
    v=np.array([tuple(x.co) for x in bm.verts])
    size=np.ptp(v,axis=0)
    planar=size<1e-9
    if planar.any() and (planar.sum()!=1 or not p.get("wall")):raise ValueError("零厚度模型")
    if p.get("shape")=="gear":size[:2]=2
    size[planar]=1
    bm.transform(M.Translation(-V((v.min(0)+v.max(0))/2)))
    bm.transform(M.Diagonal([*(np.array(p["size"])*unit/size),1]))
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=p.get("weld",.00002))
    if p.get("cut"):clip(bm,p["cut"])
    if p.get("wall"):
        bmesh.ops.solidify(bm,geom=list(bm.faces),thickness=p["wall"]*unit)
        if planar.any():
            v=np.array([tuple(x.co) for x in bm.verts])
            bm.transform(M.Translation(-V((v.min(0)+v.max(0))/2)))
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if any(not e.is_manifold for e in bm.edges) or not bm.faces:raise ValueError("非闭合 "+o.name)
    bm.to_mesh(o.data)
    bm.free()
    o.data.materials.clear()
    o.data.materials.append(material(p))
    bevel=o.modifiers.new("倒角","BEVEL")
    bevel.width=(.035 if p.get("teeth") else min(p["size"])*.035)*unit
    bevel.segments=3
    o.modifiers.new("法线","WEIGHTED_NORMAL")
    return o

def motif(p,m):
    bpy.ops.mesh.primitive_plane_add()
    obj=bpy.context.object
    obj.name=m["id"]
    obj.data.materials.append(material(dict(id=m["id"],texture=m["image"],material=p["material"])))
    i=m["face"]-1
    w,d,h=p["size"]
    if i%2:w,d=d,w
    u,v=m["uv"]
    mat=M.Rotation(i*pi/2,4,'Z')@M.Translation(V(((u-.5)*w,-.5005*d,(v-.5)*h))*unit)@M.Rotation(pi/2,4,'X')
    mat=mat@M.Diagonal([unit*x/2 for x in m["size"]]+[1,1])
    return obj,mat

objects={}
mini={}
base={}
decals={}
indices={}
for p in parts:
    k=p["id"]
    obj=objects[k]=build(p)
    base[k]=obj.data
    obj.pass_index=indices[k]=len(indices)+1
    mini[k]=obj.copy()
    if wide:
        for slot in mini[k].material_slots:
            material_copy=slot.material.copy()
            slot.link="OBJECT"
            slot.material=material_copy
    mini[k].name="mini-"+k
    mini[k].pass_index=10000+indices[k]
    scene.collection.objects.link(mini[k])
    for m in p.get("motifs",[]):
        d,mat=motif(p,m)
        d.pass_index=indices[m["id"]]=len(indices)+1
        decals[m["id"]]=(d,k,mat)

decal_base={name:d.data for name,(d,k,m) in decals.items()}
bpy.ops.object.light_add(type="POINT",location=(0,0,.165))
flame=bpy.context.object
flame.data.color=(1,.35,.06)
flame.data.shadow_soft_size=.012
flame.data.energy=0
bpy.ops.object.camera_add()
cam=scene.camera=bpy.context.object
cam.data.type="ORTHO"
cam.data.sensor_fit="HORIZONTAL" if wide else "VERTICAL"
cam.data.clip_start=.0001
cam.data.clip_end=1000
lights=[]
for pos,power,size in [((-2,-3,4),350,3),((3,-1,2),180,2),((1,3,3),450,2)]:
    bpy.ops.object.light_add(type="AREA",location=pos)
    l=bpy.context.object
    l.rotation_euler=(-V(pos)).to_track_quat('-Z','Y').to_euler()
    l.data.energy=power
    l.data.size=size
    lights.append(l)
rest={}
for p in parts:
    rest[p["id"]]=rest.get(p["parent"],M.Identity(4))@M.Translation(V(p["position"])*unit)
lo,hi=[V(fn([tuple(rest[k]@V(pt)) for k,o in objects.items() for pt in o.bound_box],axis=0)) for fn in (np.min,np.max)]
center=(lo+hi)/2
span=(hi-lo).length
for k,o in objects.items():o.matrix_world=rest[k]
if job.get("custom"):
    code=Path("custom.py").read_bytes()
    if hashlib.sha256(code).hexdigest()!=job["custom"]:raise ValueError("定制程序已变化")
    hooks={}
    exec(compile(code,"custom.py","exec"),hooks)
if job.get("blend"):
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(job["blend"]).resolve()),copy=True)

def phase(a,t):
    pts=a.get("curve",[[0,0],[.4,1],[.6,1],[1,0]])
    if t<=pts[0][0]:return pts[0][1]
    for (x,y),(u,v) in zip(pts,pts[1:]):
        if t<=u:
            q=(t-x)/(u-x)
            return y+(v-y)*q*q*(3-2*q)
    return pts[-1][1]

def enclosed(point,bvh):
    direction=V((.371,.502,.853)).normalized()
    hits=0
    while True:
        hit,_,_,dist=bvh.ray_cast(point,direction)
        if hit is None:return hits%2==1
        point=hit+direction*1e-6
        hits+=1
        if hits>256:raise ValueError("内外测试不收敛")

def collisions(phase,f,shot):
    deps=bpy.context.evaluated_depsgraph_get()
    trees={}
    reports=[]
    for k,o in objects.items():
        p=byid[k]
        if p["role"]!="physical":continue
        mat=o.matrix_world
        ev=o.evaluated_get(deps)
        mesh=ev.data
        vertices=[mat@v.co for v in mesh.vertices]
        tree=BVHTree.FromPolygons(vertices,[list(face.vertices) for face in mesh.polygons])
        for other,(bvh,sample) in trees.items():
            if tree.overlap(bvh) or enclosed(vertices[0],bvh) or enclosed(sample,tree):
                raise ValueError(f"{phase} 交叠 {k} {other} F{f}")
            if phase=="物理" and p.get("contact_with")==other and (f in (0,job["total"]-1) or shot.get("mesh_contact")):
                distance=min(bvh.find_nearest(v)[3] for v in vertices)/unit
                if abs(distance-p["gap"])>p["tolerance"]:raise ValueError(f"接触间隙不符 {k} {distance} F{f}")
                reports.append(dict(a=k,b=other,gap=distance))
        trees[k]=tree,vertices[0]
    return reports

def update(s,f):
    t=(f-s["start"])/max(1,s["end"]-s["start"]-1)
    az=radians(s.get("wide_azimuth",s.get("azimuth",12)) if wide else s.get("azimuth",12))
    tilt=radians(s.get("elevation",28))
    focus=None
    world={}
    pivots={}
    rotations={}
    section={}
    angles={}
    light=0
    for p in parts:
        k=p["id"]
        o=objects[k]
        if o.data!=base[k]:
            old=o.data
            o.data=base[k]
            bpy.data.meshes.remove(old)
        b=o.active_material.node_tree.nodes.get("Principled BSDF").inputs
        b["Alpha"].default_value=1
        b["Emission Strength"].default_value=0
        o.active_material.node_tree.nodes["CTRL_PATINA"].inputs[0].default_value=s.get("age",p.get("age",0))
        axis=V(p["axis"])
        pivot=M.Translation(V(p.get("joint",[0,0,0]))*unit)
        offset=V((0,0,0))
        angle=travel=0
        for a in s["actions"]:
            if a["target"]!=k:continue
            kind=a["type"]
            q=phase(a,t)
            amount=q*a.get("amount",1)
            if kind=="assemble" and "curve" not in a:
                amount=a["amount"]*(1-t*t*(3-2*t))
            if kind=="orbit":az+=radians(amount)
            elif kind=="focus":focus=(k,q,a.get("side","auto"))
            elif kind in ("explode","assemble","extract","slide"):
                travel+=amount
            elif kind in ("rotate","hinge","gear","wheel","screw","linkage","gait"):
                deg=amount
                if kind=="gear":deg*=-a["driver_teeth"]/p["teeth"]
                angle+=deg
                if kind=="screw":travel+=deg/360*a["pitch"]
                if kind=="wheel":offset.x+=radians(deg)*a["radius"]*unit
                if kind=="gait":offset.z+=abs(sin(radians(deg)))*a["lift"]*unit
                if kind=="linkage":
                    x=radians(deg)
                    r,l=a["crank"],a["rod"]
                    offset.x+=(r*cos(x)+math.sqrt(l*l-(r*sin(x))**2)-r-l)*unit
                    angle-=deg
            elif kind=="baked":
                cache=json.loads(Path(a["cache"]).read_text())
                if cache["source"]!=a["source"]:raise ValueError("检查点版本错误")
                offset+=V(cache["frames"][str(f)])*unit
            elif kind=="section" and q>.001:
                o.data=base[k].copy()
                bm=bmesh.new()
                bm.from_mesh(o.data)
                section[k]=-p["size"][1]*(1-q)*.51
                clip(bm,[[0,section[k],0],[0,-1,0]])
                bm.to_mesh(o.data)
                bm.free()
            elif kind=="xray":b["Alpha"].default_value=1-.78*q
            elif kind=="ignite":
                light=q
                b["Emission Color"].default_value=(1,.27,.025,1)
                b["Emission Strength"].default_value=5*q
                b["Alpha"].default_value=q
            elif kind=="highlight":
                b["Emission Color"].default_value=(1,.48,.08,1)
                b["Emission Strength"].default_value=q*.65
            elif kind in ("beam","fluid","smoke"):
                path=a["path"]
                z=q*(len(path)-1)
                j=min(int(z),len(path)-2)
                offset+=V(path[j]).lerp(V(path[j+1]),z-j)*unit
                b["Alpha"].default_value=sin(pi*q)**2
                b["Emission Color"].default_value=(1,.55,.17,1)
                b["Emission Strength"].default_value=2 if kind=="beam" else .3
            elif kind=="restore":
                travel*=1-q
                angle*=1-q
                offset*=1-q
        for value,field in ((travel,"travel_limits"),(angle,"angle_limits")):
            low,high=p.get(field,p["limits"])
            if not low<=value<=high:raise ValueError("超限 "+k)
        local=M.Translation(V(p["position"])*unit+offset+axis*travel*unit)@pivot@M.Rotation(radians(angle),4,axis)@pivot.inverted()
        world[k]=world.get(p["parent"],M.Identity(4))@local
        o.matrix_world=world[k]
        angles[k]=angle
        pivots[k]=list(world[k].translation)
        rotations[k]=list(world[k].to_quaternion())
    if f==job["total"]-1 and focus and focus[1]>.0001:raise ValueError("展示枢轴未复位")
    if job.get("custom"):hooks["frame"](scene,objects,f)
    bpy.context.view_layer.update()
    # 先核对物理姿态，展示变换不参与关节解算。
    trees={}
    deps=bpy.context.evaluated_depsgraph_get()
    for k,o in objects.items():
        p=byid[k]
        if p["role"]!="physical":continue
        mat=o.matrix_world
        if f==job["total"]-1:
            if o.data!=base[k] or o.hide_render:
                raise ValueError("实物状态未恢复 "+k)
            inputs=o.active_material.node_tree.nodes.get("Principled BSDF").inputs
            if inputs["Alpha"].default_value<.999 or inputs["Emission Strength"].default_value>1e-4:raise ValueError("材质未复原 "+k)
            diff=rest[k].inverted()@mat
            if diff.translation.length>p["tolerance"]*unit or diff.to_quaternion().angle>1e-4 or (diff.to_scale()-V((1,1,1))).length>1e-4:raise ValueError("复位失败 "+k)
    contacts=collisions("物理",f,s)
    if s.get("mesh_contact"):
        for a in s["actions"]:
            if a["type"]=="gear":
                phase_error=angles[a["target"]]*byid[a["target"]]["teeth"]+angles[a["driver"]]*a["driver_teeth"]
                if abs(phase_error)>1e-6:raise ValueError("齿轮相位错误")
                for row in contacts:row["phase_error"]=phase_error
    if job["stage"]=="orbit" and focus:
        az+=focus[1]*pi*.4
    direction=V((sin(az)*cos(tilt),-cos(az)*cos(tilt),sin(tilt)))
    rot=(-direction).to_track_quat('-Z','Y')
    right,up=rot@V((1,0,0)),rot@V((0,1,0))
    bounds=[rot.inverted()@(o.matrix_world@V(pt)-center) for o in objects.values() for pt in o.bound_box]
    extent=max(max(abs(v.x),abs(v.y)) for v in bounds)
    if wide:
        # 正交相机按横向视宽投影，留出上下安全区和两侧展示空间。
        scale=max(span*2.65,max(abs(v.x) for v in bounds)*4.8,max(abs(v.y) for v in bounds)*5.3)
    else:
        scale=max(span*2.35,extent*4.7)
    if job["stage"]=="section":
        for k,o in objects.items():
            o.location+=up*byid[k].get("layer_offset",0)*unit*sin(pi*t)**2
    if job["stage"]=="groups":
        for k,o in objects.items():
            o.location+=right*byid[k].get("group_offset",0)*unit*sin(pi*t)**2
    framing=center
    if wide:
        # 主视图和完整参照在相机平面分列，两者共用原装配姿态。
        side=focus[2] if focus else 1
        if side=="auto":side=1 if right.dot(world[focus[0]].translation-center)>=0 else -1
        if "mini_curve" in s:side=phase({"curve":s["mini_curve"]},t)
        framing=center-right*side*scale*.25
    if focus:
        k,q,side=focus
        if side=="auto":side=1 if right.dot(world[k].translation-center)>=0 else -1
        o=objects[k]
        pivot=o.matrix_world@(V(byid[k].get("display_pivot",[0,0,0]))*unit)
        target=framing+right*side*scale*(.286 if wide else .09)+up*scale*(.052 if wide else .12)+direction*scale*.22
        dst=pivot.lerp(target,q)+up*((.016 if wide else .045)*scale*sin(pi*q))
        gain=1+q*(min(4,(.265 if wide else .30)*scale/(V(byid[k]["size"]).length*unit))-1)
        o.matrix_world=M.Translation(dst)@M.Scale(gain,4)@M.Translation(-pivot)@o.matrix_world
    if focus or job["stage"] in ("groups","section"):
        bpy.context.view_layer.update()
        collisions("展示",f,s)
    for k,m in mini.items():
        m.hide_render=not wide and (not focus or focus[1]<.001) and "mini_curve" not in s or byid[k]["role"]=="display"
        if not m.hide_render:
            q,side=focus[1:] if focus else (1,1)
            if "mini_curve" in s:side=phase({"curve":s["mini_curve"]},t)
            if side=="auto":side=1 if right.dot(world[focus[0]].translation-center)>=0 else -1
            pos=framing-right*side*scale*(.337 if wide else .167)-up*scale*(.123 if wide else .188+.014*(1-side*side))
            m.matrix_world=M.Translation(pos)@M.Scale(scale*(.15 if wide else .125)/span,4)@M.Translation(-center)@rest[k]
    for name,(d,k,mat) in decals.items():
        d.matrix_world=objects[k].matrix_world@mat
        if d.data!=decal_base[name]:
            old=d.data
            d.data=decal_base[name]
            bpy.data.meshes.remove(old)
        d.hide_render=name not in s.get("motifs",decals)
        if k in section:
            # 将同一切平面转换到贴图局部空间，按有效表面裁掉面片。
            normal=mat.to_3x3().transposed()@V((0,-1,0))
            co=mat.inverted()@V((0,section[k]*unit,0))
            d.data=decal_base[name].copy()
            bm=bmesh.new()
            bm.from_mesh(d.data)
            bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),plane_co=co,plane_no=normal.normalized(),clear_outer=True,dist=1e-7)
            if not bm.faces:d.hide_render=True
            bm.to_mesh(d.data)
            bm.free()
    flame.data.energy=light*1.2
    cam.data.ortho_scale=scale
    cam.location=framing+direction*(span*5)+up*((-.0125 if wide else -.055)*scale)
    cam.rotation_euler=rot.to_euler()
    for l in lights:
        l.rotation_euler=(center-l.location).to_track_quat('-Z','Y').to_euler()
    bpy.context.view_layer.update()
    return dict(contacts=contacts,angles=angles,light=light,display={k:list(m.matrix_world.translation) for k,m in mini.items() if not m.hide_render},camera=[*cam.location,*cam.rotation_euler,scale],rotations=rotations,pivots=pivots,lights=[l.data.energy for l in lights],mini=any(not o.hide_render for o in mini.values()))

def index_pass(path):
    # 读取未压缩逐扫描线多层 EXR，编号与有遮挡的美术层同次采样。
    with open(path,"rb") as stream:
        def string():
            out=b""
            while True:
                c=stream.read(1)
                if not c:raise EOFError()
                if c==b"\0":return out
                out+=c
        def unpack(fmt):return struct.unpack(fmt,stream.read(struct.calcsize(fmt)))
        stream.read(8)
        attrs={}
        while name:=string():
            string()
            attrs[name]=stream.read(unpack("<I")[0])
        assert attrs[b"compression"]==b"\0"
        _,_,x,y=struct.unpack("<4i",attrs[b"dataWindow"])
        w,h=x+1,y+1
        if (w,h)!=(W,H):raise ValueError("编号层画幅不符")
        channels=attrs[b"channels"]
        offset=0
        while channels[0]:
            n,tail=channels.split(b"\0",1)
            fmt=struct.unpack("<i",tail[:4])[0]
            if b"IndexOB" in n or b"Object Index" in n:break
            offset+=w*(2 if fmt==1 else 4)
            channels=tail[16:]
        else:raise ValueError("缺主视图编号通道")
        ids=np.zeros((h,w),np.uint16)
        for address in unpack("<"+"Q"*h):
            stream.seek(address)
            row,length=unpack("<ii")
            stream.seek(offset,1)
            ids[row]=np.rint(np.fromfile(stream,dtype="<f4" if fmt==2 else "<f2",count=w))
        return ids

for frame in job["frames"]:
    f=frame["f"]
    prefix=frame["prefix"]
    scene.frame_set(f)
    shot=frame["shot"]
    if f>shot["start"]:
        for step in range(1,shot.get("substeps",2)):
            update(shot,f-1+step/shot.get("substeps",2))
    meta=update(shot,f)
    scene.cycles.samples=job["samples"] if f not in job.get("quality",[]) else 48
    meta.update(device=scene.cycles.device,samples=scene.cycles.samples,blender=bpy.app.version_string,width=W,height=H)
    setting=scene.render.image_settings
    setting.media_type="MULTI_LAYER_IMAGE"
    setting.file_format="OPEN_EXR_MULTILAYER"
    setting.color_depth="32"
    setting.exr_codec="NONE"
    setting.use_exr_interleave=True
    scene.render.filepath=str(Path(prefix+".exr").resolve())
    bpy.ops.render.render(write_still=True)
    ids=index_pass(prefix+".exr")
    np.save(prefix+".npy",ids,allow_pickle=False)
    setting.media_type="IMAGE"
    setting.file_format="PNG"
    setting.color_mode="RGBA"
    setting.color_depth="8"
    bpy.data.images["Render Result"].save_render(str(Path(prefix+".png").resolve()),scene=scene)
    if f not in job.get("quality",[]):Path(prefix+".exr").unlink()
    hashes={ext:hashlib.sha256(Path(prefix+ext).read_bytes()).hexdigest() for ext in (".png",".npy")}
    Path(prefix+".json").write_text(json.dumps(dict(**meta,indices=indices,hashes=hashes,signature=frame["signature"])))
