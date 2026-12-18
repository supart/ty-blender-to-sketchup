"""Runs inside Blender's Python. No changes are saved to the user's source."""
import sys, json, math
from pathlib import Path
import bpy, bmesh
from mathutils import Vector

src, dest, factor, mode = sys.argv[sys.argv.index('--')+1:]
src, dest = Path(src), Path(dest)
if src.suffix.lower() != '.blend':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    load = {'.fbx':bpy.ops.import_scene.fbx,'.glb':bpy.ops.import_scene.gltf,
            '.gltf':bpy.ops.import_scene.gltf,'.obj':bpy.ops.wm.obj_import}
    if 'FINISHED' not in load[src.suffix.lower()](filepath=str(src)):
        raise RuntimeError('Import failed')
scene = bpy.context.scene
units = scene.unit_settings
scale = (units.scale_length if units.system != 'NONE' else 1.0)*float(factor)/.0254
assert scale>0 and math.isfinite(scale)
materials, entries, warnings = {}, [], []
def rgb(c):
    return [round(255*max(0,min(1,12.92*t if t<.0031308 else 1.055*t**(1/2.4)-.055))) for t in c[:3]]
def material(mat):
    if not mat:return ''
    key=mat.name_full
    if key in materials:return key
    color, opacity, image = mat.diffuse_color,mat.diffuse_color[3],None
    if mat.use_nodes:
        bs=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if bs:
            color=bs.inputs['Base Color'].default_value
            opacity=bs.inputs['Alpha'].default_value
            if bs.inputs['Base Color'].is_linked:
                t=bs.inputs['Base Color'].links[0].from_node
                if t.type=='TEX_IMAGE':image=t.image
                else:warnings.append('Simplified shader: '+key)
    data=dict(rgb=rgb(color),alpha=opacity)
    if image and mode!='plain':
        try:
            raw=bytes(image.packed_file.data) if image.packed_file else Path(bpy.path.abspath(image.filepath, library=image.library)).read_bytes()
            ext='png' if raw.startswith(b'\x89PNG') else 'jpg' if raw.startswith(b'\xff\xd8') else None
            if not ext:raise ValueError('Use packed PNG or JPEG')
            file='map_%04d.'%len(materials)+ext
            (dest/file).write_bytes(raw)
            data['image']=file
        except Exception as e:
            warnings.append(f'No texture {key}: {e}')
    materials[key]=data
    return key
def save_mesh(obj,matrix,mesh,idx):
    is_slab=obj.original.get('IfcClass')=='IfcSlab'
    source_area_m2=None
    if is_slab:
        mesh.calc_loop_triangles()
        basis=matrix.to_3x3()
        unit=(units.scale_length if units.system!='NONE' else 1.0)*float(factor)
        source_area_m2=sum(((basis@(mesh.vertices[t.vertices[1]].co-mesh.vertices[t.vertices[0]].co)).cross(
            basis@(mesh.vertices[t.vertices[2]].co-mesh.vertices[t.vertices[0]].co))).length*.5*unit*unit
            for t in mesh.loop_triangles)
    obj_mats=list(obj.material_slots)
    slots=[material(s.material) for s in obj_mats] if obj_mats else [material(m) for m in mesh.materials]
    has_texture=any(materials.get(n,{}).get('image') for n in slots)
    if is_slab:
        # Bevel evaluation can create nearly coincident vertices on large
        # slab faces. Collapse those edges before writing, keeping the face.
        # Preserve the slab boundary and opening loops by triangulating faces
        # without dissolving coplanar edges across the whole mesh.
        bm=bmesh.new()
        try:
            bm.from_mesh(mesh)
            tolerance=.000027/((units.scale_length if units.system!='NONE' else 1.0)*float(factor))
            bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=tolerance)
            bmesh.ops.dissolve_degenerate(bm,dist=tolerance,edges=list(bm.edges))
            bmesh.ops.triangulate(bm,faces=list(bm.faces))
            bm.to_mesh(mesh)
        finally:bm.free()
    elif mode!='keep' and not has_texture:
        bm=bmesh.new()
        try:
            bm.from_mesh(mesh)
            bmesh.ops.dissolve_limit(bm,angle_limit=math.radians(.05),
                verts=list(bm.verts),edges=list(bm.edges),delimit={'MATERIAL','SEAM','SHARP','NORMAL'})
            bm.to_mesh(mesh)
        finally:bm.free()
    if not mesh.polygons:return
    mirror=matrix.to_3x3().determinant()<0
    xyz=[tuple(float(t)*scale for t in matrix.to_3x3()@v.co) for v in mesh.vertices]
    org=[float(t)*scale for t in matrix.translation]
    uv=mesh.uv_layers.active if has_texture else None
    faces=[]
    for p in mesh.polygons:
        name=slots[p.material_index] if p.material_index<len(slots) else ''
        loops=list(p.loop_indices)
        if mirror:loops.reverse()
        indices=[mesh.loops[i].vertex_index for i in loops]
        coords=[tuple(uv.data[i].uv) for i in loops] if uv and materials.get(name,{}).get('image') else None
        faces.append([indices,name,p.use_smooth,coords])
    coll=obj.original.users_collection
    tag=coll[0].name if coll else 'Model'
    file='part_%06d.json'%len(entries)
    (dest/file).write_text(json.dumps([xyz,faces],ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
    entries.append(dict(file=file,name=obj.name,tag=tag,org=org,ifc=bool('GlobalId' in obj.original),
       global_id=obj.original.get('GlobalId'),ifc_class=obj.original.get('IfcClass'),
       storey=obj.original.get('Storey'),source_surface_m2=source_area_m2,
       lo=[min(s)+org[i] for i,s in enumerate(zip(*xyz))],
       hi=[max(s)+org[i] for i,s in enumerate(zip(*xyz))],faces=len(faces)))
bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()
for idx,inst in enumerate(graph.object_instances):
    ob=inst.object
    if ob.type not in {'MESH','CURVE','SURFACE','FONT','META'} or not inst.show_self:continue
    if not inst.is_instance and not ob.original.visible_get():continue
    mesh=ob.to_mesh()
    try:
        if mesh:save_mesh(ob,inst.matrix_world.copy(),mesh,idx)
    finally:ob.to_mesh_clear()
if not entries:raise RuntimeError('No visible faces in active scene/view layer')
(dest/'scene.json').write_text(json.dumps(dict(entries=entries,materials=materials,warnings=warnings),ensure_ascii=False),encoding='utf8')
print('Visible parts',len(entries),'faces',sum(e['faces'] for e in entries))
