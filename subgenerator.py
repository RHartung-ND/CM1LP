#!/bin/python3
import os, datetime, pathlib, sys, shutil, argparse, subprocess, re

now = datetime.datetime.now().strftime('%d.%m.%y-%H.%M.%S')

def submit_template(num_cores, log_path, results_path):
    # memory_req = num_cores * 16
    # if (memory_req > 64):
    #     memory_req = 64
    memory_req = 256 # needed because otherwise mellanox fails
    if num_cores < 16:
        num_cores = 16
    submit = f"""\
# submit_cm1.submit

executable              = /bin/bash
arguments               = {results_path}/cm1.run
transfer_executable     = false
getenv                  = true

# Resource requests
request_memory          = {memory_req} GB
request_cpus            = {num_cores}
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

    return submit

def run_template(num_cores, results_path):
    run = f"""\
#!/bin/bash

set -euo pipefail

cd "{results_path}"

chmod +x cm1.exe

module purge
module load intelmpi
module load intel
module load netcdf/4.9.2/intel/24.2

mpirun -n {num_cores} ./cm1.exe
"""
    return run

def update_namelist(results_path, items_to_update):
    namelist_path = pathlib.Path(results_path) / "namelist.input"
    content = namelist_path.read_text(encoding="utf-8")

    dmult = items_to_update[0]
    ppnodes = items_to_update[1]

    # update drop multiplier
    pattern = re.compile(
        r"^(\s*drop_mult\s*=\s*)([^,\r\n#]+)(.*)$",
        flags=re.MULTILINE,
    )

    new_content, count = pattern.subn(rf"\g<1>{dmult}\3", content, count=1)

    if count == 0:
        raise ValueError(f"Could not find 'drop_mult' in {namelist_path}")

# update parallel processing nodes
    pattern = re.compile(
        r"^(\s*ppnode\s*=\s*)([^,\r\n#]+)(.*)$",
        flags=re.MULTILINE,
    )
    new_content, count = pattern.subn(rf"\g<1>{ppnodes}\3", new_content, count=1)
    if count == 0:
        raise ValueError(f"Could not find 'ppnode' in {namelist_path}")

    namelist_path.write_text(new_content, encoding="utf-8")

def main():
    drop_mult = args.drop_mult
    for num_cores in [16, 32, 64, 128]:
        result_dir = f"results/{now}/{num_cores}c_{drop_mult}dm"
        log_dir    = f"logs/{now}/{num_cores}c_{drop_mult}dm"

        os.makedirs(result_dir, exist_ok=True)
        os.makedirs(log_dir, exist_ok=True)

        # File path
        a = pathlib.Path("run/cm1.exe")
        if not a.exists():
            print("CM1 executable does not exist. Please compile the code first.")
            sys.exit(1)

        a = pathlib.Path("run/namelist.input")
        if not a.exists():
            print("namelist.input does not exist. Please put it in the run folder.")
            sys.exit(1)

        shutil.copyfile("run/cm1.exe", f"{result_dir}/cm1.exe")
        shutil.copyfile("run/namelist.input", f"{result_dir}/namelist.input")

        os.getcwd()

        submit = submit_template(num_cores, log_dir, result_dir)
        run = run_template(num_cores, result_dir)
        update_namelist(result_dir, [drop_mult, num_cores])

        with open(f"{result_dir}/cm1lp.submit", 'w') as file:
            file.write(submit)

        with open(f"{result_dir}/cm1.run", 'w') as file:
            file.write(run)

        try:
            print("--"*8)
            print(f"About to submit a run with {num_cores} cores and a drop multiplier of {drop_mult}...")
            option = input("Would you like to continue? [y]/n: ").strip().lower()
            if option == "n":
                continue
            elif option not in ("y", ""):
                print(f"Unknown input: {option}")
                continue  # Prevents submitting on invalid input
        except Exception:
            print("Bad input. Please input either \"y\" or \"n\"")

        result = subprocess.run(
            ["condor_submit", f"{result_dir}/cm1lp.submit"],
            capture_output=True,
            text=True,
            check=True,
        )

        match = re.search(r"cluster (\d+)", result.stdout)
        if not match:
            raise RuntimeError(f"Could not find job number in output: {result.stdout!r}")

        job_number = match.group(1)

        print(f"Submitting a run with {num_cores} cores, job number {job_number}, and a drop multiplier of {drop_mult}...")

        print("--"*8)
        print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Condor submit generator.")
    parser.add_argument(
        "--drop_mult",
        type=float,
        default=1.0,
        help="Dropout multiplier (default: 1.0)",
    )
    args = parser.parse_args()
    main()
