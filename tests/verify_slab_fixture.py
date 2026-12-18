"""Check the area and skipped-face count of the tiny-edge slab regression."""
import json
import sys
from collections import Counter
from pathlib import Path

from openskp import SkpFile
from openskp._core import triangulate_face_3d


def face_area(triangles):
    total=0.0
    for a,b,c in triangles:
        ab=[b[i]-a[i] for i in range(3)]
        ac=[c[i]-a[i] for i in range(3)]
        cross=(ab[1]*ac[2]-ab[2]*ac[1],
               ab[2]*ac[0]-ab[0]*ac[2],
               ab[0]*ac[1]-ab[1]*ac[0])
        total+=sum(x*x for x in cross)**0.5*.5
    return total


def main():
    if len(sys.argv)!=2:
        raise SystemExit("Usage: python verify_slab_fixture.py MODEL.skp")
    path=Path(sys.argv[1])
    model=SkpFile.open(path).parse()
    manifest=json.loads(path.with_suffix(".manifest.json").read_text())
    slab=next(e for e in manifest["source_entries"]
              if e.get("ifc_class")=="IfcSlab")
    definition=next(d for d in model.definitions.values()
                    if d.name==slab["name"])

    vertices={k:(v.x*.0254,v.y*.0254,v.z*.0254)
              for k,v in definition.vertices.items()}
    triangles=[]
    for face in definition.faces.values():
        loops=[]
        for loop in face.loops:
            loops.append([definition.edges[eid].v1_id if direction>0
                          else definition.edges[eid].v2_id
                          for eid,direction in loop])
        triangles.extend(tuple(vertices[k] for k in triangle)
                         for triangle in triangulate_face_3d(
                             vertices,loops,face.normal))

    area=face_area(triangles)
    error=abs(area-slab["source_surface_m2"])
    edge_uses=Counter(eid for face in definition.faces.values()
                      for loop in face.loops for eid,direction in loop)
    open_edges=sum(edge_uses[eid]!=2 for eid in definition.edges)
    skipped=manifest["skipped_faces"].get(slab["name"],0)

    assert model.root.instances, "SKP contains no group instances"
    assert skipped==0, f"Slab faces were skipped: {skipped}"
    assert open_edges==0, f"Slab has open or non-manifold edges: {open_edges}"
    assert error<1e-5, f"Surface area mismatch: {error:.9f} m²"
    print(json.dumps({
        "slab":slab["name"],
        "source_surface_m2":slab["source_surface_m2"],
        "skp_surface_m2":area,
        "surface_error_m2":error,
        "skipped_faces":skipped,
        "open_edges":open_edges,
        "result":"passed",
    },ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
