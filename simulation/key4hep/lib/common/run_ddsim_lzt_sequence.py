#!/usr/bin/env python3
"""
ddsim with Lorenzetti's own hit making (python_refactory, commit 2c51fa7) on the DD4hep showers.

The Lorenzetti algorithms are configured exactly as reconstruction/reco/scripts/simu_trf.py does (same flags, same
CaloHitBuilder with SaveAllHits, same RootStreamHITMaker), initialized here, and handed to the DDG4 action
LorenzettiSequenceAction (libLorenzettiSequence.so), which runs them through a Lorenzetti RunSequence on every Geant4
step of the ddsim job. Output: <--lzt-output>.0, a Lorenzetti HIT file (CaloHitContainer#Hits only; EventInfo, truth
and seeds are added afterwards from the Lorenzetti HIT file of the same events, add_truth_to_hit.py).

Run inside lzt_new with both environments:
  source <DD4hep>/bin/thisdd4hep.sh; source <lorenzetti build>/lzt_setup.sh
Environment: K4GEO_LIB = directory with libk4geo.so (k4geo built with geometry/xml/ATLAS/drivers, needed by ATLAS_o1_v02),
             LZT_SEQUENCE_LIB = libLorenzettiSequence.so (default: simulation/key4hep/plugins/lzt_sequence/build).
Usage: run_ddsim_lzt_sequence.py --lzt-detector GALTIC|ATLAS --lzt-pre-init <file> --lzt-output <HIT.root>
                                 <usual ddsim options>
"""
import logging
import runpy
import sys

args = sys.argv[1:]


def pop(opt, default=None):
    if opt in args:
        i = args.index(opt); v = args[i + 1]; del args[i:i + 2]; return v
    return default


DETECTOR = pop("--lzt-detector", "GALTIC")
PRE_INIT = pop("--lzt-pre-init")
OUTPUT = pop("--lzt-output", "dd4hep.HIT.root")
RENAME_VOLUMES = pop("--lzt-rename-volumes", "0") == "1"
ATLAS_STACKING = pop("--lzt-atlas-stacking", "0") == "1"  # Lorenzetti AtlasG4 stacking (Russian roulette)
UI_CONFIGURE = [c for c in pop("--lzt-ui-configure", "").split(";") if c.strip()]  # G4 UI commands before init
sys.argv = [sys.argv[0]] + args

from ROOT import gSystem  # noqa: E402
import os  # noqa: E402
_HERE = os.path.dirname(os.path.abspath(__file__))
_K4 = os.environ.get("K4GEO_LIB", "")
_SEQ = os.environ.get("LZT_SEQUENCE_LIB", os.path.join(_HERE, "..", "..", "plugins", "lzt_sequence", "build", "libLorenzettiSequence.so"))
for lib in [os.path.join(_K4, "libdetectorSegmentations.so"), os.path.join(_K4, "libdetectorSegmentationsPlugin.so"),
            os.path.join(_K4, "libdetectorCommon.so"), os.path.join(_K4, "libk4geo.so"),
            "liblorenzetti",
            _SEQ]:
    if gSystem.Load(lib) < 0:
        print(f"WARNING: failed to load {lib}", file=sys.stderr)

# ---- Lorenzetti side, as simu_trf.py ----
if PRE_INIT:
    runpy.run_path(PRE_INIT)
import ROOT  # noqa: E402
from RootStreamBuilder import recordable, RootStreamHITMaker  # noqa: E402
from CaloHitBuilder import CaloHitBuilder, CaloHitFlags, FreeRunningFlags  # noqa: E402
import GeoKernel  # noqa: E402

is_v2 = DETECTOR.upper() in ["ATLAS", "V2"]
CaloHitFlags.SaveAllHits = True
CaloHitFlags.apply_defaults(is_v2=is_v2)
FreeRunningFlags.apply_defaults(is_v2=is_v2)
det = GeoKernel.DetectorConstructionCfg("ATLAS", version=DETECTOR)
calorimeter = CaloHitBuilder("CaloHitBuilder", HistogramPath="Expert/Hits", OutputHitsKey=recordable("Hits"),
                             OnlyRoI=not CaloHitFlags.SaveAllHits, flags=CaloHitFlags, fr_flags=FreeRunningFlags,
                             InputEventKey="Events")
calorimeter.compile(det)
HIT = RootStreamHITMaker("RootStreamHITMaker", ItemList=["CaloHitContainer#Hits"])
algs = list(calorimeter.RecoAlgs) + [HIT]
ROOT.gInterpreter.Declare("unsigned long long lzt_alg_address(Gaugi::Algorithm* a){ return (unsigned long long)a; }")
addrs = []
for a in algs:
    c = a.c_ptr()
    if c.initialize().isFailure():
        raise RuntimeError(f"initialize failed for {a}")
    addrs.append(str(ROOT.lzt_alg_address(c)))
print(f"run_ddsim_lzt_sequence: detector {DETECTOR}, {len(algs)} Lorenzetti algorithms initialized, "
      f"flags ActiveEnergyOnly={CaloHitFlags.ActiveEnergyOnly} BirksLaw={CaloHitFlags.BirksLaw} "
      f"AtlasHitTime={CaloHitFlags.AtlasHitTime} TileDualReadout={CaloHitFlags.TileDualReadout}")

# ---- ddsim ----
from DDSim.DD4hepSimulation import DD4hepSimulation  # noqa: E402

if __name__ == "__main__":
    logging.basicConfig(format='%(name)-16s %(levelname)s %(message)s', level=logging.INFO, stream=sys.stdout)
    RUNNER = DD4hepSimulation()
    RUNNER.parseOptions()
    if UI_CONFIGURE:
        RUNNER.ui.commandsConfigure = list(RUNNER.ui.commandsConfigure) + UI_CONFIGURE
    RUNNER.action.step = [{"name": "LorenzettiSequenceAction/LztSeq",
                           "parameter": {"Algorithms": addrs, "Output": OUTPUT, "Timeout": 36000,
                                         "RenameMaterials": ["PLASTIC_SCINTILLATOR=PLASTIC SCINTILLATOR"],
                                         "RenameVolumes": RENAME_VOLUMES}}]
    if ATLAS_STACKING:
        RUNNER.action.stack = [{"name": "LorenzettiAtlasStackingAction/LztStack",
                                "parameter": {"LArTreeVolumes": ['LAr::', 'FCal::HEC', 'DM::HEC', 'DM::FCal', 'DM::Barrel',
                                                                 'DM::EMBEnd', 'DM::EndcapCryostat', 'DM::Crack::EM']}}]
    sys.exit(RUNNER.run())
