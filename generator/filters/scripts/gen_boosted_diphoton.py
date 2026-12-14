#!/usr/bin/env python3
import argparse
import sys
import os

from typing import List
from evtgen import Pythia8
from filters import Particle, SingleParticle, OverlappedEvents

from GenKernel import EventTape
from GaugiKernel import get_argparser_formatter
from GaugiKernel import LoggingLevel
from GaugiKernel import GeV

from reco.gen_job import merge_args, update_args, create_parallel_job

"""
Script: gen_boosted_diphoton.py
Purpose: Generates a toy boosted a -> gamma gamma event: one leading photon
         (SingleParticle gun) plus a second photon injected within DeltaR of
         it (OverlappedEvents, same mechanism gen_overlapped_zee.py uses for
         a boosted second electron, here with Particle=Particle.Photon and a
         near-symmetric energy split instead of the 0-200% default).

         There is no dedicated two-body a -> gamma gamma decay in this
         generator layer, so the opening angle is not computed from an
         exact decay kinematics: DeltaR is passed in directly, picked to
         match the boosted-decay estimate dR(gamma,gamma) ~= 2*m/pT for the
         resonance mass/pT you have in mind (see --help and the production
         wrapper for the chosen working points).
Usage:
    gen_boosted_diphoton.py --pt 100 --delta-r 0.10 --nov 10 -o GammaBoost.EVT.root
"""


def parse_args():
    parser = argparse.ArgumentParser(
        description="", formatter_class=get_argparser_formatter(), add_help=False
    )
    parser.add_argument("--run-number", action="store", dest="run_number", required=False,
                        type=int, default=0, help="The run number.")
    parser.add_argument("--output-level", action="store", dest="output_level", required=False,
                        type=str, default="INFO", help="The output level messenger.")
    parser.add_argument("--pt", action="store", dest="pt", required=True, type=float,
                        help="Leading photon pT (GeV); the second photon's energy is drawn "
                             "near this same value (see --rel-energy-min/max).")
    parser.add_argument("--delta-r", action="store", dest="delta_r", required=True, type=float,
                        help="Max cone radius for the second photon around the first "
                             "(OverlappedEvents draws a random position inside this cone, "
                             "not a fixed angle). Pick it as ~2*m/pT for the resonance "
                             "mass/pT you want to emulate.")
    parser.add_argument("--rel-energy-min", action="store", dest="rel_energy_min", required=False,
                        type=float, default=0.7,
                        help="Second photon energy, as a fraction of the first photon's "
                             "energy: lower bound (default 0.7 -> a near-symmetric pair, "
                             "not the library default of 0.0).")
    parser.add_argument("--rel-energy-max", action="store", dest="rel_energy_max", required=False,
                        type=float, default=1.3,
                        help="Second photon energy upper bound as a fraction of the "
                             "first photon's (default 1.3).")
    parser.add_argument("--eta", action="store", dest="eta", required=False, type=float,
                        default=0.0, help="Leading photon eta.")
    parser.add_argument("--phi", action="store", dest="phi", required=False, type=float,
                        default=1.52, help="Leading photon phi.")
    return merge_args(parser)


def main(events: List[int],
         logging_level: str,
         output_file: str,
         run_number: int,
         seed: int,
         pt: float,
         delta_r: float,
         rel_energy_min: float,
         rel_energy_max: float,
         eta: float,
         phi: float):

    outputLevel = LoggingLevel.toC(logging_level)

    tape = EventTape("EventTape", OutputFile=output_file, RunNumber=run_number)

    photon1 = SingleParticle(
        "Photon1",
        Pythia8("Generator", Seed=seed),
        Eta=eta, Phi=phi,
        Particle=Particle.Photon,
        Energy=pt * GeV,
        OutputLevel=outputLevel,
    )
    tape += photon1

    photon2 = OverlappedEvents(
        "Photon2",
        Pythia8("BoostedGenerator", Seed=seed),
        Particle=Particle.Photon,
        DeltaR=delta_r,
        OutputLevel=outputLevel,
    )
    # RelEnergyMin/Max are real C++ properties of OverlappedEvents (see
    # generator/filters/src/OverlappedEvents.cxx) but are not exposed by its
    # python __init__ (which only forwards Particle/Energy/DeltaR/HasLifetime/
    # AtRest) -- "Energy" there is also declared but never read in execute(),
    # the second photon's energy always comes from RelEnergyMin/Max * seed
    # energy, set through the generic Cpp.setProperty below.
    #
    # IMPORTANT, found while validating this script (not documented anywhere
    # in the library): the C++ formula is
    #   energy_fraction = RelEnergyMin + RelEnergyMax * random_flat()
    # i.e. RelEnergyMax is a WIDTH added on top of RelEnergyMin, not the
    # upper bound of the fraction (every other min/max pair in this codebase,
    # e.g. SingleParticle's EnergyMin/EnergyMax, uses the usual
    # "min + (max-min)*U" form -- OverlappedEvents is the one inconsistent
    # case). Passing RelEnergyMin/Max straight through as if they were
    # [min, max] (as this script's own --rel-energy-min/max flags are named,
    # matching how a user would naturally read them) would silently give
    # fraction in [rel_energy_min, rel_energy_min + rel_energy_max), not
    # [rel_energy_min, rel_energy_max) -- e.g. the --rel-energy-min/max
    # defaults below (0.7/1.3) would actually produce [0.7, 2.0), not
    # [0.7, 1.3). Converting here keeps this script's own CLI intuitive
    # (--rel-energy-min/max really are the achieved bounds) without touching
    # the C++ source.
    rel_energy_width = rel_energy_max - rel_energy_min
    photon2.setProperty("RelEnergyMin", rel_energy_min)
    photon2.setProperty("RelEnergyMax", rel_energy_width)

    tape += photon2
    tape.run(events)


if __name__ == "__main__":
    parser = parse_args()
    if len(sys.argv) == 1:
        parser.print_help()
        sys.exit(1)
    args = parser.parse_args()
    args = update_args(args)
    pool = create_parallel_job(args)
    pool(main,
        logging_level=args.output_level,
        run_number=args.run_number,
        pt=args.pt,
        delta_r=args.delta_r,
        rel_energy_min=args.rel_energy_min,
        rel_energy_max=args.rel_energy_max,
        eta=args.eta,
        phi=args.phi,
    )
