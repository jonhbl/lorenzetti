#!/usr/bin/env python3
"""
Per-hit dump of an IDEA_o2_v01 ddsim file (DD4hep-native ROOT output, generic
Geant4ScintillatorCalorimeterAction on SCEPCal and the dual-readout tubes - see README.md here).

Writes <input>.hits.npz with one row per calorimeter hit:
    evt, coll (index into `collections`), x, y, z [mm], edep [MeV], cellID (uint64),
    t0 [ns, earliest contribution]
and the primary truth particles (generator status 1, no parents):
    p_evt, p_pdg, p_e, p_px, p_py, p_pz [GeV]
plus tracker hits (t_evt, t_coll, t_x, t_y, t_z, t_edep) and per-event, per-collection counts.

Units: SCEPCal_*Edep are MeV. The dual-readout collections (DRBT*, DRET*) and SCEPCal *Scounts /
*Ccounts hold photoelectron / photon COUNTS, stored by the k4geo SD actions as N * GeV, i.e.
edep / 1000 = N.

Usage (key4hep env + thisk4geo.sh):
    python extract_idea_hits.py zee_idea_ev0-19.root [event offset]
The event offset is added to `evt` so files from several jobs line up with zee_100.hepmc numbering.
"""
import sys

import numpy as np
from ROOT import gSystem
for lib in ["libDDG4", "libDDG4Plugins", "libDDG4IO"]:
    gSystem.Load(lib)
import ROOT  # noqa: E402

infile = sys.argv[1]
offset = int(sys.argv[2]) if len(sys.argv) > 2 else 0
f = ROOT.TFile.Open(infile)
t = f.Get("EVENT")

calo, trk = [], []
for b in t.GetListOfBranches():
    cls = b.GetClassName()
    if "Geant4Calorimeter::Hit" in cls:
        calo.append(b.GetName())
    elif "Geant4Tracker::Hit" in cls:
        trk.append(b.GetName())
print("calorimeter collections:", calo)
print("tracker collections:", trk)

cols = {k: [] for k in ("evt", "coll", "x", "y", "z", "edep", "cellID", "t0")}
parts = {k: [] for k in ("p_evt", "p_pdg", "p_e", "p_px", "p_py", "p_pz")}
trk_counts = np.zeros((t.GetEntries(), len(trk)), dtype=np.int64)
tcols = {k: [] for k in ("t_evt", "t_coll", "t_x", "t_y", "t_z", "t_edep")}

for ie in range(t.GetEntries()):
    t.GetEntry(ie)
    ev = ie + offset
    etot = 0.0
    for ic, name in enumerate(calo):
        hits = getattr(t, name)
        n = hits.size()
        x = np.empty(n); y = np.empty(n); z = np.empty(n); e = np.empty(n)
        cid = np.empty(n, dtype=np.int64); t0 = np.empty(n)  # PyROOT gives signed 64-bit
        for i in range(n):
            h = hits.at(i)
            p = h.position
            x[i], y[i], z[i] = p.x(), p.y(), p.z()
            e[i] = h.energyDeposit
            cid[i] = h.cellID
            tc = [c.time for c in h.truth]
            t0[i] = min(tc) if tc else 0.0
        for k, v in (("x", x), ("y", y), ("z", z), ("edep", e), ("cellID", cid), ("t0", t0)):
            cols[k].append(v)
        cols["evt"].append(np.full(n, ev, dtype=np.int32))
        cols["coll"].append(np.full(n, ic, dtype=np.int16))
        etot += e.sum()
    for it, name in enumerate(trk):
        th = getattr(t, name)
        trk_counts[ie, it] = th.size()
        for i in range(th.size()):
            p = th.at(i).position
            tcols["t_evt"].append(ev); tcols["t_coll"].append(it)
            tcols["t_x"].append(p.x()); tcols["t_y"].append(p.y()); tcols["t_z"].append(p.z())
            tcols["t_edep"].append(th.at(i).energyDeposit)
    for p in t.MCParticles:
        if p.parents.size() == 0:
            parts["p_evt"].append(ev); parts["p_pdg"].append(p.pdgID)
            px, py, pz = p.psx / 1e3, p.psy / 1e3, p.psz / 1e3
            parts["p_px"].append(px); parts["p_py"].append(py); parts["p_pz"].append(pz)
            parts["p_e"].append(np.sqrt(px * px + py * py + pz * pz + (p.mass / 1e3) ** 2))
    print(f"event {ev}: calo E = {etot / 1e3:.2f} GeV")

out = {k: np.concatenate(v) for k, v in cols.items()}
out["cellID"] = out["cellID"].view(np.uint64)
out.update({k: np.array(v) for k, v in parts.items()})
out.update({k: np.array(v) for k, v in tcols.items()})
out["collections"] = np.array(calo)
out["tracker_collections"] = np.array(trk)
out["tracker_counts"] = trk_counts
out["evt_offset"] = offset
np.savez_compressed(infile.replace(".root", ".hits.npz"), **out)
print("wrote", infile.replace(".root", ".hits.npz"), "rows:", len(out["edep"]))
