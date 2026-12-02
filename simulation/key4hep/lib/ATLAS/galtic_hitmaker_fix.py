"""
--pre-init workaround for Lorenzetti python_refactory (commit 2c51fa7), detector GALTIC.

Problem (found 2026-11-27): GALTIC's CaloSamplingLayer (geometry/GALTIC/python/Layer.py) has no EtaBins, PhiBins,
ZMin or ZMax attributes, but CaloHitMakerCfg (reconstruction/calorimeter/CaloHitBuilder/python/CaloHitMaker.py) reads
exactly those with getattr(..., default). The CaloGridCellTool of every maker therefore gets EtaBins = PhiBins = []
and ZMin = ZMax = 0, so identify() rejects every step (z_mid > 0 and z_mid <= 0) and the HIT file has 0 hits. Besides,
one maker is made per volume, so the extra readout segments of EMEC/HEC are never used, and the three TileExt
samplings of a side share the collection key "Collection_A" / "Collection_B".

Fix without touching Lorenzetti: after GalticDetectorConstruction.__init__, replace det.samplings by one adapter per
readout segment that carries what CaloHitMakerCfg expects:
  ZMin/ZMax = Z centre -+ ZSize/2, RMin/RMax as in the JSON;
  EtaBins from the legacy v1 rule kept in the same repository (geometry/ATLAS/python/v1/legacy/SensitiveDetector.py),
    with the segment's eta_min/eta_max (None = from the volume corners; negated on the z < 0 side);
  PhiBins: legacy rule np.round(arange(-pi, pi + dphi, dphi), 4); with phi_shift != 0 (LAr barrel, -pi/1024) the
    legacy atlasLArPhiShift edges -pi + k dphi + shift (rounded to 7 digits);
  Segment = the readout segment (enters the new hash: (sampling + 17 side) 1e7 + segment 1e6 + bin);
  CollectionKey = the JSON key, made unique (Collection_<volume>_<segment>) when the JSON repeats it.
The C++ geometry is untouched (it is read from galtic_geometry.json), so only the hit binning is affected.
Usage: simu_trf.py ... --pre-init "import runpy; runpy.run_path('<this file>')"  (not exec(): simu_trf runs pre_init inside main())
"""
import numpy as np
import sys as _sys
import GALTIC  # noqa: F401  (GALTIC/__init__ re-exports a class named DetectorConstruction, so take the module from sys.modules)
_GD = _sys.modules["GALTIC.DetectorConstruction"]


def _xy_z_to_eta(r_xy, z):
    theta = np.arctan2(r_xy, z) if z != 0 else np.pi / 2
    return -np.log(np.tan(theta / 2.0))


def _eta_bins(rmin, rmax, zmin, zmax, deta, emin, emax):
    # geometry/ATLAS/python/v1/legacy/SensitiveDetector.py, same branches and rounding
    if zmin > 0:
        a = round(_xy_z_to_eta(rmax, zmin), 4) if emin is None else emin
        b = round(_xy_z_to_eta(rmin, zmax), 4) if emax is None else emax
        return np.round(np.arange(a, b, step=deta), 4).tolist()
    if zmax < 0:
        a = round(_xy_z_to_eta(rmax, zmax), 4) if not emin else emin
        b = round(_xy_z_to_eta(rmin, zmin), 4) if not emax else emax
        return np.flip(np.round(np.arange(a, b, step=-1 * deta), 4)).tolist()
    a = round(_xy_z_to_eta(rmax, 0), 4) if emin is None else emin
    b = round(_xy_z_to_eta(rmin, zmax), 4) if emax is None else emax
    right = np.round(np.arange(a, b, step=deta), 4)
    a = round(_xy_z_to_eta(rmax, 0), 4) if emin is None else emin
    b = round(_xy_z_to_eta(rmin, zmin), 4) if emax is None else emax
    left = np.flip(np.round(np.arange(a, b, step=-1 * deta), 4))
    return np.concatenate((left, right[1::])).tolist()


def _phi_bins(dphi, shift):
    if shift:
        n = int(round(2 * np.pi / dphi))
        return [round(-np.pi + k * (2 * np.pi / n) + shift, 7) for k in range(n + 1)]
    return np.round(np.arange(-np.pi, np.pi + dphi, step=dphi), 4).tolist()


