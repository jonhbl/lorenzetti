#!/usr/bin/env python3
"""
Simulation step, DD4hep vs Lorenzetti (python_refactory), energy per calorimeter layer group from two HIT files of the
same events (Lorenzetti simu_trf.py --save-all-hits, and the DD4hep one: lzthits_to_hit.py or LorenzettiSequenceAction).
Per event: sum over cells and over all bunch crossings of the window of CaloHit edep, per layer group (the 11 groups
of ATLAS_o1_v01/analysis/01_simulation) and TOTAL. Per group: mean per event on each side and the ratio of sums
R = sum(DD4hep)/sum(Lorenzetti) with sigma_R = std(a_i - R b_i) sqrt(N) / sum(b) over the N paired events.
Usage (hep env): python3 compare_layers.py <lorenzetti HIT> <dd4hep HIT> <out.json> [label]
"""
import json
import sys

import numpy as np
import uproot

SAMPLING_TO_GROUP = {0: "PSB", 1: "PSE", 2: "EMB", 3: "EMB", 4: "EMB", 5: "TileCal", 6: "TileCal", 7: "TileCal",
                     8: "TileExt", 9: "TileExt", 10: "TileExt", 11: "EMEC1", 12: "EMEC2", 13: "EMEC3",
                     14: "HEC1", 15: "HEC2", 16: "HEC3", 60: "HEC0", 61: "FCAL", 62: "FCAL", 63: "FCAL"}
LAYERS = ["PSB", "EMB", "TileCal", "TileExt", "PSE", "EMEC1", "EMEC2", "EMEC3", "HEC0", "HEC1", "HEC2", "HEC3", "FCAL"]
# HEC0 and FCAL exist only in the realistic ATLAS (ATLAS_o2_v01)
H = "CaloHitContainer_Hits/CaloHitContainer_Hits."


def load(path):
    t = uproot.open(path)["CollectionTree"]
    ev = t["EventInfoContainer_Events/EventInfoContainer_Events.eventNumber"].array(library="np")
    a = t.arrays([H + "sampling", H + "edep"], library="np")
    out = {}
    for i in range(t.num_entries):
        s = a[H + "sampling"][i].astype(int)
        e = np.array([np.sum(x) for x in a[H + "edep"][i]])
        g = {L: 0.0 for L in LAYERS}
        others = 0.0
        for samp in np.unique(s):
            v = e[s == samp].sum() / 1e3
            if samp in SAMPLING_TO_GROUP:
                g[SAMPLING_TO_GROUP[samp]] += v
            else:
                others += v
        g["TOTAL"] = sum(g[L] for L in LAYERS)
        g["other_samplings"] = others
        out[int(ev[i][0])] = g
    return out


lz, dd = load(sys.argv[1]), load(sys.argv[2])
evs = sorted(set(lz) & set(dd))
res = dict(n=len(evs), label=sys.argv[4] if len(sys.argv) > 4 else "", groups={})
print(f"{len(evs)} paired events   {'group':8} {'DD4hep [GeV]':>12} {'Lorenzetti':>11} {'ratio ± sigma':>16}")
for g in ["TOTAL"] + LAYERS + ["other_samplings"]:
    a = np.array([dd[e][g] for e in evs]); b = np.array([lz[e][g] for e in evs])
    if b.sum() <= 0:
        res["groups"][g] = dict(dd=float(a.mean()), ref=float(b.mean()), ratio=None, err=None)
        print(f"{'':22} {g:8} {a.mean():12.4f} {b.mean():11.4f}")
        continue
    R = a.sum() / b.sum(); err = np.std(a - R * b, ddof=1) * np.sqrt(len(a)) / b.sum()
    res["groups"][g] = dict(dd=float(a.mean()), ref=float(b.mean()), ratio=float(R), err=float(err),
                            share=float(b.mean() / np.mean([lz[e]["TOTAL"] for e in evs])))
    print(f"{'':22} {g:8} {a.mean():12.4f} {b.mean():11.4f} {R:9.4f} ± {err:.4f}")
json.dump(res, open(sys.argv[3], "w"), indent=1)
print("wrote", sys.argv[3])
