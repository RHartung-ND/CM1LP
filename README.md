# CM1LP

CM1LP is the RichterLab version of **Cloud Model 1 (CM1)**. CM1 is a numerical
model for idealized studies of the atmosphere, used to simulate clouds and
storms. CM1LP adds Lagrangian particles: moving particles that stand for droplets
such as rain, cloud droplets or spray. The model is written in Fortran and runs
in parallel with MPI.

The original CM1 is available at <https://www2.mmm.ucar.edu/people/bryan/cm1/>.

This README covers the two scripts that build the model and submit runs to
HTCondor:

| File              | What it does                                                                 |
|-------------------|------------------------------------------------------------------------------|
| `runme.sh`        | Main entry point. Reads the run options, builds `bin/cm1.exe` if needed, makes a timestamped run directory and calls `subgenerator.py`. |
| `subgenerator.py` | Fills in the namelist template, writes the HTCondor files for each job and submits them with `condor_submit`. |

---

## Requirements

- A cluster with **environment modules** providing `intelmpi`, `intel`,
  `netcdf` and `cuda`
- The Intel MPI Fortran compiler wrapper **`mpiifx`**
- **HTCondor**, with `condor_submit` on your `PATH`
- **Python 3**, standard library only

## Expected directory layout

Run `runme.sh` from the top-level CM1LP directory. It expects:

```
CM1LP/
├── runme.sh
├── subgenerator.py
├── namelist.tmpl      # namelist template with @placeholders (see below)
├── src/               # CM1LP Fortran source and Makefile
└── bin/               # build output: cm1.exe and onefile.F
```

`runme.sh` finds `subgenerator.py` next to itself, so you can call it by path
from somewhere else. But `namelist.tmpl`, `src/`, `bin/` and `run/` are always
looked up in the **current directory**.

---

## Quick start

```bash
# Show all options
./runme.sh --help

# 256 x 256 x 256 grid, drop multiplier 50, run to t = 3600 s,
# one job each at 16, 32, 64 and 128 MPI ranks
./runme.sh -g 256 -d 50 -t 3600.0 -n 16,32,64,128

# 256 x 256 x 64 grid, submit without the confirmation prompts
./runme.sh -g 256 --nz 64 -y
```

With no arguments, `runme.sh` prints the help and exits.

## Options

| Option                     | Description                                                   | Default |
|----------------------------|---------------------------------------------------------------|---------|
| `-t`, `--time_max VALUE`   | Maximum simulation time (`timax`)                             | `200.0` |
| `-g`, `--grid_dimension N` | Sets `nx`, `ny` and `nz` together                             | `128`   |
| `--nx N`                   | Grid size in x; overrides `-g`                                | from `-g` |
| `--ny N`                   | Grid size in y; overrides `-g`                                | from `-g` |
| `--nz N`                   | Grid size in z; overrides `-g`                                | from `-g` |
| `-p`, `--ppnodes N`        | Post-processing nodes                                         | `1`     |
| `-d`, `--dropmult VALUE`   | Droplet multiplier                                            | `100`   |
| `-n`, `--cores LIST`       | MPI ranks per job. A comma-separated list (`16,32,64`) submits one job per value. | `32` |
| `-y`, `--yes`              | Submit every job without asking for confirmation              | off     |
| `-h`, `--help`             | Show the help message and exit                                |         |

`--nx`, `--ny` and `--nz` take priority over `-g` in whatever order you give
them. `-t` and `-d` must be numbers. The grid sizes, `-p` and each value in `-n`
must be positive integers. `subgenerator.py` checks these and stops with an
error if one is wrong.

---

## What `runme.sh` does

1. **Parses the options** and fills in `nx`/`ny`/`nz` from `-g` where they
   weren't set on their own.
2. **Loads the modules** (`module purge`, then `intelmpi`, `cuda`, `intel`,
   `netcdf`).
3. **Builds CM1LP only if `bin/cm1.exe` doesn't exist.** It runs
   `make clean` and then `make -j 8 FC=mpiifx USE_MPI=true USE_NETCDF=true` in
   `src/`.
4. **Creates `run/YYYY-MM-DD_HH-MM-SS/`**, named after the time the script
   started. It copies `bin/cm1.exe`, `bin/onefile.F` and `namelist.tmpl` into
   that directory and moves into it.
5. **Writes `params.txt`** with the start time, the exact command, the host and
   every parameter value, including any you left at their defaults.
6. **Calls `subgenerator.py`**, which creates and submits one HTCondor job per
   core count (see below).
