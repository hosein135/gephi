# ISCAS'85 circuit explorer

A local page over the public [ISCAS'85](https://www.pld.ttu.ee/~maksim/benchmarks/iscas85/bench/) combinational benchmarks, plus the same graphs in [Gephi](https://gephi.org). The layout follows `../neo4j`: a Nix flake pinned with tack, a database built from a published dataset, and a page that draws the graph.

Gephi is **`pkgs.gephi`** from NixOS 25.05 (Gephi 0.10.1). There is no Postgres and no Neo4j service. The database is SQLite. Each circuit is also written as GEXF, which Gephi opens directly.

The eleven netlists are the gate-level suite released by Franc Brglez and Hideo Fujiwara at ISCAS 1985 and reused ever since for test, synthesis, and physical design. The files in `database/iscas85/` were retrieved from the copy in [SiddharthaG09/gridlock](https://github.com/SiddharthaG09/gridlock/tree/master/benchmarks), which matches the TalTech mirror of those netlists. What each circuit implements follows Hansen, Yalcin, and Hayes and the [USC SPORT-lab listing](https://sportlab.usc.edu/~msabrishami/benchmarks.html):

| Circuit | What it is |
| --- | --- |
| c17 | 6-NAND smoke test |
| c432 | 27-channel interrupt controller |
| c499 | 32-bit single-error-correcting circuit |
| c880 | 8-bit ALU |
| c1355 | 32-bit single-error-correcting circuit |
| c1908 | 16-bit error detector and corrector |
| c2670 | 12-bit ALU and controller |
| c3540 | 8-bit ALU |
| c5315 | 9-bit ALU |
| c6288 | 16×16 combinational multiplier |
| c7552 | 32-bit adder and magnitude comparator |

## Requirements

Linux, macOS, or WSL. `./run.sh` installs Nix 2.28.5 when `nix` is missing, and reuses a Nix that is already installed. The first build of `pkgs.gephi` compiles Gephi and its Maven dependencies, so it needs several gigabytes free and a while on a cold cache.

Gephi is a desktop program. It starts when `DISPLAY` or `WAYLAND_DISPLAY` is set. Without a graphical session the GEXF files are still written and the page still runs.

## Quick start

```bash
cd /path/to/gephi
bash run.sh
```

Open **http://127.0.0.1:3020/**. The left table is the eleven circuits. The drawing is the selected netlist, inputs on the left and gates ranked by logic level. **Open in Gephi** loads that circuit's `.gexf`. **Open catalog** loads the eleven circuits grouped by the block they implement.

```bash
bash run.sh --prep-only      # Nix env, SQLite, and GEXF only
bash run.sh --gephi c880     # open the 8-bit ALU in Gephi
bash run.sh --force-setup    # refresh the cached Nix env
```

## Manual Nix shell

```bash
nix develop devops --accept-flake-config
gephi-ic-load
gephi database/gexf/c17.gexf
gephi-ic-serve
```

Do not use the operating system's `python`. Use `gephi-ic-load` and `gephi-ic-serve` from the Nix shell.
