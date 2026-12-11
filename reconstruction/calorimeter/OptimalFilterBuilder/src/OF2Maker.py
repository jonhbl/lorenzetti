"""OF2Maker: estimates the noise covariance C and solves the OF2/OF2-COV
Lagrange system (Goncalves et al., JCAE 33 (2022) 1601-1611, Eqs. 1-11) for
a detector region.
"""

from pathlib import Path

import awkward as ak
import numpy as np
import uproot

GEOM = Path(__file__).resolve().parents[4] / "geometry" / "data"

# name -> (sampling_id, shaper, N, StartSamplingBC, kind)
REGIONS = {
    "TileCal1": (5, "pulseTile.dat", 7, -3, "OF"),
    "TileCal2": (6, "pulseTile.dat", 7, -3, "OF"),
    "TileCal3": (7, "pulseTile.dat", 7, -3, "OF"),
    "TileExt1": (8, "pulseTile.dat", 7, -3, "OF"),
    "TileExt2": (9, "pulseTile.dat", 7, -3, "OF"),
    "TileExt3": (10, "pulseTile.dat", 7, -3, "OF"),
    "EMB1": (2, "pulseLar.dat", 5, -2, "BLUE"),
    "EMB2": (3, "pulseLar.dat", 5, -2, "BLUE"),
    "EMB3": (4, "pulseLar.dat", 5, -2, "BLUE"),
}


def extract(esd_path, sampling_id, cells_key="Cells"):
    br = f"CaloDetDescriptorContainer_{cells_key}"
    tree = uproot.open(esd_path)["CollectionTree"]
    arr = tree.arrays([f"{br}.sampling", f"{br}.pulse", f"{br}.edep"], library="ak")

    sampling = ak.to_numpy(ak.flatten(arr[f"{br}.sampling"]))
    pulse_raw = ak.flatten(arr[f"{br}.pulse"])
    has_pulse = ak.to_numpy(ak.num(pulse_raw, axis=1)) > 0  # a --save-all-cells ESD can
    mask = (sampling == sampling_id) & has_pulse  # have placeholder cells with no pulse
    if not mask.any():
        return None

    event_idx = ak.local_index(arr[f"{br}.sampling"], axis=0)
    event_of_cell = ak.to_numpy(
        ak.flatten(ak.broadcast_arrays(event_idx, arr[f"{br}.sampling"])[0])
    )
    pulse = ak.to_numpy(ak.to_regular(pulse_raw[mask], axis=1)).astype(float)
    edep = ak.to_numpy(ak.flatten(arr[f"{br}.edep"]))
    return pulse, event_of_cell[mask], edep[mask]


def load_noise_pulses(path, region_name, edep_threshold=0.0):
    sid = REGIONS[region_name][0]
    found = extract(path, sid)
    if found is None:
        raise ValueError(
            f"no cell from region {region_name} (sampling={sid}) in {path}"
        )
    pulse, event, edep = found
    mask = edep <= edep_threshold
    return pulse[mask], event[mask]


def reference_vectors(region_name):
    _, shaper_file, n_samples, start_bc, _ = REGIONS[region_name]
    t, y = np.loadtxt(GEOM / shaper_file, unpack=True)
    dy = np.gradient(y, t)

    zero_index = int(np.argmin(np.abs(t)))
    step = 25.0 / (t[1] - t[0])
    g = np.zeros(n_samples)
    gdot = np.zeros(n_samples)
    for k in range(n_samples):
        idx = zero_index + int(round((k + start_bc) * step))
        if 0 <= idx < len(y):
            g[k], gdot[k] = y[idx], dy[idx]
    return g, gdot


def build_B(C, g, gdot, pedestal=True):
    N = len(g)
    n_con = 3 if pedestal else 2
    B = np.zeros((N + n_con, N + n_con))
    B[:N, :N] = C
    B[:N, N] = -g
    B[:N, N + 1] = -gdot
    B[N, :N] = g
    B[N + 1, :N] = gdot
    if pedestal:
        B[:N, N + 2] = -1.0
        B[N + 2, :N] = 1.0
    return B


def of_weights(C, g, gdot, pedestal=True, target="amplitude"):
    N = len(g)
    n_con = 3 if pedestal else 2
    B = build_B(
        np.asarray(C, dtype=float),
        np.asarray(g, dtype=float),
        np.asarray(gdot, dtype=float),
        pedestal,
    )
    z = np.zeros(N + n_con)
    if target == "amplitude":
        z[N] = 1.0
    elif target == "phase":
        z[N + 1] = -1.0
    else:
        raise ValueError(target)
    q = np.linalg.solve(B, z)
    return q[:N]


def estimate_covariance(noise_pulses, mode="cov"):
    """mode='white': diagonal of C only (white noise). 'cov': full C."""
    C_full = np.cov(np.asarray(noise_pulses, dtype=float), rowvar=False)
    if mode == "white":
        return np.diag(np.diag(C_full))
    if mode == "cov":
        return C_full
    raise ValueError(f"unknown mode: {mode!r} (use 'white' or 'cov')")


def calibrate(noise_pulses, g, gdot, pedestal=True, mode="cov"):
    N = len(g)
    if noise_pulses.shape[0] < 2 * N:
        raise ValueError(
            f"too few pulses to calibrate ({noise_pulses.shape[0]}); need >= {2 * N}"
        )
    C = estimate_covariance(noise_pulses, mode)
    w_energy = of_weights(C, g, gdot, pedestal=pedestal, target="amplitude")
    w_phase = of_weights(C, g, gdot, pedestal=pedestal, target="phase")
    return w_energy, w_phase, C
