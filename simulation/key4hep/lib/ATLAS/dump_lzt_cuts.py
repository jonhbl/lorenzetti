"""Dump the production cuts of every Lorenzetti volume (one G4Region per volume, DetectorConstruction_v1.cxx) of the
realistic ATLAS (atlas_realistic_flags.py). Usage (lzt_new): python3 dump_lzt_cuts.py <out.json>"""
import json, runpy, sys
import os  # noqa: E402
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "atlas_realistic_flags.py"))
import GeoKernel
det = GeoKernel.DetectorConstructionCfg("ATLAS", version="ATLAS")
det.compile()
out = {}
pvs = list(det.volumes) + [s.volume() for s in det.samplings] + list(det.fcal_modules)
for pv in pvs:
    c = pv.Cuts
    out[pv.Name] = [c.ElectronCut, c.PositronCut, c.GammaCut, c.PhotonCut]
json.dump(out, open(sys.argv[1], "w"), indent=0)
from collections import Counter
print(len(out), "volumes; cut sets (e-, e+, gamma, proton):", Counter(tuple(v) for v in out.values()).most_common(10))
