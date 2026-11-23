#!/bin/bash

git clone github.com/RHartung-ND/CM1LP 

module load intelmpi
module load cuda
module load intel
module load netcdf
make -C ./CM1LP/src -j 8 FC=ifort USE_MPI=true USE_NETCDF=true
cp ./CM1LP/run/cm1.exe .

mpirun -n 16 $(pwd)/cm1.exe
