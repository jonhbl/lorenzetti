//====================================================================
//  LorenzettiSequenceAction
//
//  DDG4 action that runs Lorenzetti's OWN hit making (python_refactory, commit 2c51fa7) on the Geant4 steps of a ddsim
//  job: it owns a Lorenzetti RunSequence (kernel/G4Kernel/src/RunSequence.cxx) built with the algorithms that the ddsim
//  steering configured exactly as simu_trf.py does (CaloHitBuilder: one CaloHitMaker per sampling + CaloHitMerge, and
//  RootStreamHITMaker), and calls, like Lorenzetti's own EventAction / SteppingAction:
//    begin of event -> RunSequence::BeginOfEvent()  (pre_execute of every algorithm)
//    every step     -> RunSequence::ExecuteEvent()  (edep > 0 steps to every CaloHitMaker)
//    end of event   -> RunSequence::EndOfEvent()    (post_execute: merge, write the HIT tree)
//  The output is a Lorenzetti HIT file (<Output>.0) with the DD4hep showers, read by digit_trf.py unchanged.
//
//  Properties:
//    Algorithms : addresses (decimal, as Gaugi::Algorithm*) of the initialized algorithms, in execution order
//    Output     : output file name (RunSequence appends ".<thread id>")
//    Timeout    : event timeout [s]
//    RenameVolumes : strip the GDML pointer suffix and turn "__" back into "::" in logical volume names (FCal tool)
//    RenameMaterials : "old=new" pairs applied to G4 material names at the first event (the GDML round trip
//                      writes "PLASTIC SCINTILLATOR" as "PLASTIC_SCINTILLATOR"; Lorenzetti's tools test the name)
//====================================================================
#include "DD4hep/Printout.h"
#include "DDG4/Factories.h"
#include "DDG4/Geant4EventAction.h"
#include "DDG4/Geant4RunAction.h"
#include "DDG4/Geant4SteppingAction.h"

#include "G4Event.hh"
#include "G4Material.hh"
#include "G4LogicalVolumeStore.hh"
#include <regex>
#include "G4Step.hh"

#include "G4Kernel/RunSequence.h"
#include "GaugiKernel/Algorithm.h"

#include <memory>
#include <string>
#include <vector>

namespace dd4hep {
namespace sim {

class LorenzettiSequenceAction : public Geant4SteppingAction {
  std::vector<std::string> m_algAddrs, m_rename;
  std::string m_output = "dd4hep.HIT.root";
  int m_timeout = 3600;
  bool m_renameVolumes = false;
  std::vector<Gaugi::Algorithm*> m_algs;
  RunSequence* m_seq = nullptr;

  void setup() {
    if (m_seq) return;
    for (const auto& s : m_algAddrs) m_algs.push_back(reinterpret_cast<Gaugi::Algorithm*>(std::stoull(s)));
    for (const auto& r : m_rename) {
      auto p = r.find('=');
      const std::string from = r.substr(0, p), to = r.substr(p + 1);
      for (auto* m : *G4Material::GetMaterialTable())
        if (m->GetName() == from) { m->SetName(to); printout(INFO, name(), "material %s renamed %s", from.c_str(), to.c_str()); }
    }
    if (m_renameVolumes) {  // GDML import: "LAr__FCAL__Module1__A__Gap0x5555..." -> "LAr::FCAL::Module1::A::Gap"
      static const std::regex suffix("0x[0-9a-f]+$"), sep("__");
      int n = 0;
      for (auto* lv : *G4LogicalVolumeStore::GetInstance()) {
        std::string nm = std::regex_replace(std::regex_replace(lv->GetName(), suffix, ""), sep, "::");
        if (nm != lv->GetName()) { lv->SetName(nm); ++n; }
      }
      printout(INFO, name(), "%d logical volumes renamed to their Lorenzetti names", n);
    }
    m_seq = new RunSequence(1, m_timeout, m_algs, m_output);
    printout(INFO, name(), "Lorenzetti RunSequence with %zu algorithms, output %s.0", m_algs.size(), m_output.c_str());
  }

public:
  LorenzettiSequenceAction(Geant4Context* ctxt, const std::string& nam) : Geant4SteppingAction(ctxt, nam) {
    declareProperty("Algorithms", m_algAddrs);
    declareProperty("Output", m_output);
    declareProperty("Timeout", m_timeout);
    declareProperty("RenameMaterials", m_rename);
    declareProperty("RenameVolumes", m_renameVolumes);
    eventAction().callAtBegin(this, &LorenzettiSequenceAction::beginEvent);
    eventAction().callAtEnd(this, &LorenzettiSequenceAction::endEvent);
    runAction().callAtEnd(this, &LorenzettiSequenceAction::endRun);
  }
  virtual ~LorenzettiSequenceAction() { endRun(nullptr); }

  void beginEvent(const G4Event*) { setup(); m_seq->BeginOfEvent(); }
  void endEvent(const G4Event*) { if (m_seq) m_seq->EndOfEvent(); }
  void endRun(const G4Run*) {
    if (!m_seq) return;
    delete m_seq;  // saves the StoreGate file, as when Geant4 deletes Lorenzetti's G4Run
    m_seq = nullptr;
    for (auto* a : m_algs) a->finalize();
    printout(INFO, name(), "Lorenzetti RunSequence closed");
  }
  virtual void operator()(const G4Step* step, G4SteppingManager*) override {
    if (m_seq) m_seq->ExecuteEvent(step);
  }
};

}  // namespace sim
}  // namespace dd4hep

DECLARE_GEANT4ACTION(LorenzettiSequenceAction)
