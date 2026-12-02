# IDEA sensitive-detector actions from k4geo/plugins, built WITHOUT EDM4HEP.
# k4geo only builds its k4geoG4 library when EDM4HEP is found (not available on this machine),
# but these three actions only use DD4hep/DDG4 and Geant4: they write Geant4Calorimeter::Hit
# collections (SCEPCal_MainEdep/Scounts/Ccounts, SCEPCal_Timing*, DRBTScin/DRBTCher,
# DRETScin/Cher Left/Right) into ddsim's DD4hep-native ROOT output. Sources are compiled straight
# from the k4geo checkout, unmodified.
cmake_minimum_required(VERSION 3.14)
project(IdeaSDActions CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

set(K4GEO_SRC $ENV{K4GEO_SRC} CACHE PATH "k4geo checkout (cmake -DK4GEO_SRC=...)")
set(K4GEO_INSTALL ${K4GEO_SRC}/install CACHE PATH "k4geo install")

find_package(DD4hep REQUIRED COMPONENTS DDCore DDG4)
find_package(Geant4 REQUIRED)
find_package(ROOT REQUIRED COMPONENTS Physics)

dd4hep_add_plugin(IdeaSDActions SOURCES
  ${K4GEO_SRC}/plugins/SCEPCal_MainSDAction.cpp
  ${K4GEO_SRC}/plugins/SCEPCal_TimingSDAction.cpp
  ${K4GEO_SRC}/plugins/DRTubesSDAction.cpp
  USES DD4hep::DDCore DD4hep::DDG4 ${Geant4_LIBRARIES} ROOT::Physics
       ${K4GEO_INSTALL}/lib/libdetectorSegmentations${CMAKE_SHARED_LIBRARY_SUFFIX})
target_include_directories(IdeaSDActions PRIVATE ${K4GEO_SRC}/plugins
  ${K4GEO_SRC}/detectorSegmentations/include ${K4GEO_SRC}/detector/calorimeter/dual-readout-tubes/include)
install(TARGETS IdeaSDActions LIBRARY DESTINATION lib)
