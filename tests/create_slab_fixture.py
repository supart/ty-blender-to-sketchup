"""Create a temporary IFC slab with a near-coincident edge."""
import sys
import bpy

args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
if len(args)!=1:
    raise SystemExit("Usage: blender --python create_slab_fixture.py -- OUTPUT.blend")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system="METRIC"
scene.unit_settings.scale_length=1.0

# A 2 m by 1 m slab, 200 mm thick, with a 0.01 mm collinear edge.
ring=[(0,0),(0.00001,0),(2,0),(2,1),(0,1)]
vertices=[(x,y,z) for z in (0,0.2) for x,y in ring]
faces=[(4,3,2,1,0),(5,6,7,8,9)]
for i in range(5):
    j=(i+1)%5
    faces.append((i,j,j+5,i+5))

mesh=bpy.data.meshes.new("IFC slab with tiny edge")
mesh.from_pydata(vertices,[],faces)
mesh.update()
slab=bpy.data.objects.new("Regression slab · 0.01 mm edge",mesh)
scene.collection.objects.link(slab)
slab["IfcClass"]="IfcSlab"
slab["GlobalId"]="test-slab-001"
slab["Storey"]="F1"

bpy.ops.wm.save_as_mainfile(filepath=args[0])
