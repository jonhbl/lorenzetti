//====================================================================
//  LorenzettiAtlasStackingAction
//
//  DDG4 copy of Lorenzetti's StackingAction (kernel/G4Kernel/src/actions/StackingAction.cxx, python_refactory 2c51fa7),
//  the stacking action of its AtlasG4 settings (AthenaStackingAction of Athena 23.0.14):
//    kill neutrinos; kill photons of total energy < 50 eV;
//    neutron Russian roulette: weight < 10 and E_kin < 2 MeV -> survives with probability 1/10, weight 10;
//    photon Russian roulette: same, for photons born in a logical volume whose name starts with one of LArTreeVolumes
//    (AtlasDetectorConstruction.ATLAS_LAR_TREE) and E_kin < 0.5 MeV.
//  LV names must already be Lorenzetti's ("::"), i.e. LorenzettiSequenceAction with RenameVolumes.
//  Properties: LArTreeVolumes (vector<string>)
//====================================================================
#include "DD4hep/Printout.h"
#include "DDG4/Factories.h"
#include "DDG4/Geant4StackingAction.h"
#include "G4Track.hh"
#include "G4Gamma.hh"
#include "G4Neutron.hh"
#include "G4VTouchable.hh"
#include "G4VPhysicalVolume.hh"
#include "G4LogicalVolume.hh"
#include "Randomize.hh"
#include "CLHEP/Units/SystemOfUnits.h"
#include <unordered_map>

namespace dd4hep {
namespace sim {

class LorenzettiAtlasStackingAction : public Geant4StackingAction {
  std::vector<std::string> m_larTree;
  std::unordered_map<const G4LogicalVolume*, bool> m_cache;
  long m_nKilledN = 0, m_nKeptN = 0, m_nKilledG = 0, m_nKeptG = 0;

  bool isLArTree(const G4LogicalVolume* lv) {
    auto it = m_cache.find(lv);
    if (it != m_cache.end()) return it->second;
    bool lar = false;
    const std::string& name = lv->GetName();
    for (const auto& p : m_larTree)
      if (name.compare(0, p.size(), p) == 0) { lar = true; break; }
    return m_cache[lv] = lar;
  }

public:
  LorenzettiAtlasStackingAction(Geant4Context* ctxt, const std::string& nam) : Geant4StackingAction(ctxt, nam) {
    declareProperty("LArTreeVolumes", m_larTree);
  }
  virtual ~LorenzettiAtlasStackingAction() {
    printout(ALWAYS, name(), "Russian roulette: neutrons killed %ld kept %ld, photons killed %ld kept %ld", m_nKilledN,
             m_nKeptN, m_nKilledG, m_nKeptG);
  }
  virtual TrackClassification classifyNewTrack(G4StackManager*, const G4Track* track) override {
    const G4ParticleDefinition* def = track->GetDefinition();
    const int pdg = std::abs(def->GetPDGEncoding());
    if (pdg == 12 || pdg == 14 || pdg == 16) return TrackClassification(fKill);
    if (def == G4Gamma::GammaDefinition() && track->GetTotalEnergy() < 0.00005 * CLHEP::MeV) return TrackClassification(fKill);
    if (def == G4Neutron::NeutronDefinition() && track->GetWeight() < 10. && track->GetKineticEnergy() < 2. * CLHEP::MeV) {
      if (G4UniformRand() > 1. / 10.) { ++m_nKilledN; return TrackClassification(fKill); }
      const_cast<G4Track*>(track)->SetWeight(10.); ++m_nKeptN;
      return TrackClassification(fUrgent);
    }
    if (def == G4Gamma::GammaDefinition() && track->GetOriginTouchable() && track->GetWeight() < 10. &&
        track->GetKineticEnergy() < 0.5 * CLHEP::MeV) {
      const G4VPhysicalVolume* pv = track->GetOriginTouchable()->GetVolume();
      if (pv && isLArTree(pv->GetLogicalVolume())) {
        if (G4UniformRand() > 1. / 10.) { ++m_nKilledG; return TrackClassification(fKill); }
        const_cast<G4Track*>(track)->SetWeight(10.); ++m_nKeptG;
        return TrackClassification(fUrgent);
      }
    }
    return TrackClassification(fUrgent);
  }
};

}  // namespace sim
}  // namespace dd4hep
DECLARE_GEANT4ACTION(LorenzettiAtlasStackingAction)
