#!/usr/bin/env python3
"""Build the realistic ATLAS geometry of Lorenzetti python_refactory exactly as simu_trf.py --detector ATLAS builds it
with ../analysis/01_simulation/atlas_realistic_flags.py as --pre-init, and write the Geant4 world to GDML, so
ATLAS_o2_v01 is the real G4 geometry, not a transcription.
Run after `source <lorenzetti build>/lzt_setup.sh`.
Usage: python3 lzt_export_gdml_atlas.py <out.gdml>"""
import runpy
import sys
import ROOT
import os  # noqa: E402
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "atlas_realistic_flags.py"))
import GeoKernel  # noqa: E402
det = GeoKernel.DetectorConstructionCfg("ATLAS", version="ATLAS")
det.compile()
ROOT.gSystem.Load("libG4gdml")
ROOT.gInterpreter.Declare('#include "G4GDMLParser.hh"')
world = det.core().Construct()
p = ROOT.G4GDMLParser()
p.Write(sys.argv[1], world, True)
print("wrote", sys.argv[1])
