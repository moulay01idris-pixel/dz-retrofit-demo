import os
import tempfile

import ezdxf

import cad_dxf_generator_dz as g

d = tempfile.mkdtemp(prefix="dz_dxf_test_")
p1 = g.generate_floor_plan(d, width_mm=7000, depth_mm=5000, wall_mm=200, rooms=2)
p2 = g.generate_elevation(d, width_mm=6000, height_mm=3000, wall_mm=200)
p3 = g.generate_grid_plan(d, width_mm=6000, depth_mm=4000, grid_mm=1000)

for p in (p1, p2, p3):
    doc = ezdxf.readfile(p)
    msp = doc.modelspace()
    kinds = {}
    for e in msp:
        kinds[e.dxftype()] = kinds.get(e.dxftype(), 0) + 1
    layers = sorted(layer.dxf.name for layer in doc.layers)
    print(os.path.basename(p), "| units", doc.header["$INSUNITS"], "| ents", len(msp),
          "|", kinds, "| layers", layers, "| bytes", os.path.getsize(p))

try:
    g.generate_floor_plan(d, width_mm=10)
    print("FAIL: no validation error")
except ValueError:
    print("VALIDATION_OK")

try:
    g.generate_floor_plan(d, width_mm=6000, depth_mm=4000, door_mm=5900)
    print("FAIL: door validation")
except ValueError:
    print("DOOR_VALIDATION_OK")

print("DXF_TESTS_OK")
