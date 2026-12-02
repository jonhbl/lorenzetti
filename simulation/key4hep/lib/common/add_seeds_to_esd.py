#!/usr/bin/env python3
"""Lorenzetti python_refactory makes reconstruction seeds only from EVT rows with pdg_id == 0 (EventReader.cxx); our
zee_100.EVT.root (hepmc_to_evt.py) has none, because the old chain gave the seeds through RootStreamKey4hepReader's
SeedsFile. Seeds do not enter simulation or digit_trf --save-all-cells, so they are added here to the ESD: the shared
seeds of ATLAS_o1_v01 (02_digitization/zee/zee_seeds.txt: true e+- with E_T > 10 GeV; id = running index in the event).
Usage (lzt_new): python3 add_seeds_to_esd.py <seeds.txt> <in ESD> <out ESD>"""
import sys
from collections import defaultdict
import ROOT
ROOT.gSystem.Load("liblorenzetti")
seeds = defaultdict(list)
for line in open(sys.argv[1]):
    if line.startswith("#") or not line.strip():
        continue
    ev, e, et, eta, phi = line.split()
    seeds[int(ev)].append((float(e), float(et), float(eta), float(phi)))
fi = ROOT.TFile.Open(sys.argv[2]); ti = fi.Get("CollectionTree")
fo = ROOT.TFile.Open(sys.argv[3], "RECREATE"); to = ti.CloneTree(0)
for i in range(ti.GetEntries()):
    ti.GetEntry(i)
    ev = int(ti.EventInfoContainer_Events.at(0).eventNumber)
    v = ti.SeedContainer_Seeds; v.clear()
    for k, (e, et, eta, phi) in enumerate(seeds.get(ev, [])):
        s = ROOT.xAOD.Seed_t(); s.id = k; s.e = e; s.et = et; s.eta = eta; s.phi = phi
        v.push_back(s)
    to.Fill(); print(f"event {ev}: {v.size()} seeds")
to.Write(); fo.Close()
