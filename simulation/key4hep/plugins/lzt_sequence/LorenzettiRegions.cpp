//====================================================================
//  DD4hep plugin LZT_AttachRegions  (run from the compact <plugins> after the GDML import)
//
//  Lorenzetti (ATLAS DetectorConstruction_v1.cxx) makes one G4Region per volume, on the logical volume with the
//  volume's name, with production cuts e-, e+, gamma, proton from AtlasDetectorConstruction.atlasCut(name).
//  The GDML round trip keeps the volumes but not the regions. This plugin reads the dump of scripts/dump_lzt_cuts.py
//  (text: "<lorenzetti name> <e-> <e+> <gamma> <proton>" per line, mm) and, for every TGeo volume whose name is that
//  name with "::" -> "__" (plus the GDML pointer suffix "0x..."), attaches a region carrying exactly those cuts (one
//  dd4hep::Region + LimitSet per cut set).
//  Arguments: -input <file>
//====================================================================
#include "DD4hep/DetFactoryHelper.h"
#include "DD4hep/Printout.h"
#include "TGeoManager.h"
#include "TGeoVolume.h"
#include <fstream>
#include <map>
#include <regex>
#include <sstream>
#include <tuple>

using namespace dd4hep;

static long lzt_attach_regions(Detector& description, int argc, char** argv) {
  std::string input;
  for (int i = 0; i < argc && argv[i]; ++i)
    if (std::string(argv[i]) == "-input") input = argv[++i];
  std::ifstream in(input);
  if (!in) except("LZT_AttachRegions", "cannot open %s", input.c_str());
  std::map<std::string, std::tuple<double, double, double, double>> cuts;
  std::string name; double e, p, g, pr;
  while (in >> name >> e >> p >> g >> pr) {
    std::string n = std::regex_replace(name, std::regex("::"), "__");
    cuts[n] = {e, p, g, pr};
  }
  std::map<std::tuple<double, double, double, double>, std::pair<Region, LimitSet>> sets;
  int iset = 0;
  auto get = [&](const std::tuple<double, double, double, double>& c) {
    auto it = sets.find(c);
    if (it != sets.end()) return it->second;
    std::string nm = "LztCuts" + std::to_string(iset++);
    LimitSet ls(nm);
    const char* parts[4] = {"e-", "e+", "gamma", "proton"};
    double vals[4] = {std::get<0>(c), std::get<1>(c), std::get<2>(c), std::get<3>(c)};
    for (int k = 0; k < 4; ++k) {
      Limit l; l.particles = parts[k]; l.name = "cut"; l.value = vals[k] * dd4hep::mm; l.unit = "mm";
      ls.addCut(l);
    }
    description.addLimitSet(ls);
    Region r("LztRegion" + std::to_string(iset - 1));
    r.setStoreSecondaries(false);
    r.limits().push_back(nm);
    description.addRegion(r);
    printout(INFO, "LZT_AttachRegions", "%s: e- %g e+ %g gamma %g proton %g mm", r.name(), vals[0], vals[1], vals[2], vals[3]);
    return sets[c] = {r, ls};
  };
  static const std::regex suffix("0x[0-9a-f]+$");
  int n = 0;
  TIter next(gGeoManager->GetListOfVolumes());
  while (TGeoVolume* v = (TGeoVolume*)next()) {
    std::string base = std::regex_replace(v->GetName(), suffix, "");
    auto it = cuts.find(base);
    if (it == cuts.end()) continue;
    auto rl = get(it->second);
    Volume vol(v);
    vol.setRegion(rl.first);
    vol.setLimitSet(rl.second);
    ++n;
  }
  printout(INFO, "LZT_AttachRegions", "regions attached to %d volumes (%zu Lorenzetti names, %zu cut sets)", n, cuts.size(), sets.size());
  return 1;
}
DECLARE_APPLY(LZT_AttachRegions, lzt_attach_regions)
