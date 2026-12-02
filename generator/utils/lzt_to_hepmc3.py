#!/usr/bin/env python3
"""
lzt_to_hepmc3.py - Lorenzetti generator output (EVT.root) -> HepMC3 ASCII for key4hep (ddsim).

Input: the tree "particles" written by the Lorenzetti generators (kernel/GenKernel/src/EventTape.cxx), one entry per
event, with one row per particle (std::vector branches). This script turns each event into the same set of Geant4
primaries that Lorenzetti's own EventReader (kernel/G4Kernel/src/inputs/EventReader.cxx) would inject, for every
particle present (main event and pile-up alike -- EventReader simulates both):

  * rows with p_pdg_id == 0 are reconstruction seeds, not particles: skipped;
  * momentum / energy  p_px, p_py, p_pz, p_e        [GeV]  (EventReader: * GeV)
  * production vertex  p_prod_x, p_prod_y, p_prod_z [mm]   (EventReader: * mm)
  * production time    p_prod_t [mm/c] + p_bc_id * bunch spacing
                       (EventReader: t = p_prod_t mm / c_light + bc_id * 25 ns; HepMC3 stores t in mm, c = 1, so the
                        bunch-crossing shift is bc_id * 25 ns * c = bc_id * 7494.811 mm)

HepMC3 layout: particles sharing a production 4-position share one vertex. HepMC3 cannot read back a vertex without
incoming particles, so every vertex gets one incoming placeholder particle (PDG 0, status 4 = beam, no production
vertex). ddsim only turns status-1 particles into Geant4 primaries, so the placeholders are never simulated. The
simulated particles are written with status 1 and their PDG mass.

Usage:
  python3 lzt_to_hepmc3.py zee.EVT.root zee.hepmc3                 # HepMC3 (needs a DD4hep with the HepMC3 reader)
  python3 lzt_to_hepmc3.py zee.EVT.root zee.hepmc --format hepmc2  # HepMC2 text (DD4hep built-in reader:
                                                                   #   ddsim --hepmc3.useHepMC3 False)
Needs ROOT (PyROOT) or uproot to read the EVT file; nothing else.
"""
import math
import sys

C_MM_PER_NS = 299.792458  # c in mm/ns
BC_SPACING_NS = 25.0      # bunch spacing (EventReader BunchDuration)

# PDG masses [GeV] of the usual stable particles; others are computed from E and p
MASS = {11: 0.000510999, 13: 0.105658, 22: 0.0, 12: 0.0, 14: 0.0, 16: 0.0, 211: 0.139570, 111: 0.134977,
        321: 0.493677, 130: 0.497611, 310: 0.497611, 2212: 0.938272, 2112: 0.939565, 3122: 1.115683}

BRANCHES = ["p_pdg_id", "p_bc_id", "p_px", "p_py", "p_pz", "p_e", "p_prod_x", "p_prod_y", "p_prod_z", "p_prod_t"]


def read_events(path):
    """yield (event number, dict of lists) from the EVT tree, with PyROOT or uproot"""
    try:
        import ROOT  # noqa: F401
        f = ROOT.TFile.Open(path)
        t = f.Get("particles")
        for i in range(t.GetEntries()):
            t.GetEntry(i)
            evn = int(getattr(t, "EventNumber", i))
            yield evn, {b: list(getattr(t, b)) for b in BRANCHES}
        return
    except ImportError:
        pass
    import uproot
    t = uproot.open(path)["particles"]
    a = t.arrays(BRANCHES + ["EventNumber"], library="np")
    for k in range(t.num_entries):
        yield int(a["EventNumber"][k]), {b: list(a[b][k]) for b in BRANCHES}


def particles_of(ev):
    """every Geant4 primary of one event (all particles present), as EventReader builds them"""
    out = []
    bc_mm = BC_SPACING_NS * C_MM_PER_NS
    for i in range(len(ev["p_pdg_id"])):
        pdg = int(ev["p_pdg_id"][i])
        if pdg == 0:
            continue  # reconstruction seed, not a particle
        x, y, z = float(ev["p_prod_x"][i]), float(ev["p_prod_y"][i]), float(ev["p_prod_z"][i])
        t = float(ev["p_prod_t"][i]) + int(ev["p_bc_id"][i]) * bc_mm
        px, py, pz, e = (float(ev[k][i]) for k in ("p_px", "p_py", "p_pz", "p_e"))
        m = MASS.get(abs(pdg))
        if m is None:
            m = math.sqrt(max(e * e - px * px - py * py - pz * pz, 0.0))
        out.append(dict(pdg=pdg, p=(px, py, pz, e), m=m, v=(x, y, z, t)))
    return out


def f(x):
    return f"{x:.16e}"


def write_hepmc3(fo, evn, parts):
    verts = {}
    for p in parts:
        verts.setdefault(p["v"], []).append(p)
    nv, npart = len(verts), len(verts) + len(parts)
    fo.write(f"E {evn} {nv} {npart}\nU GEV MM\n")
    pid = 0
    for k, (pos, outs) in enumerate(verts.items(), start=1):
        pid += 1  # incoming placeholder (status 4, never simulated)
        fo.write(f"P {pid} 0 0 0.0 0.0 0.0 0.0 0.0 4\n")
        fo.write(f"V {-k} 0 [{pid}] @ {f(pos[0])} {f(pos[1])} {f(pos[2])} {f(pos[3])}\n")
        for p in outs:
            pid += 1
            px, py, pz, e = p["p"]
            fo.write(f"P {pid} {-k} {p['pdg']} {f(px)} {f(py)} {f(pz)} {f(e)} {f(p['m'])} 1\n")


def write_hepmc2(fo, evn, parts):
    verts = {}
    for p in parts:
        verts.setdefault(p["v"], []).append(p)
    fo.write(f"E {evn} -1 -1.0 -1.0 -1.0 0 0 {len(verts)} 0 0 0 0\nU GEV MM\n")
    bc = 0
    for k, (pos, outs) in enumerate(verts.items(), start=1):
        fo.write(f"V {-k} 0 {f(pos[0])} {f(pos[1])} {f(pos[2])} {f(pos[3])} 0 {len(outs)} 0\n")
        for p in outs:
            bc += 1
            px, py, pz, e = p["p"]
            fo.write(f"P {bc} {p['pdg']} {f(px)} {f(py)} {f(pz)} {f(e)} {f(p['m'])} 1 0 0 0 0\n")


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="Lorenzetti EVT.root (tree 'particles')")
    ap.add_argument("output", help="output HepMC file")
    ap.add_argument("--format", choices=["hepmc3", "hepmc2"], default="hepmc3")
    args = ap.parse_args()

    n = nparts = 0
    with open(args.output, "w") as fo:
        if args.format == "hepmc3":
            fo.write("HepMC::Version 3.02.05\nHepMC::Asciiv3-START_EVENT_LISTING\n")
        else:
            fo.write("\nHepMC::Version 2.06.09\nHepMC::IO_GenEvent-START_EVENT_LISTING\n")
        for evn, ev in read_events(args.input):
            parts = particles_of(ev)
            (write_hepmc3 if args.format == "hepmc3" else write_hepmc2)(fo, evn, parts)
            n += 1; nparts += len(parts)
        fo.write("HepMC::Asciiv3-END_EVENT_LISTING\n" if args.format == "hepmc3" else "HepMC::IO_GenEvent-END_EVENT_LISTING\n")
    print(f"wrote {args.output}: {n} events, {nparts} particles ({args.format})", file=sys.stderr)


if __name__ == "__main__":
    main()
