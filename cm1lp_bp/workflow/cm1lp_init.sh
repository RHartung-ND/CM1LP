#!/bin/bash

GRIDDIMENSION=16
DROP_MULT=100
PP_NODES=1
T_IMAX=10.0

while [[ $# -gt 0 ]]; do
    case $1 in
        -t|--time_max)
            T_IMAX="$2"
            shift
            shift
            ;;
        -g|--grid_dimension)
            GRIDDIMENSION="$2"
            shift
            shift
            ;;
        -p|--ppnodes)
            PP_NODES="$2"
            shift
            shift
            ;;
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

dirname="cm1lp_bp_${DROP_MULT}_${GRIDDIMENSION}_${PP_NODES}_${T_IMAX}"

mkdir "${dirname}"
cd "${dirname}"
cp ../cm1.exe .
sed "s/@DMULT_VAR/${DROP_MULT}/g" ../namelist.tmpl > namelist.input.a
sed "s/@PP_NODES/${PP_NODES}/g" ./namelist.input.a > namelist.input.b
sed "s/@T_IMAX/${T_IMAX}/g" ./namelist.input.b > namelist.input.c
sed "s/@GRIDDIMENSION/${GRIDDIMENSION}/g" ./namelist.input.c > namelist.input
rm namelist.input.a namelist.input.b namelist.input.c

module load intelmpi
module load cuda
module load intel
module load netcdf

mpirun -n 32 $(CONDA_PREFIX)/bin/cm1.exe
