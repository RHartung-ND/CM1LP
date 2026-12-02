#!/bin/bash

GRIDDIMENSION=16
DROP_MULT=100
PP_NODES=1

while [[ $# -gt 0 ]]; do
    case $1 in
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

mkdir "cm1lp_bp_${DROP_MULT}_${GRIDDIMENSION}_${PP_NODES}"
cd cm1lp_bp_${DROP_MULT}
sed "s/@DMULT_VAR/${DROP_MULT}/g" ../namelist.tmpl > namelist.input.a
sed "s/@PP_NODES/${PP_NODES}/g" ./namelist.input.a > namelist.input.b
sed "s/@GRIDDIMENSION/${GRIDDIMENSION}/g" ./namelist.input.b > namelist.input
rm namelist.input.a namelist.input.b

module load intelmpi
module load cuda
module load intel
module load netcdf

mpirun -n 16 $(pwd)/cm1.exe
