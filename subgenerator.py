#!/usr/bin/env python3
"""Generate and submit HTCondor jobs for CM1.

Normally called by runme.sh, which parses the run parameters and builds
bin/cm1.exe. Run it from the top-level CM1 directory (the one holding bin/,
run/ and namelist.tmpl).
"""
import argparse
import datetime
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys

EXE_PATH = pathlib.Path("cm1.exe")
TEMPLATE_PATH = pathlib.Path("namelist.tmpl")

# Must match the modules cm1.exe was built with (see runme.sh)
MODULES = ["intelmpi", "intel", "netcdf"]

MIN_CPUS = 16
MEMORY_GB = 256  # needed because otherwise mellanox fails


def submit_template(num_cores, log_path, results_path):
    request_cpus = max(num_cores, MIN_CPUS)
    return f"""\
# cm1lp.submit

executable              = /bin/bash
arguments               = {results_path}/cm1.run
transfer_executable     = false
getenv                  = true

# Resource requests
request_memory          = {MEMORY_GB} GB
request_cpus            = {request_cpus}
request_disk            = 1 GB

# Logging and output
output                  = {log_path}/cm1lp.$(Cluster).$(Process).out
error                   = {log_path}/cm1lp.$(Cluster).$(Process).err
log                     = {log_path}/cm1lp.$(Cluster).log

# File transfer settings
should_transfer_files   = YES
when_to_transfer_output = ON_EXIT_OR_EVICT
preserve_relative_paths = True
transfer_input_files    = {results_path}
transfer_output_files   = {results_path}

queue
"""


def run_template(num_cores, results_path):
    module_lines = "\n".join(f"module load {m}" for m in MODULES)
    return f"""\
#!/bin/bash

set -euo pipefail

cd "{results_path}"

chmod +x cm1.exe

module purge
{module_lines}

mpirun -n {num_cores} ./cm1.exe
"""


def params_text(args, num_cores):
    started = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    return f"""\
Run started:      {started}
Command:          {args.cmdline}
Host:             {socket.gethostname()}

CORES:            {num_cores}
TIMAX:            {args.time_max}
GRIDDIMENSION:    {args.grid_dimension}
PP_NODES:         {args.ppnodes}
DROP_MULT:        {args.drop_mult}
"""


def render_namelist(template_text, values):
    """Replace each @PLACEHOLDER in the template."""
    content = template_text
    for placeholder, value in values.items():
        if placeholder not in content:
            print(f"Warning: {placeholder} not found in {TEMPLATE_PATH}", file=sys.stderr)
        content = content.replace(placeholder, value)
    return content


def confirm(num_cores, drop_mult):
    print("--" * 8)
    print(f"About to submit a run with {num_cores} cores and a drop multiplier of {drop_mult}...")
    while True:
        try:
            option = input("Would you like to continue? [y]/n: ").strip().lower()
        except EOFError:
            print("\nNo input available; skipping this run.")
            return False
        if option in ("y", ""):
            return True
        if option == "n":
            return False
        print('Please enter "y" or "n".')


def submit(submit_path):
    result = subprocess.run(
        ["condor_submit", str(submit_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"condor_submit failed:\n{result.stderr.strip()}", file=sys.stderr)
        return None
    match = re.search(r"cluster (\d+)", result.stdout)
    if not match:
        print(f"Could not find job number in output: {result.stdout!r}", file=sys.stderr)
        return None
    return match.group(1)


def main(args):
    if not EXE_PATH.is_file():
        sys.exit(f"{EXE_PATH} does not exist. Please compile the code first (runme.sh does this).")
    if not TEMPLATE_PATH.is_file():
        sys.exit(f"{TEMPLATE_PATH} does not exist. Run this from the directory that holds it.")

    namelist = render_namelist(
        TEMPLATE_PATH.read_text(encoding="utf-8"),
        {
            "@drop_mult": args.drop_mult,
            "@ppnode": args.ppnodes,
            "@timax": args.time_max,
            "@nx": args.nx,
            "@ny": args.ny,
            "@nz": args.nz,
        },
    )
    leftover = sorted(set(re.findall(r"@[A-Z_]+", namelist)))
    if leftover:
        sys.exit(f"{TEMPLATE_PATH} still has unfilled placeholders: {', '.join(leftover)}")

    for num_cores in args.cores:
        if not args.yes and not confirm(num_cores, args.drop_mult):
            print("Skipped.\n")
            continue

        result_dir = pathlib.Path(f"{num_cores}_cores/results")
        log_dir = pathlib.Path(f"{num_cores}_cores/logs")
        os.makedirs(result_dir, exist_ok=True)
        os.makedirs(log_dir, exist_ok=True)

        shutil.copy2(EXE_PATH, result_dir / "cm1.exe")
        (result_dir / "namelist.input").write_text(namelist, encoding="utf-8")
        (result_dir / "cm1.run").write_text(run_template(num_cores, result_dir), encoding="utf-8")
        submit_path = result_dir / "cm1lp.submit"
        submit_path.write_text(submit_template(num_cores, log_dir, result_dir), encoding="utf-8")

        job_number = submit(submit_path)
        if job_number is None:
            print(f"Run with {num_cores} cores was NOT submitted; files are in {result_dir}\n")
            continue

        print(
            f"Submitted a run with {num_cores} cores, job number {job_number}, "
            f"and a drop multiplier of {args.drop_mult} -> {result_dir}"
        )
        print("--" * 8)
        print()


def number(value):
    try:
        float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {value!r}")
    return value  # kept as text so it goes into the namelist exactly as typed


def positive_int(value):
    try:
        n = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not an integer: {value!r}")
    if n <= 0:
        raise argparse.ArgumentTypeError(f"must be positive: {value!r}")
    return n


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate and submit HTCondor jobs for CM1.")
    parser.add_argument("--time_max", type=number, default="200.0",
                        help="Max simulation time, fills @TIMAX (default: 200.0)")
    parser.add_argument("--nx", type=positive_int, default=128,
                        help="Grid x size, fills @NX (default: 128)")
    parser.add_argument("--ny", type=positive_int, default=128,
                        help="Grid y size, fills @NY (default: 128)")
    parser.add_argument("--nz", type=positive_int, default=128,
                        help="Grid z size, fills @NZ (default: 128)")
    parser.add_argument("--ppnodes", type=positive_int, default=1,
                        help="Post-processing nodes, fills @PP_NODES (default: 1)")
    parser.add_argument("--drop_mult", type=number, default="100",
                        help="Droplet multiplier, fills @DMULT_VAR (default: 100)")
    parser.add_argument("--cores", type=positive_int, nargs="+", default=[32],
                        help="MPI ranks per job; one job is submitted per value (default: 32)")
    parser.add_argument("--yes", action="store_true",
                        help="Submit without asking for confirmation")
    parser.add_argument("--cmdline", default=" ".join(sys.argv),
                        help="Command line recorded in params.txt (runme.sh passes its own)")
    args = parser.parse_args()
    for name in ("nx", "ny", "nz", "ppnodes"):
        setattr(args, name, str(getattr(args, name)))
    main(args)