# old v1 LAr optimal-filter weights (LZT_ATLAS_GEOMETRY/python/v1/ECAL.py, EMEC.py, HEC.py: the same for all LAr)
_LAR_OF_E = [-0.0000853580, 0.265132, 0.594162, 0.389505, 0.124353]
_LAR_OF_T = [-0.0000853580, -12.870312690734863, -27.39136505126953, 8.075883865356445, 13.768877029418945]
try:
    from CaloCellBuilder import CaloFlags as _CaloFlags
    _CaloFlags.DoCOF = True  # Tile: constrained optimal filter (5 samples in galtic_geometry.json, no 5-sample weights)
except Exception as _e:  # noqa
    print("galtic_hitmaker_fix: CaloFlags not available:", _e)


class _SegmentSampling:
    """What CaloHitMakerCfg / CaloHitBuilder.compile read from a sampling, for one readout segment."""

    def __init__(self, layer, seg, key):
        self.layer = layer
        self.Name = layer.Name
        self.Sampling = layer.Sampling
        self.Detector = layer.Detector
        self.BunchIdStart = layer.BunchIdStart
        self.BunchIdEnd = layer.BunchIdEnd
        self.Noise = seg.Noise
        self.CollectionKey = key
        self.Segment = seg.Segment
        self.RMin, self.RMax = layer.RMin, layer.RMax
        self.ZMin, self.ZMax = layer.Z - layer.ZSize / 2.0, layer.Z + layer.ZSize / 2.0
        self.DeltaEta, self.DeltaPhi, self.PhiShift = seg.DeltaEta, seg.DeltaPhi, seg.PhiShift
        emin, emax = seg.EtaMin, seg.EtaMax
        if self.ZMax < 0:  # side B: the JSON gives |eta|
            emin = -emin if emin is not None else None
            emax = -emax if emax is not None else None
        self.EtaBins = _eta_bins(self.RMin, self.RMax, self.ZMin, self.ZMax, self.DeltaEta, emin, emax)
        self.PhiBins = _phi_bins(self.DeltaPhi, self.PhiShift)
        self.EtaMin, self.EtaMax = min(self.EtaBins), max(self.EtaBins)
        # digitization (CaloCellBuilder / CaloCellMakerCfg): the layer only has OfWeightsEnergy/OfWeightsTime, empty in
        # galtic_geometry.json; LAr takes the 5-sample weights of the old v1 (identical for PSB, EMB, PSE, EMEC, HEC);
        # the Tile goes through the constrained optimal filter (CaloFlags.DoCOF, set below), which needs no weights.
        self.OFWeightsEnergy = list(layer.OfWeightsEnergy) or list(_LAR_OF_E)
        self.OFWeightsTime = list(layer.OfWeightsTime) or list(_LAR_OF_T)
        # galtic_geometry.json hard-codes the pulse files under /home/joao.pinto/...; same files are in the checkout
        # (byte-identical to the old v1 pulseLar.dat / pulseTile.dat)
        import os as _os
        self.Shaper = _os.path.join(_os.environ.get("LORENZETTI_DIR", "/workspace/lorenzetti"), "geometry", "GALTIC", "data",
                                   _os.path.basename(layer.Shaper))
        self.sv = self  # CaloCellMakerCfg reads sampling.sv.pv.Z
        self.pv = self
        self.Z = layer.Z

    def __getattr__(self, k):  # Samples, Shaper, StartSamplingBC, ... from the GALTIC layer
        return getattr(self.__dict__["layer"], k)

    def sensitive(self):
        return self

    def volume(self):
        return self

    def name(self):
        return f"{self.layer.name()}_{self.Segment}"


_orig_init = _GD.GalticDetectorConstruction.__init__


def _patched_init(self, *a, **kw):
    _orig_init(self, *a, **kw)
    out, keys = [], {}
    for layer in self.samplings:
        for seg in (layer.readout_segments() if callable(layer.readout_segments) else layer.readout_segments):
            keys.setdefault(seg.CollectionKey, []).append((layer, seg))
    for layer in self.samplings:
        for seg in (layer.readout_segments() if callable(layer.readout_segments) else layer.readout_segments):
            key = seg.CollectionKey
            if len(keys[key]) > 1:
                key = f"Collection_{layer.name()}_{seg.Segment}"
            out.append(_SegmentSampling(layer, seg, key))
    self.samplings = out
    print(f"galtic_hitmaker_fix: {len(out)} hit makers (one per readout segment)")


_GD.GalticDetectorConstruction.__init__ = _patched_init
_GD.DetectorConstruction = _GD.GalticDetectorConstruction
