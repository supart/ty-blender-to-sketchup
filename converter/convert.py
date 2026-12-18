"""TY Blender to SketchUp 2017 converter. OpenSKP 1.11.0."""
import argparse, json, os, shutil, subprocess, sys, math, tempfile, collections, glob
from pathlib import Path
from openskp import SkpFile
from openskp.health import health_report
from openskp._blank_document import build_blank_v17,ClassicDefaults
from openskp.create import SkpBuilder, SkpWriteError
ROOT=Path(__file__).resolve().parent

def blender(given):
    if given:return given
    if os.getenv('BLENDER_EXE'):return os.environ['BLENDER_EXE']
    ini=ROOT/'blender-path.txt'
    if ini.exists():return ini.read_text(encoding='utf-8-sig').strip().strip('"')
    if shutil.which('blender'):return shutil.which('blender')
    exes=sorted(glob.glob(os.environ.get('ProgramFiles','C:/Program Files')+'/Blender Foundation/Blender */blender.exe'),reverse=True)
    if exes:return exes[0]
    mac=Path('/Applications/Blender.app/Contents/MacOS/Blender')
    if mac.exists():return str(mac)
    from tkinter.filedialog import askopenfilename
    path=askopenfilename(title='请选择 Blender 安装目录中的 blender.exe')
    if not path:sys.exit('Blender not found')
    return path

def pins(points,uv):
    if not uv:return None
    for i in range(1,len(uv)-1):
        u,v=uv[0];a,b=uv[i];c,d=uv[i+1]
        if abs((a-u)*(d-v)-(b-v)*(c-u))>1e-9:
            return [(points[k],uv[k]) for k in (0,i,i+1)]
    return None

def soften_slab_diagonals(group,faces):
    # OpenSKP reuses the first edge written at each vertex pair.
    # Only soften shared edges within one material and one plane.
    neighbors=collections.defaultdict(list)
    for pts,material,_,_ in faces:
        a,b,c=pts
        x,y,z=(b[i]-a[i] for i in range(3))
        u,v,w=(c[i]-a[i] for i in range(3))
        normal=(y*w-z*v,z*u-x*w,x*v-y*u)
        length=math.hypot(*normal)
        if not length:continue
        unit=tuple(t/length for t in normal)
        for p,q in [(a,b),(b,c),(c,a)]:
            neighbors[tuple(sorted((p,q)))].append((material,unit))
    for edge,sides in neighbors.items():
        if len(sides)!=2:continue
        (m,n),(other,k)=sides
        if m==other and math.dist(n,k)<.0001:
            group.add_polyline(edge,soft_edges=True,smooth_edges=True)

