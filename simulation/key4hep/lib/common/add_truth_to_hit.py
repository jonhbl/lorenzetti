#!/usr/bin/env python3
"""Turn the DD4hep HIT file of LorenzettiSequenceAction (CaloHitContainer#Hits only) into a complete Lorenzetti HIT
file, with EventInfo, TruthParticles and Seeds built from the same input file that ddsim simulated:
  * EVT.root (as Lorenzetti's EventReader, kernel/G4Kernel/src/inputs/EventReader.cxx, records them):
      EventInfo = RunNumber, EventNumber, avg_mu, tot_mu; Seeds = rows with p_pdg_id == 0 (id = running index);
      TruthParticles = main-event particles (p_isMain), seedid = index of the last seed before them;
  * HepMC (HepMC3 or HepMC2 text): EventInfo = event number; TruthParticles = status-1 particles (what ddsim
      simulates), seedid = -1; no Seeds (HepMC has no reconstruction seeds). Energies in GeV, lengths in mm.
Entry i of the DD4hep file is input event i (ddsim simulates the first N events in file order).
Usage: python3 add_truth_to_hit.py <dd4hep HIT (<output>.-1)> <EVT.root | .hepmc3 | .hepmc> <out HIT>"""
import math
import os
import sys
import ROOT
ROOT.gSystem.Load("liblorenzetti")


def evt_events(path):
    """(EventInfo tuple, seeds [(e, et, eta, phi)], truth [dict]) per EVT entry"""
    f = ROOT.TFile.Open(path); t = f.Get("particles")
    for i in range(t.GetEntries()):
        t.GetEntry(i)
        seeds, truth, seed_id = [], [], -1
        for k in range(t.p_pdg_id.size()):
            if t.p_pdg_id[k] == 0:
                seed_id += 1
                seeds.append((t.p_e[k], t.p_et[k], t.p_eta[k], t.p_phi[k]))
            elif t.p_isMain[k]:  # pile-up is simulated but not recorded as truth
                truth.append(dict(pdgid=t.p_pdg_id[k], seedid=seed_id, e=t.p_e[k], et=t.p_et[k], eta=t.p_eta[k],
                                  phi=t.p_phi[k], px=t.p_px[k], py=t.p_py[k], pz=t.p_pz[k],
                                  vx=t.p_prod_x[k], vy=t.p_prod_y[k], vz=t.p_prod_z[k]))
        yield (t.RunNumber, t.EventNumber, t.avg_mu, t.tot_mu), seeds, truth


def hepmc_events(path):
    """same, from HepMC3 (Asciiv3) or HepMC2 (IO_GenEvent) text: status-1 particles at their production vertex"""
    def kin(pdg, px, py, pz, e, v):
        pt = math.hypot(px, py); p = math.sqrt(pt * pt + pz * pz)
        eta = math.asinh(pz / pt) if pt > 0 else math.copysign(1e10, pz)
        et = e * pt / p if p > 0 else 0.0
        return dict(pdgid=pdg, seedid=-1, e=e, et=et, eta=eta, phi=math.atan2(py, px), px=px, py=py, pz=pz,
                    vx=v[0], vy=v[1], vz=v[2])
    ev, gev, lmm, vtx, cur2 = None, 1.0, 1.0, {}, (0.0, 0.0, 0.0)
    for line in open(path):
        w = line.split()
        if not w:
            continue
        if w[0] == "E":
            if ev is not None:
                yield ev
            ev, vtx = ((0, int(w[1]), 0, 0), [], []), {}
        elif w[0] == "U":
            gev = 1.0 if w[1] == "GEV" else 1e-3
            lmm = 1.0 if w[2] == "MM" else 10.0
        elif w[0] == "V" and "@" in w:      # HepMC3: V id status [in] @ x y z t
            a = w.index("@"); vtx[int(w[1])] = tuple(float(x) * lmm for x in w[a + 1:a + 4])
        elif w[0] == "V":                    # HepMC2: V barcode id x y z t ...; its particles follow
            cur2 = tuple(float(x) * lmm for x in w[3:6])
        elif w[0] == "P" and len(w) == 10:   # HepMC3: P id parent_vtx pdg px py pz e m status
            if int(w[9]) == 1:
                px, py, pz, e = (float(x) * gev for x in w[4:8])
                ev[2].append(kin(int(w[3]), px, py, pz, e, vtx.get(int(w[2]), (0.0, 0.0, 0.0))))
        elif w[0] == "P":                    # HepMC2: P barcode pdg px py pz e m status ...
            if int(w[8]) == 1:
                px, py, pz, e = (float(x) * gev for x in w[3:7])
                ev[2].append(kin(int(w[2]), px, py, pz, e, cur2))
    if ev is not None:
        yield ev


hit_in, src, hit_out = sys.argv[1:4]
fdd = ROOT.TFile.Open(hit_in); tdd = fdd.Get("CollectionTree")
fo = ROOT.TFile.Open(hit_out, "RECREATE")
to = ROOT.TTree("CollectionTree", "CollectionTree")
events = ROOT.std.vector("xAOD::EventInfo_t")()
truth = ROOT.std.vector("xAOD::TruthParticle_t")()
seeds = ROOT.std.vector("xAOD::Seed_t")()
hits = ROOT.std.vector("xAOD::CaloHit_t")()
to.Branch("EventInfoContainer_Events", events)
to.Branch("TruthParticleContainer_Particles", truth)
to.Branch("SeedContainer_Seeds", seeds)
to.Branch("CaloHitContainer_Hits", hits)

source = evt_events(src) if src.endswith(".root") else hepmc_events(src)
for i, (info, sds, tps) in zip(range(tdd.GetEntries()), source):
    tdd.GetEntry(i)
    events.clear(); truth.clear(); seeds.clear(); hits.clear()
    ei = ROOT.xAOD.EventInfo_t()
    ei.runNumber, ei.eventNumber, ei.avgmu, ei.totmu = info
    events.push_back(ei)
    for k, (e, et, eta, phi) in enumerate(sds):
        s = ROOT.xAOD.Seed_t(); s.id, s.e, s.et, s.eta, s.phi = k, e, et, eta, phi
        seeds.push_back(s)
    for d in tps:
        p = ROOT.xAOD.TruthParticle_t(); p.seed_key_hash, p.seed_index = 0, 0
        for name, value in d.items():
            setattr(p, name, value)
        truth.push_back(p)
    for h in tdd.CaloHitContainer_Hits:
        hits.push_back(h)
    to.Fill()
    print(f"event {int(info[1])}: {hits.size()} hits, {truth.size()} truth, {seeds.size()} seeds", flush=True)
fo.cd(); to.Write(); fo.Close()  # TTree.Write() writes to gDirectory, which evt_events() left pointed at src
print("wrote", hit_out, flush=True)
os._exit(0)  # skip PyROOT teardown (it crashes after the file is closed)
