#!/bin/bash
mkdir builddir
cd builddir

git clone https://github.com/RHartung-ND/CM1LP.git
git clone https://github.com/Unidata/netcdf-fortran/

cd netcdf-fortran
git checkout v4.6.4
#FC=mpiifx CC=mpiicx cmake -B build -DCMAKE_INSTALL_PREFIX="$CONDA_PREFIX" -DCMAKE_PREFIX_PATH="$CONDA_PREFIX" -DENABLE_TESTS=OFF
FC="mpiifx -fno-lto -I${CONDA_PREFIX}/include/mpi -L${CONDA_PREFIX}/x86_64-conda-linux-gnu/sysroot/usr/lib64/ -L${CONDA_PREFIX}/lib/ -Wl,-rpath-link,${CONDA_PREFIX}/lib -Wl,-rpath,${CONDA_PREFIX}/lib --sysroot=${CONDA_PREFIX}/x86_64-conda-linux-gnu/sysroot -Wl,-rpath-link,${CONDA_PREFIX}/x86_64-conda-linux-gnu/sysroot64/lib64 -Wl,-rpath,${CONDA_PREFIX}/x86_64-conda-linux-gnu/sysroot/lib64 -Wl,-rpath-link,${CONDA_PREFIX}/x86_64-conda-linux-gnu/sysroot64/lib -Wl,-rpath,${CONDA_PREFIX}/x86_64-conda-linux-gnu/sysroot/lib" CC=mpiicx cmake -B build -DCMAKE_INSTALL_PREFIX="$CONDA_PREFIX" -DCMAKE_PREFIX_PATH="$CONDA_PREFIX" -DENABLE_TESTS=OFF

make -C build
make -C build install
cd ..

cd CM1LP
git checkout codex-branch
make -C src -j 8 FC=mpiifx USE_MPI=true USE_NETCDF=true

# module load intelmpi
# module load cuda
# module load intel
# module load netcdf

#cp ./run/cm1.exe $CONDA_PREFIX/bin/.
cp ./run/cm1.exe ./workflow/.