7. **Removes the temporary copies** of `cm1.exe`, `onefile.F` and
   `namelist.tmpl` from the run directory. Each job keeps its own copy of
   `cm1.exe`.

> **Rebuilding:** an existing `bin/cm1.exe` is reused as is, even if you have
> changed the source. To force a rebuild, delete it first:
> `rm bin/cm1.exe && ./runme.sh ...`

## What `subgenerator.py` does

1. Checks that `cm1.exe` and `namelist.tmpl` are in the current directory.
2. Fills in the namelist template once (see
   [Namelist template](#namelist-template)).
3. For each core count in `--cores`:
   - Asks for confirmation (`[y]/n`; just pressing Enter means yes), unless
     `--yes` was given. If there's no terminal to answer from, the job is
     skipped.
   - Creates `<N>_cores/results/` and `<N>_cores/logs/`.
   - Writes into `results/`: a copy of `cm1.exe`, the filled-in
     `namelist.input`, the job script `cm1.run` and the HTCondor submit file
     `cm1lp.submit`.
   - Runs `condor_submit` and prints the cluster (job) number. If submission
     fails, it prints the error, leaves the files in place and continues with
     the next core count.

## Output layout

After `./runme.sh -n 16,32 ...`:

```
run/
└── 2026-12-10_17-58-20/
    ├── params.txt                       # parameters for this whole batch
    ├── 16_cores/
    │   ├── results/
    │   │   ├── cm1.exe
    │   │   ├── namelist.input
    │   │   ├── cm1.run                  # job script HTCondor executes
    │   │   ├── cm1lp.submit             # HTCondor submit description
    │   │   └── ...                      # CM1 output, copied back when the job ends
    │   └── logs/
    │       ├── cm1lp.<cluster>.0.out    # stdout
    │       ├── cm1lp.<cluster>.0.err    # stderr
    │       └── cm1lp.<cluster>.log      # HTCondor event log
    └── 32_cores/
        └── ...
```

---

## Namelist template

`namelist.tmpl` is a normal CM1 `namelist.input` with placeholders where the
run parameters go. `subgenerator.py` replaces these placeholders:

| Placeholder  | Replaced with      |
|--------------|--------------------|
| `@timax`     | `--time_max`       |
| `@nx`        | `--nx`             |
| `@ny`        | `--ny`             |
| `@nz`        | `--nz`             |
| `@ppnode`    | `--ppnodes`        |
| `@drop_mult` | `--drop_mult`      |

If one of these placeholders isn't in the template, the script prints a
warning. If any upper-case `@PLACEHOLDER` is still left after the replacements,
it stops.

Numbers go into the namelist exactly as you typed them, so `-t 3600.0` gives
`3600.0`, not `3600`.

## HTCondor jobs

Each job's submit file:

- runs `cm1.run` with `/bin/bash`. The script `cd`s into the results
  directory, loads the `intelmpi`, `intel` and `netcdf` modules and runs
  `mpirun -n <N> ./cm1.exe`
- requests **`max(N, 16)` CPUs**, **256 GB of memory** (needed to avoid
  Mellanox interconnect failures) and 1 GB of disk
- uses `getenv = true`, so the job sees the environment you submitted from
- transfers the `results/` directory to the execute node and back when the job
  exits or is evicted (`ON_EXIT_OR_EVICT`)

To change the CPU floor, memory request or modules, edit `MIN_CPUS`,
`MEMORY_GB` and `MODULES` at the top of `subgenerator.py`.

Check on jobs with the usual HTCondor commands:

```bash
condor_q                       # your queued and running jobs
condor_q -better-analyze <id>  # why a job isn't starting
condor_rm <id>                 # cancel a job
tail -f run/<timestamp>/<N>_cores/logs/cm1lp.<id>.0.out
```

## Running `subgenerator.py` by itself

`runme.sh` is the normal way in. You can also call `subgenerator.py` directly,
for example to resubmit with different core counts without rebuilding. Run it
from a directory that holds **`cm1.exe` and `namelist.tmpl`**:

```bash
mkdir -p run/manual && cd run/manual
cp ../../bin/cm1.exe ../../namelist.tmpl .
python3 ../../subgenerator.py --nx 256 --ny 256 --nz 64 \
    --time_max 3600.0 --drop_mult 50 --cores 32 64
```

Its options match `runme.sh`, with long names only: `--time_max`, `--nx`,
`--ny`, `--nz`, `--ppnodes`, `--drop_mult`, `--cores` (space-separated),
`--yes`. When you call it directly it doesn't write `params.txt`.
`python3 subgenerator.py --help` lists the options.