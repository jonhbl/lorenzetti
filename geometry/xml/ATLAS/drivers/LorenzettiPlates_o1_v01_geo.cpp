//====================================================================
//  LorenzettiPlates_o1_v01
//
//  One-to-one DD4hep transcription of the two volume builders in the
//  Lorenzetti framework's DetectorConstruction_v1.cxx
//  (CreateHorizontalPlates / CreateVerticalPlates): a Vacuum tube
//  envelope filled with plain G4Tubs-like slices, nothing else.
//
//    plates="horizontal": slices are concentric shells stacked outwards
//                         from rmin, in the order listed (Lorenzetti:
//                         absorber first, then gap). rmax is derived.
//    plates="vertical":   slices are discs (rmin..rmax) stacked along z
//                         starting from the face of the envelope that
//                         looks at the interaction point, in the order
//                         listed (Lorenzetti: gap first, then absorber,
//                         for both signs of z). The summed thickness
//                         must equal 2*dz.
//
//  <detector name=".." type="LorenzettiPlates_o1_v01" id=".." readout="..">
//    <sensitive type="calorimeter"/>             (only if a slice is sensitive)
//    <dimensions plates="horizontal" rmin=".." dz=".." z_offset=".."/>
//    <dimensions plates="vertical"   rmin=".." rmax=".." dz=".." z_offset=".."/>
//    <layer repeat="N"> <slice material=".." thickness=".." sensitive="yes"/> ... </layer>
//    ... further <layer> blocks continue the same stack ...
//  </detector>
//
//  Volume IDs: system, layer (running index over all repeats), slice.
//====================================================================
#include "DD4hep/DetFactoryHelper.h"
#include "DD4hep/Printout.h"

#include <cmath>
#include <stdexcept>
#include <string>

namespace det {

static dd4hep::Ref_t createLorenzettiPlates(dd4hep::Detector& description, xml_h e,
                                            dd4hep::SensitiveDetector sens) {
  xml_det_t x_det = e;
  const std::string name = x_det.nameStr();
  dd4hep::DetElement sdet(name, x_det.id());

  xml_comp_t dim(x_det.child(_U(dimensions)));
  const std::string plates = dim.attr<std::string>(_Unicode(plates));
  const bool horizontal = (plates == "horizontal");
  if (!horizontal && plates != "vertical") {
    throw std::runtime_error("LorenzettiPlates_o1_v01: " + name + ": plates must be 'horizontal' or 'vertical'");
  }
  const double rmin = dim.rmin();
  const double dz = dim.dz();
  const double zoff = dim.hasAttr(_Unicode(z_offset)) ? dim.attr<double>(_Unicode(z_offset)) : 0.;

  double total = 0.;
  for (xml_coll_t c(x_det, _U(layer)); c; ++c) {
    xml_comp_t x_layer = c;
    double t = 0.;
    for (xml_coll_t l(x_layer, _U(slice)); l; ++l) {
      t += xml_comp_t(l).thickness();
    }
    total += x_layer.repeat() * t;
  }

  double rmax = 0.;
  if (horizontal) {
    rmax = rmin + total;
  } else {
    rmax = dim.rmax();
    if (std::fabs(total - 2. * dz) > 1e-6 * dd4hep::mm) {
      throw std::runtime_error("LorenzettiPlates_o1_v01: " + name +
                               ": summed slice thickness does not equal 2*dz");
    }
  }

  const dd4hep::Material vacuum = description.material("Vacuum");
  dd4hep::Tube envTube(rmin, rmax, dz);
  dd4hep::Volume envVol(name + "_envelope", envTube, vacuum);
  // region="..." on <detector>: the whole stack becomes one G4Region (production cuts), like
  // Lorenzetti DetectorConstruction_v1, which gives every volume its own region.
  envVol.setAttributes(description, x_det.regionStr(), x_det.limitsStr(), x_det.visStr());

  // vertical stacks start at the IP-facing face: -dz for z_offset >= 0, +dz otherwise
  const double sgn = (zoff < 0.) ? -1. : 1.;

  bool anySensitive = false;
  int n = 0;
  double pos = 0.;
  for (xml_coll_t c(x_det, _U(layer)); c; ++c) {
    xml_comp_t x_layer = c;
    for (int i = 0, repeat = x_layer.repeat(); i < repeat; ++i, ++n) {
      int im = 0;
      for (xml_coll_t l(x_layer, _U(slice)); l; ++l, ++im) {
        xml_comp_t x_slice = l;
        const double t = x_slice.thickness();
        const std::string sname = name + dd4hep::_toString(n, "_layer%d") + dd4hep::_toString(im, "_slice%d");
        const dd4hep::Material mat = description.material(x_slice.materialStr());
        dd4hep::Volume vol;
        dd4hep::PlacedVolume pv;
        if (horizontal) {
          const double r0 = rmin + pos;
          vol = dd4hep::Volume(sname, dd4hep::Tube(r0, (pos + t >= total) ? rmax : r0 + t, dz), mat);
          pv = envVol.placeVolume(vol);
        } else {
          vol = dd4hep::Volume(sname, dd4hep::Tube(rmin, rmax, t / 2.), mat);
          pv = envVol.placeVolume(vol, dd4hep::Position(0., 0., sgn * (-dz + pos + t / 2.)));
        }
        if (x_slice.isSensitive()) {
          vol.setSensitiveDetector(sens);
          anySensitive = true;
        }
        vol.setVisAttributes(description, x_slice.visStr());
        pv.addPhysVolID("layer", n).addPhysVolID("slice", im);
        pos += t;
      }
    }
  }
  if (anySensitive) {
    sens.setType("calorimeter");
  }

  dd4hep::Volume mother = description.pickMotherVolume(sdet);
  dd4hep::PlacedVolume envPV = mother.placeVolume(envVol, dd4hep::Position(0., 0., zoff));
  envPV.addPhysVolID("system", x_det.id());
  sdet.setPlacement(envPV);

  dd4hep::printout(dd4hep::INFO, "LorenzettiPlates", "%s: %s, %d layers, r=[%.2f, %.2f] mm, z=[%.2f, %.2f] mm",
                   name.c_str(), plates.c_str(), n, rmin / dd4hep::mm, rmax / dd4hep::mm, (zoff - dz) / dd4hep::mm,
                   (zoff + dz) / dd4hep::mm);
  return sdet;
}
} // namespace det

DECLARE_DETELEMENT(LorenzettiPlates_o1_v01, det::createLorenzettiPlates)
