# Lorenzetti + key4hep

Run Lorenzetti events through key4hep (DD4hep/ddsim). Two independent flows: **ATLAS** (full chain) and **IDEA** (simulation only, FCC-ee).

## Environment (Linux + Docker, once)

```bash
docker build -f simulation/key4hep/docker/Dockerfile -t lzt-key4hep .
mkdir -p work
docker run --rm -it -v $PWD/work:/work lzt-key4hep                       # every command below runs in here
```

## Scripts Parameters

Every script takes `--detector`, `--input`, and `--output` as explicit paths (the examples use a per-run folder only as a convention).

- **`ddsim` engine (ATLAS `--engine dd4sim` and IDEA):** Accepts both HepMC3 (`.hepmc3`) and Lorenzetti generator files (`EVT.root`, tree `particles`). When an `EVT.root` is passed, it is converted to HepMC3 on the fly (`generator/utils/lzt_to_hepmc3.py`.
- **Lorenzetti engine (ATLAS `--engine lzt`):** Accepts `EVT.root` inputs only.

## ATLAS: `atlas_scripts/`

```sh
simulate.sh --detector ATLAS_o1_v02 --engine lzt    --input events.EVT.root --output run/lzt.HIT.root
simulate.sh --detector ATLAS_o1_v02 --engine dd4sim --input events.EVT.root --output run/dd4hep.HIT.root

digitize.sh --detector ATLAS_o1_v02 --input run/lzt.HIT.root    --output run/lzt.ESD.root
digitize.sh --detector ATLAS_o1_v02 --input run/dd4hep.HIT.root --output run/dd4hep.ESD.root

reconstruct.sh --detector ATLAS_o1_v02 --input run/lzt.ESD.root    --output run/lzt.AOD.root
reconstruct.sh --detector ATLAS_o1_v02 --input run/dd4hep.ESD.root --output run/dd4hep.AOD.root
```

- `--detector`: `ATLAS_o1_v02` (GALTIC) or `ATLAS_o2_v01` (realistic ATLAS).
- `--engine`: `lzt` (Lorenzetti, `EVT.root` only) or `dd4sim` (key4hep/ddsim, `EVT.root` or `.hepmc3`
- `digitize.sh` runs `digit_trf.py` identically regardless of which engine produced the input HIT file -- no compatibility step needed, call it once per file.
- `reconstruct.sh` follows the same pattern, running `reco_trf.py` on the ESD output.

`atlas_scripts/explore_lzt.ipynb` and `atlas_scripts/explore_dd4hep.ipynb`: how to read each engine's HIT file (structure and data access, energy per layer, event display with the `ATLAS_o1_v02` geometry overlaid).

## IDEA: `idea_scripts/` (simulation only)

```sh
dd4sim.sh --detector IDEA_o2_v01 --input events.EVT.root --output run/idea.root
```

Same input convention as ATLAS `ddsim` (`EVT.root` converted on the fly or `.hepmc3` directly). Runs the whole input in one `ddsim` call. Output is DD4hep-native ROOT, one entry per event.

**No digitization or reconstruction is set up for IDEA**: `digit_trf.py`/`reco_trf.py` have no IDEA geometry/segmentation support in this Lorenzetti version, so `idea.root` cannot be fed into them today.

`idea_scripts/explore_simulation.ipynb`: how to read `idea.root` directly (structure and data access, energy per region, event display with the `IDEA_o2_v01` geometry overlaid).

## `lib/` and `plugins/` (internals: an IDEA user normally does not use them)

Almost all the adaptation between default Lorenzetti and key4hep is on the ATLAS side; IDEA is plain `ddsim` with the IDEA steering.

- `lib/common.sh` - shared flag parsing and detector -> geometry lookup for both script sets.
- `lib/ATLAS/` - Lorenzetti `--pre-init` fixes for this Lorenzetti version and the realistic-ATLAS GDML export.
- `lib/common/` - the `ddsim` wrapper that runs Lorenzetti's hit makers inside `ddsim`, and `add_truth_to_hit.py` (called by `simulate.sh --engine dd4sim`: adds EventInfo/truth/seeds from the `EVT.root` to the `ddsim` hits).
- `lib/IDEA/` - IDEA steering (`SteeringFile_IDEA_o2_v01.py`: edit physics/output options here) and the `ddsim` wrapper that loads k4geo and the IDEA SD actions.
- `plugins/lzt_sequence/` - DDG4 actions for ATLAS: Lorenzetti hit making inside `ddsim`, Lorenzetti production-cut regions, ATLAS stacking (Russian roulette). Built into the image.
- `plugins/idea_sd/` - builds the IDEA sensitive-detector actions (SCEPCal, dual-readout tubes) from k4geo without EDM4hep. Built into the image.
