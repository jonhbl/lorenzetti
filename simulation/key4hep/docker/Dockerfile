# =====================================================================================================================
# Lorenzetti (python_refactory) + key4hep simulation (DD4hep/ddsim + k4geo): ATLAS_o1_v02, ATLAS_o2_v01, IDEA_o2_v01.
#
# Build (from the repository root, so the Lorenzetti sources in this checkout are used):
#   docker build -f simulation/key4hep/docker/Dockerfile -t lzt-key4hep .
# Run (see simulation/key4hep/README.md; inputs are a Lorenzetti EVT.root or a HepMC3 file):
#   docker run --rm -it -v $PWD/work:/work lzt-key4hep
#
# Base: the Lorenzetti image (Ubuntu, ROOT, Geant4 11.2.2, DD4hep v01-33, HepMC, Pythia8), pinned to the digest used
# for the reference runs. On top: k4geo (commit of the reference runs) + the LorenzettiPlates driver, this Lorenzetti
# checkout, and the two DDG4 plugins of simulation/key4hep/plugins. The base DD4hep is rebuilt with its HepMC3 reader
# (DDG4HepMC3, against an install of the base image's own HepMC3 sources), so ddsim reads HepMC3 directly. No EDM4hep: ddsim
# writes DD4hep-native ROOT files.
# =====================================================================================================================
FROM --platform=linux/amd64 lorenzetti/lorenzetti@sha256:75bd3a700efc9411af5e4467ae0af217edba3a37e7e3afeb307dba0e2ed3e14c

ARG K4GEO_COMMIT=b46bd44cde0a5fa95df52469b2c6149d48566403
ARG JOBS=4
SHELL ["/bin/bash", "-c"]

# python packages of the new Lorenzetti CLI (typer, Parquet) and of the comparison scripts (uproot)
RUN pip install --no-cache-dir typer pyarrow pydantic fastparquet typing_extensions uproot awkward

# HepMC3 reader for ddsim. The base DD4hep was built with DD4HEP_USE_HEPMC3=OFF, and the base HepMC3 (/opt/hepmc,
# 3.03.00) is only a build tree without a usable CMake package. Install the core HepMC3 library from those same
# sources into /opt/hepmc3, then reconfigure DD4hep with it: this adds only the DDG4HepMC3 plugin.
RUN cmake -S /opt/hepmc -B /tmp/hepmc3-build -DCMAKE_INSTALL_PREFIX=/opt/hepmc3 -DHEPMC3_ENABLE_ROOTIO=OFF \
          -DHEPMC3_ENABLE_PYTHON=OFF -DHEPMC3_ENABLE_PROTOBUFIO=OFF -DHEPMC3_ENABLE_SEARCH=OFF \
          -DHEPMC3_BUILD_EXAMPLES=OFF -DHEPMC3_ENABLE_TEST=OFF \
 && make -C /tmp/hepmc3-build -j${JOBS} install && rm -rf /tmp/hepmc3-build \
 && cd /opt/DD4hep/build \
 && cmake . -DDD4HEP_USE_HEPMC3=ON -DHepMC3_DIR=/opt/hepmc3/share/HepMC3/cmake \
 && make -j${JOBS} install

# k4geo: same commit as the reference runs, + LorenzettiPlates_o1_v01 (ATLAS_o1_v02), built without EDM4hep
COPY geometry/xml/ATLAS/drivers/LorenzettiPlates_o1_v01_geo.cpp /tmp/LorenzettiPlates_o1_v01_geo.cpp
COPY simulation/key4hep/docker/k4geo_no_edm4hep.patch /tmp/k4geo_no_edm4hep.patch
RUN source /opt/DD4hep/bin/thisdd4hep.sh \
 && git clone https://github.com/key4hep/k4geo.git /opt/k4geo && cd /opt/k4geo && git checkout ${K4GEO_COMMIT} \
 && git apply /tmp/k4geo_no_edm4hep.patch \
 && cp /tmp/LorenzettiPlates_o1_v01_geo.cpp detector/calorimeter/ \
 && mkdir build && cd build \
 && cmake .. -DCMAKE_INSTALL_PREFIX=/opt/k4geo/install -DCMAKE_CXX_STANDARD=20 -DK4GEO_USE_LCIO=OFF \
          -DBUILD_TESTING=OFF -DINSTALL_COMPACT_FILES=OFF -DCMAKE_BUILD_TYPE=RelWithDebInfo \
 && make -j${JOBS} install && cd .. && rm -rf build

# Lorenzetti: this checkout (at most -j4: more jobs ran out of memory on 8 GB and left empty object files)
COPY . /opt/lorenzetti
RUN cd /opt/lorenzetti && rm -rf build && mkdir build && cd build \
 && cmake .. > cmake.log && make -j${JOBS} \
 && test -z "$(find . -name '*.o' -size 0)" \
 && cp ../kernel/GaugiKernel/cmake/lzt_setup.sh .

# DDG4 plugins: Lorenzetti hit making inside ddsim (ATLAS), IDEA sensitive-detector actions (IDEA)
RUN source /opt/DD4hep/bin/thisdd4hep.sh && P=/opt/lorenzetti/simulation/key4hep/plugins \
 && mkdir -p $P/lzt_sequence/build && cd $P/lzt_sequence/build && cmake .. -DLZT_BUILD=/opt/lorenzetti/build && make -j${JOBS} \
 && mkdir -p $P/idea_sd/build && cd $P/idea_sd/build \
 && cmake .. -DK4GEO_SRC=/opt/k4geo -DK4GEO_INSTALL=/opt/k4geo/install -DCMAKE_INSTALL_PREFIX=$P/idea_sd/install \
 && make -j${JOBS} install

ENV LORENZETTI_DIR=/opt/lorenzetti \
    LZT_BUILD=/opt/lorenzetti/build \
    K4GEO=/opt/k4geo/install \
    K4GEO_SRC=/opt/k4geo \
    K4GEO_LIB=/opt/k4geo/install/lib \
    OUTPUT_DD4HEP=1 \
    PATH=/opt/lorenzetti/simulation/key4hep/atlas_scripts:/opt/lorenzetti/simulation/key4hep/idea_scripts:/opt/lorenzetti/generator/utils:$PATH

# every shell: DD4hep + Lorenzetti environments, k4geo libraries on the library path
RUN printf '%s\n' 'source /opt/DD4hep/bin/thisdd4hep.sh >/dev/null 2>&1' \
      '_d=$PWD; source /opt/lorenzetti/build/lzt_setup.sh >/dev/null 2>&1; cd "$_d"' \
      'export LD_LIBRARY_PATH=/opt/k4geo/install/lib:/opt/lorenzetti/simulation/key4hep/plugins/lzt_sequence/build:$LD_LIBRARY_PATH:/opt/hepmc3/lib' \
    >> /etc/bash.bashrc
WORKDIR /work
CMD ["/bin/bash"]
