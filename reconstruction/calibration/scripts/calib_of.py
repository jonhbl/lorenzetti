#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

from OptimalFilterBuilder import OptimalFilterBuilder, REGIONS

"""
Script: calib_of.py
Purpose: Calibrates the Optimal Filter weights (OF2 / OF2-COV) from a real
         minbias ESD, offline. Same role digit_trf.py/reco_trf.py play for
         digitization/reconstruction, but for OF weight calibration.
Usage:
    calib_of.py -i minbias.ESD.root -o calib_of.json
    calib_of.py -i minbias.ESD.root -o calib_of.json --mode cov --regions TileCal1 EMB2
"""


def parse_args():
    parser = argparse.ArgumentParser(
        description="", formatter_class=argparse.ArgumentDefaultsHelpFormatter, add_help=False
    )
    parser.add_argument("-i", "--input-file", action="store", dest="input_file", nargs="+", required=True,
                        help="Minbias ESD.root file(s).")
    parser.add_argument("-o", "--output-file", action="store", dest="output_file", required=True,
                        help="Output JSON with the calibrated weights per region.")
    parser.add_argument("--mode", action="store", dest="mode", choices=["white", "cov", "both"],
                        default="both")
    parser.add_argument("--regions", action="store", dest="regions", nargs="+", default=list(REGIONS),
                        choices=list(REGIONS))
    parser.add_argument("--edep-threshold", action="store", dest="edep_threshold", type=float, default=0.0,
                        help="edep threshold to consider a cell 'noise only'.")
    parser.add_argument("-l", "--output-level", action="store", dest="output_level", type=str, default="INFO")
    return parser


def main(input_file, output_file, mode, regions, edep_threshold, output_level="INFO"):
    builder = OptimalFilterBuilder(regions=regions, mode=mode, edep_threshold=edep_threshold)
    results = builder.run(input_file)

    if output_level.upper() != "QUIET":
        for name, r in results.items():
            tag = f" (fallback from {r['fallback_from']})" if "fallback_from" in r else ""
            for mode_name, m in r["modes"].items():
                w = [round(x, 4) for x in m["w_energy"]]
                print(f"{name:10s} {mode_name:10s} n_pulses={r['n_pulses']:<8d} w_energy={w}{tag}")

    out_path = Path(output_file)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=1))
    print(f"\n-> {output_file}")


if __name__ == "__main__":
    parser = parse_args()
    if len(sys.argv) == 1:
        parser.print_help()
        sys.exit(1)
    args = parser.parse_args()
    main(
        input_file=args.input_file,
        output_file=args.output_file,
        mode=args.mode,
        regions=args.regions,
        edep_threshold=args.edep_threshold,
        output_level=args.output_level,
    )
