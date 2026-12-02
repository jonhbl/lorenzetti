"""
--pre-init for Lorenzetti python_refactory (commit 2c51fa7): turn on the realistic ATLAS geometry.

Problem (found 2026-11-27): simu_trf.py --detector ATLAS calls DetectorConstructionCfg("ATLAS", version="ATLAS") with
no geometry keyword, and the factory builds ATLAS.v1.AtlasDetectorConstruction whose arguments all default to False.
AtlasGeometryFlags (geometry/ATLAS/python/AtlasGeometryFlags.py) is never read by the construction, so the "ATLAS"
detector is the stylized v1 calorimeter (only the hit rule changes: active energy, Birks, TOF, Tile PMTs).

This file sets AtlasGeometryFlags with apply_defaults(enable_atlas=True) (every boolean on) and switches off what
cannot run or cannot be reproduced on the DD4hep side:
  AtlasRun4, TileAtlasRun4, AtlasForwardShielding, AtlasBarrelGapServices, AtlasFullField: need the GeoModel Run 4
    SQLite dump and the GeoModel libraries (not in this build; apply_defaults already turns them off without it);
  AtlasFcalFrozenShowers: frozen-shower fast simulation (shower library), not a geometry;
and wraps DetectorConstructionCfg so that, for version="ATLAS", the flags are passed as keyword arguments.
Usage: simu_trf.py --detector ATLAS ... --pre-init "import runpy; runpy.run_path('<this file>')"
"""
import dataclasses
import sys

from ATLAS import AtlasGeometryFlags as G
import GeoKernel
import GeoKernel.DetectorConstructionCfg  # noqa: F401
_cfgmod = sys.modules["GeoKernel.DetectorConstructionCfg"]  # the package re-exports a function of the same name

G.apply_defaults(enable_atlas=True)
for k in ["AtlasRun4", "TileAtlasRun4", "AtlasForwardShielding", "AtlasBarrelGapServices", "AtlasFullField",
          "AtlasFcalFrozenShowers"]:
    setattr(G, k, False)

KW = {f.name: getattr(G, f.name) for f in dataclasses.fields(G)}
KW = {k: v for k, v in KW.items() if v not in (None, "")}

_orig = _cfgmod.DetectorConstructionCfg


def DetectorConstructionCfg(name="ATLAS", version=None, *a, **kw):
    if (version or name or "").upper() == "ATLAS":
        for k, v in KW.items():
            kw.setdefault(k, v)
    return _orig(name, version, *a, **kw)


_cfgmod.DetectorConstructionCfg = DetectorConstructionCfg
GeoKernel.DetectorConstructionCfg = DetectorConstructionCfg
for mod in list(sys.modules.values()):  # modules that already did `from GeoKernel import DetectorConstructionCfg`
    if getattr(mod, "DetectorConstructionCfg", None) is _orig:
        mod.DetectorConstructionCfg = DetectorConstructionCfg
print("atlas_realistic_flags:", {k: v for k, v in KW.items()})
