# Lorenzetti + key4hep

Run Lorenzetti events through key4hep (DD4hep/ddsim). Two independent flows, ATLAS (full chain, compares
Lorenzetti and key4hep on the same events) and IDEA (simulation only, FCC-ee).

## Environment (Linux + Docker, once)

```bash
docker build -f simulation/key4hep/docker/Dockerfile -t lzt-key4hep .     # from the repository root, ~1 h
mkdir -p work
docker run --rm -it -v $PWD/work:/work lzt-key4hep                       # every command below runs in here
```

## Input: a Lorenzetti `EVT.root` or a HepMC3 file

Every script takes `--detector`, `--input` and `--output` as explicit paths (the examples use a per-run folder only as
a convention). `--input` is either a Lorenzetti generator file (`EVT.root`, tree `particles`) or a HepMC3 file
(`.hepmc3`/`.hepmc`), which `ddsim` reads directly. An `EVT.root` is converted to HepMC3 on the fly
(`generator/utils/lzt_to_hepmc3.py`, written next to the output); a HepMC file is used as is. The Lorenzetti engine
(`simulate.sh --engine lzt`) reads `EVT.root` only.

## ATLAS: `atlas_scripts/`

```bash
simulate.sh --detector ATLAS_o1_v02 --engine lzt    --input events.EVT.root --output run/lzt.HIT.root
simulate.sh --detector ATLAS_o1_v02 --engine dd4sim --input events.EVT.root --output run/dd4hep.HIT.root
digitize.sh --detector ATLAS_o1_v02 --input run/lzt.HIT.root --output run/lzt.ESD.root
digitize.sh --detector ATLAS_o1_v02 --input run/dd4hep.HIT.root --output run/dd4hep.ESD.root
```

- `--detector`: `ATLAS_o1_v02` (GALTIC) or `ATLAS_o2_v01` (realistic ATLAS).
- `--engine`: `lzt` (Lorenzetti) or `dd4sim` (key4hep/ddsim) -- exactly one per command, **never both**. Each engine
  writes its own complete HIT file at `--output` (hits + EventInfo, truth and seeds taken from the input file),
  independently of the other. Seeds are the `pdg_id == 0` rows of an `EVT.root`; a HepMC input has no seeds, and its
  truth is the status-1 particles. Running both engines on the same `EVT.root` gives directly comparable files.
- `digitize.sh` runs the same `digit_trf.py` regardless of which engine produced the input HIT file -- no
  compatibility step needed, call it once per file.
- **Reconstruction (`reconstruct.sh`) is a separate, manual step**, not run automatically by `simulate.sh`/
  `digitize.sh`:
  ```bash
  reconstruct.sh --detector ATLAS_o1_v02 --input run/lzt.ESD.root --output run/lzt.AOD.root
  ```
  Run it yourself, per file, whenever you actually need AOD-level output.

`atlas_scripts/explore_simulation.ipynb`: how to read the HIT files (cells, energy per layer, η×φ event display,
energy per bunch crossing, truth and seeds).

## IDEA: `idea_scripts/` (simulation only)

```bash
dd4sim.sh --detector IDEA_o2_v01 --input events.EVT.root --output run/idea.root
```

Same input convention as ATLAS (`EVT.root` or HepMC3). Runs the whole input in one
ddsim call. Output is DD4hep-native ROOT, one entry per event; primary truth is already there as the standard
DD4hep `MCParticles` collection.
**No digitization or reconstruction is set up for IDEA**: `digit_trf.py`/`reco_trf.py` have no IDEA
geometry/segmentation support in this Lorenzetti version, so `idea.root` cannot be fed into them today -- that
would need new Lorenzetti-side code, not just a script change. `idea_scripts/explore_simulation.ipynb`: how to read
`idea.root` directly (collections and units, x-y / r-z event display, SCEPCal crystals from the cellID, primaries).

## `lib/` and `plugins/` (internals: an IDEA user normally does not touch them)

Almost all the adaptation between default Lorenzetti and key4hep is on the ATLAS side; IDEA is plain ddsim with the
IDEA steering.

- `lib/common.sh` - shared flag parsing and detector -> geometry lookup for both script sets.
- `lib/ATLAS/` - Lorenzetti `--pre-init` fixes for this Lorenzetti version and the realistic-ATLAS GDML export.
- `lib/common/` - the ddsim wrapper that runs Lorenzetti's hit makers inside ddsim, and `add_truth_to_hit.py`
  (called by `simulate.sh --engine dd4sim`: adds EventInfo/truth/seeds from the `EVT.root` to the ddsim hits).
- `lib/IDEA/` - IDEA steering (`SteeringFile_IDEA_o2_v01.py`: edit physics/output options here) and the ddsim
  wrapper that loads k4geo and the IDEA SD actions.
- `plugins/lzt_sequence/` - DDG4 actions for ATLAS: Lorenzetti hit making inside ddsim, Lorenzetti production-cut
  regions, ATLAS stacking (Russian roulette). Built into the image.
- `plugins/idea_sd/` - builds the IDEA sensitive-detector actions (SCEPCal, dual-readout tubes) from k4geo without
  EDM4hep. Built into the image.
