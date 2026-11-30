#!/bin/bash

DROP_MULT=100

while [[ $# -gt 0 ]]; do
    case $1 in
        -d|--dropmult)
            DROP_MULT="$2"
            shift
            shift
            ;;
        -*|--**)
            echo "Invalid option"
            exit 255
            ;;
    esac
done

mkdir "cm1lp_bp_${DROP_MULT}"
cd cm1lp_bp_${DROP_MULT}
sed 's/@DMULT_VAR/${DROP_MULT}/g' ../namelist.tmpl > namelist.input

module load intelmpi
module load cuda
module load intel
module load netcdf

mpirun -n 16 $(pwd)/cm1.exe
