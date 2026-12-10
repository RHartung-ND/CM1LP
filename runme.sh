#!/bin/bash
set -euo pipefail

GRIDDIMENSION=128   # default for nx, ny and nz
NX=""
NY=""
NZ=""
DROP_MULT=100
PP_NODES=1
TIMAX=200.0
CORES=32
ASSUME_YES=false

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Build CM1 (if bin/cm1.exe doesn't exist yet) and submit it to HTCondor.
Each job gets its own directory
  run/YYYY-MM-DD_HH-MM-SS/<cores>c
holding cm1.exe, namelist.input (filled in from namelist.tmpl in the
directory you run this from), params.txt and the HTCondor files.
HTCondor logs go to run/YYYY-MM-DD_HH-MM-SS/logs/<cores>c.

Options:
  -t, --time_max VALUE        Max simulation time, fills @TIMAX         (default: ${TIMAX})
  -g, --grid_dimension VALUE  Sets nx, ny and nz together              (default: ${GRIDDIMENSION})
      --nx VALUE              Grid x size, fills @NX (overrides -g)
      --ny VALUE              Grid y size, fills @NY (overrides -g)
      --nz VALUE              Grid z size, fills @NZ (overrides -g)
  -p, --ppnodes VALUE         Post-processing nodes, fills @PP_NODES    (default: ${PP_NODES})
  -d, --dropmult VALUE        Droplet multiplier, fills @DMULT_VAR      (default: ${DROP_MULT})
  -n, --cores LIST            MPI ranks per job; a comma-separated list
                              submits one job per value                 (default: ${CORES})
  -y, --yes                   Submit without asking for confirmation
  -h, --help                  Show this help message and exit

Examples:
  $(basename "$0") -g 256 -d 50 -t 3600.0 -n 16,32,64,128
  $(basename "$0") -g 256 --nz 64          # 256 x 256 x 64 grid
EOF
}

if [ $# -eq 0 ]; then
    echo "No args were given..."
    usage
    exit 0
fi

# Save the exact command line before the argument loop shifts it away
CMDLINE="$0 $*"

while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            usage
            exit 0
            ;;
        -t|--time_max)
            TIMAX="$2"
            shift 2
            ;;
        -g|--grid_dimension)
            GRIDDIMENSION="$2"
            shift 2
            ;;
        --nx)
            NX="$2"
            shift 2
            ;;
        --ny)
            NY="$2"
            shift 2
            ;;
        --nz)
            NZ="$2"
            shift 2
            ;;
        -p|--ppnodes)
            PP_NODES="$2"
            shift 2
            ;;
        -d|--dropmult)
            DROP_MULT="$2"
            shift 2
            ;;
        -n|--cores)
            CORES="$2"
            shift 2
            ;;
        -y|--yes)
            ASSUME_YES=true
            shift
            ;;
        -*)
            echo "Invalid option: $1" >&2
            usage >&2
            exit 255
            ;;
        *)
            echo "Unexpected argument: $1" >&2
            usage >&2
            exit 255
            ;;
    esac
done

# --nx/--ny/--nz win over -g, whatever order they were given in
NX="${NX:-$GRIDDIMENSION}"
NY="${NY:-$GRIDDIMENSION}"
NZ="${NZ:-$GRIDDIMENSION}"

module purge
module load intelmpi
module load cuda
module load intel
module load netcdf

# build the executable
if ! [ -f "bin/cm1.exe" ]; then
    mkdir -p bin
    make -C ./src clean
    make -C ./src -j 8 FC=mpiifx USE_MPI=true USE_NETCDF=true
fi

# generate the HTCondor files and submit one job per core count
SUBMIT_ARGS=(
    --time_max "${TIMAX}"
    --nx "${NX}"
    --ny "${NY}"
    --nz "${NZ}"
    --ppnodes "${PP_NODES}"
    --drop_mult "${DROP_MULT}"
    --cmdline "${CMDLINE}"
    --cores ${CORES//,/ }
)
if [ "${ASSUME_YES}" = true ]; then
    SUBMIT_ARGS+=(--yes)
fi

START_DIR="$PWD"
TIMESTAMP="$(date +%Y-%m-%d_%H-%M-%S)"
dirname="${TIMESTAMP}"

mkdir -p run
mkdir "run/${dirname}"

cp bin/cm1.exe "run/${dirname}"
cp bin/onefile.F "run/${dirname}"
cp namelist.tmpl "run/${dirname}"
cd "run/${dirname}"

cat > params.txt <<EOF
Run started:      $(date '+%Y-%m-%d %H:%M:%S %Z')
Command:          ${CMDLINE}
Host:             $(hostname)

TIMAX:             ${TIMAX}
GRIDDIMENSION (x): ${NX}
GRIDDIMENSION (y): ${NY}
GRIDDIMENSION (z): ${NZ}
PP_NODES:          ${PP_NODES}
DROP_MULT:         ${DROP_MULT}
CORES:             ${CORES}
EOF

python3 "${SCRIPT_DIR}/subgenerator.py" "${SUBMIT_ARGS[@]}"

rm -f cm1.exe onefile.F namelist.tmpl