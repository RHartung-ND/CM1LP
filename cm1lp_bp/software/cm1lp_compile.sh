#!/bin/bash
mkdir builddir
cd builddir

git clone https://github.com/RHartung-ND/CM1LP.git

cd CM1LP
git checkout codex-branch
make -C src -j 8 FC=mpiifx USE_MPI=true USE_NETCDF=true

module load intelmpi
module load cuda
module load intel
module load netcdf

cp ./run/cm1.exe ./workflow/.

