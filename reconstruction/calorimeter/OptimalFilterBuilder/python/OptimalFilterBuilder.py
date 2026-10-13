"""OptimalFilterBuilder: calibrates OF2/OF2-COV weights from a minbias ESD, wrapping OF2Maker.py."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from OF2Maker import REGIONS, calibrate, load_noise_pulses, reference_vectors  # noqa: E402

MODES = ("white", "cov")


class OptimalFilterBuilder:
    def __init__(self, regions=None, mode="both", edep_threshold=0.0):
        self.regions = list(regions) if regions else list(REGIONS)
        self.modes = list(MODES) if mode == "both" else [mode]
        for m in self.modes:
            if m not in MODES:
                raise ValueError(f"invalid mode: {m!r} (use 'white', 'cov' or 'both')")
        self.edep_threshold = edep_threshold

    def run(self, minbias_files):
        results = {}
        failed = {}
        for name in self.regions:
            pulses = self._load(minbias_files, name)
            if pulses is None:
                continue

            g, gdot = reference_vectors(name)
            pedestal = REGIONS[name][4] == "OF"
            n_pulses = int(pulses.shape[0])

            try:
                modes = {}
                for mode in self.modes:
                    w_energy, w_phase, _ = calibrate(pulses, g, gdot, pedestal=pedestal, mode=mode)
                    modes[mode] = {"w_energy": w_energy.tolist(), "w_phase": w_phase.tolist()}
                results[name] = {"n_pulses": n_pulses, "modes": modes}
            except ValueError:
                failed[name] = n_pulses

        for name, n_pulses in failed.items():
            fallback = self._fallback_region(name, results)
            if fallback is None:
                continue
            results[name] = {"n_pulses": n_pulses, "modes": results[fallback]["modes"],
                             "fallback_from": fallback}
        return results

    def _fallback_region(self, name, results):
        """Another already-calibrated region with the same shaper/N/start_bc/kind
        (same electronics family), used when `name` itself has too few pulses."""
        _, shaper, n, start, kind = REGIONS[name]
        for other, entry in results.items():
            if "fallback_from" in entry:
                continue
            _, oshaper, on, ostart, okind = REGIONS[other]
            if (oshaper, on, ostart, okind) == (shaper, n, start, kind):
                return other
        return None

    def _load(self, minbias_files, name):
        pulses_list = []
        for f in minbias_files:
            try:
                p, _ = load_noise_pulses(f, name, edep_threshold=self.edep_threshold)
            except ValueError:
                continue
            if len(p) == 0:
                continue
            pulses_list.append(p)
        if not pulses_list:
            return None
        return np.concatenate(pulses_list)
