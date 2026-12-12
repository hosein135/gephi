# ISCAS'85 circuit explorer

A local page over the public [ISCAS'85](https://www.pld.ttu.ee/~maksim/benchmarks/iscas85/bench/) combinational benchmarks. The layout follows `../neo4j`: a Nix flake pinned with tack, a database built from a published dataset, and a page that draws the graph.

There is no Postgres, no Neo4j service, and no desktop application. The database is SQLite. Each circuit is written as GEXF and opened in [Gephi Lite](https://github.com/gephi/gephi-lite) 1.1.2, the browser version of Gephi. Nix supplies Python, Node.js, and git. `npm install` at the repo root downloads this project's Node packages, including Gephi Lite's. The first `./run.sh` clones Gephi Lite into `gephi-lite/` and builds it from those packages.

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

Linux, macOS, or WSL. `./run.sh` installs Nix 2.28.5 when `nix` is missing, and reuses a Nix that is already installed. The Nix shell provides Python 3, Node.js 24, and git. Node packages are installed with npm from this project's `package.json`.

## Quick start

```bash
cd /path/to/gephi
bash run.sh
```

Open **http://127.0.0.1:3020/**. The left table is the eleven circuits. The right pane is Gephi Lite, opened on the selected netlist. **Show catalog** opens the eleven circuits grouped by the block they implement.

```bash
bash run.sh --prep-only      # Nix env, SQLite, and GEXF only
bash run.sh --force-setup    # refresh the cached Nix env
```

## Manual Nix shell

```bash
nix develop devops --accept-flake-config
gephi-ic-load
gephi-ic-serve
```

Do not use the operating system's `python`. Use `gephi-ic-load` and `gephi-ic-serve` from the Nix shell.
