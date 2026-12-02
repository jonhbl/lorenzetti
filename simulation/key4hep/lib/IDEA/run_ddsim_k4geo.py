"""
ddsim wrapper for IDEA_o2_v01 on macOS: pre-loads the k4geo libraries (plain ddsim does not) and
the IDEA sensitive-detector actions built without EDM4HEP (simulation/key4hep/plugins/idea_sd, libIdeaSDActions).
DD4hep finds plugin factories through DD4HEP_LIBRARY_PATH on macOS (SIP strips DYLD_* variables
from protected binaries such as /usr/bin/time), so the plugin directory is added there too.
Same command-line flags as ddsim.
"""
import logging
import os
import sys

PLUGIN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "plugins", "idea_sd", "install", "lib")
PLUGIN_DIR = os.path.normpath(PLUGIN_DIR)
os.environ["DD4HEP_LIBRARY_PATH"] = PLUGIN_DIR + ":" + os.environ.get("DD4HEP_LIBRARY_PATH", "")

from ROOT import gSystem  # noqa: E402
for lib in ["libdetectorSegmentations", "libdetectorSegmentationsPlugin", "libdetectorCommon", "libk4geo",
            os.path.join(PLUGIN_DIR, "libIdeaSDActions" + (".dylib" if sys.platform == "darwin" else ".so"))]:
    if gSystem.Load(lib) < 0:
        print("WARNING failed to load", lib, file=sys.stderr)

from DDSim.DD4hepSimulation import DD4hepSimulation  # noqa: E402
logging.basicConfig(format='%(name)-16s %(levelname)s %(message)s', level=logging.INFO, stream=sys.stdout)
RUNNER = DD4hepSimulation()
RUNNER.parseOptions()
if not RUNNER.run():
    sys.exit(1)