def write(tmp,out):
    scene=json.loads((tmp/'scene.json').read_text(encoding='utf8'))
    entries=scene['entries']
    low=[min(p['lo'][j] for p in entries) for j in range(3)]
    high=[max(p['hi'][j] for p in entries) for j in range(3)]
    center=tuple((a+b)/2 for a,b in zip(low,high));d=max(1,math.dist(low,high))
    building=[e for e in entries if e.get('ifc')] or entries
    blo=[min(p['lo'][j] for p in building) for j in range(3)]
    bhi=[max(p['hi'][j] for p in building) for j in range(3)]
    bc=tuple((a+b)/2 for a,b in zip(blo,bhi));bd=max(1,math.dist(blo,bhi))
    eye=tuple(t+d*k for t,k in zip(center,(1,-1,1)))
    up=(-1/math.sqrt(6),1/math.sqrt(6),2/math.sqrt(6))
    sk=SkpBuilder(build_blank_v17(ClassicDefaults(camera_eye=eye,camera_target=center,camera_up=up,
        camera_perspective=False,camera_ortho_height=1.12*d)))
    sk.set_document_options(length_unit=2,length_precision=1)
    materials={'':None};textures=set()
    for n,m in scene['materials'].items():
        alpha=max(0.,min(1.,m['alpha']))
        if m.get('image'):
            materials[n]=sk.add_texture_material(n,str(tmp/m['image']),filename=m['image'],
                    applied_width=1/.0254,applied_height=1/.0254,opacity=alpha if alpha<1 else None)
            textures.add(n)
        else: materials[n]=sk.add_material(n,m['rgb'],opacity=alpha if alpha<1 else None)
    layers={t:sk.add_layer('SU · '+t) for t in sorted({e['tag'] for e in entries})}
    skipped=collections.Counter();fallback=0;groups=0;total=0
    for part in entries:
        verts,faces=json.loads((tmp/part['file']).read_text(encoding='utf8'))
        seen=set();valid=[]
        for ids,n,soft,uv in faces:
            points=[tuple(verts[k]) for k in ids]
            key=frozenset(points)
            if len(key)<3 or len(key)!=len(points) or key in seen or any(math.dist(a,b)<.00105 for a,b in zip(points,points[1:]+points[:1])):
                skipped[part['name']]+=1;continue
            seen.add(key);valid.append((points,n,soft,uv))
        slab=part.get('ifc_class')=='IfcSlab'
        if not valid:
            if slab:raise RuntimeError('Empty slab: '+part['name'])
            continue
        with sk.add_group(part['name'],translation=tuple(part['org']),layer=layers[part['tag']]) as g:
            if slab:soften_slab_diagonals(g,valid)
            for pts,n,soft,uv in sorted(valid,key=lambda f:f[2]):
                mid=materials[n]
                kw=dict(material=mid,back_material=mid,soft_edges=soft,smooth_edges=soft)
                pin=pins(pts,uv)
                if n in textures and not pin:fallback+=1
                try:
                    if pin:
                        try:g.add_face(pts,front_uv=pin,back_uv=pin,**kw)
                        except SkpWriteError:
                            fallback+=1;g.add_face(pts,auto_triangulate=True,**kw)
                    else:g.add_face(pts,auto_triangulate=True,**kw)
                except SkpWriteError as ex:
                    if not any(w in str(ex).lower() for w in ['collinear','degenerate','zero','coincident','too close']):raise
                    skipped[part['name']]+=1;continue
                total+=1
        groups+=1
        if slab and skipped[part['name']]:
            raise RuntimeError('Slab export lost faces: '+part['name'])
        if groups%25==0:print('Groups',groups,flush=True)
    if not total:raise RuntimeError('No valid faces, check scale')
    beye=tuple(t+bd*k for t,k in zip(bc,(1,-1,1)))
    sk.add_scene('01  建筑轴测',beye,bc,up,perspective=False,ortho_height=1.2*bd)
    sk.add_scene('02  场地轴测',eye,center,up,perspective=False,ortho_height=1.12*d)
    sk.add_scene('03  建筑顶视',(bc[0],bc[1],bc[2]+2*bd),bc,(0.,1.,0.),perspective=False,ortho_height=1.2*bd)
    sk.save(str(tmp/'result.skp'))
    del sk
    model=SkpFile.open(tmp/'result.skp').parse()
    report=health_report(model)
    if (len(model.root.instances)!=groups or report.broken_reference_count
            or report.missing_texture_material_count or report.unread_root_entities
            or report.empty_definition_count):
        raise RuntimeError('SKP read-back failed')
    lines=['SketchUp '+str(model.version),'Groups: '+str(groups),'Tags: '+str(len(layers)),
        'Faces: '+str(report.total_faces),'Textures: '+str(len(textures)),
        'Source X/Y/Z extents mm: '+str([round((b-a)*25.4,3) for a,b in zip(low,high)]),
        'Read-back health: '+str(report.verdict),'Empty groups: '+str(report.empty_definition_count),
        'Faces with default texture placement: '+str(fallback),'Skipped duplicate or tiny faces: '+str(sum(skipped.values())),
        *[f'{n}: {count} skipped' for n,count in skipped.items()],*scene['warnings']]
    text='\n'.join(lines)
    with out.open('xb') as dst,(tmp/'result.skp').open('rb') as src:shutil.copyfileobj(src,dst)
    out.with_suffix('.report.txt').write_text(text,encoding='utf-8-sig')
    out.with_suffix('.manifest.json').write_text(json.dumps(
        {'source_entries':entries,'skipped_faces':dict(skipped),
         'health_verdict':report.verdict,
         'broken_reference_count':report.broken_reference_count,
         'unread_root_entities':report.unread_root_entities,
         'missing_texture_material_count':report.missing_texture_material_count},
        ensure_ascii=False,indent=2),encoding='utf-8')
    print(text,'\nOK:',out,flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('source',nargs='*',type=Path)
    parser.add_argument('--blender')
    parser.add_argument('--scale',type=float,default=1.)
    parser.add_argument('--mode',choices=['edit','plain','keep'],default='edit')
    parser.add_argument('--output-dir',help='Directory for SketchUp model and report')
    args=parser.parse_args()
    if not args.source:
        from tkinter.filedialog import askopenfilenames
        args.source=[Path(s) for s in askopenfilenames(title='选择要转换的模型',filetypes=[('Model','*.blend *.fbx *.glb *.gltf *.obj')])]
    if not args.source:return
    exe=blender(args.blender)
    for src in args.source:
        src=src.resolve(strict=True)
        if src.suffix.lower() not in {'.blend','.glb','.gltf','.fbx','.obj'}:raise ValueError('Unsupported model')
        output_dir=Path(args.output_dir).expanduser().resolve() if args.output_dir else src.parent
        output_dir.mkdir(parents=True,exist_ok=True)
        out=output_dir/(src.stem+'_SU.skp')
        i=1
        while (out.exists() or out.with_suffix('.report.txt').exists()
               or out.with_suffix('.manifest.json').exists()):
            i+=1;out=output_dir/(src.stem+f'_SU_{i}.skp')
        with tempfile.TemporaryDirectory(prefix='SU_') as t:
            cmd=[exe,'--background','--factory-startup','--disable-autoexec']
            if src.suffix.lower()=='.blend':cmd.append(str(src))
            cmd+=['--python-exit-code','1','--python',str(ROOT/'extract.py'),'--',str(src),t,str(args.scale),args.mode]
            subprocess.run(cmd,check=True)
            write(Path(t),out)
if __name__=='__main__':main()
