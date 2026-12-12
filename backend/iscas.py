"""ISCAS'85 combinational benchmarks as a SQLite netlist and Gephi GEXF files.

The .bench files are the public ISCAS'85 suite (Brglez and Fujiwara, 1985),
retrieved from the copy vendored by https://github.com/SiddharthaG09/gridlock
(upstream mirror: https://www.pld.ttu.ee/~maksim/benchmarks/iscas85/bench/).
Functional names follow the Hansen, Yalcin, and Hayes study and the USC
SPORT-lab listing of the same netlists.
"""

from __future__ import annotations

import os
import re
import sqlite3
import xml.sax.saxutils as xml
from pathlib import Path

ROOT = Path(os.environ.get("GEPHI_IC_ROOT", Path(__file__).resolve().parents[1]))
BENCH_DIR = ROOT / "database" / "iscas85"
DB_PATH = Path(os.environ.get("GEPHI_IC_DB", ROOT / "database" / "iscas85.sqlite"))
GEXF_DIR = Path(os.environ.get("GEPHI_IC_GEXF", ROOT / "database" / "gexf"))

SOURCE = "https://github.com/SiddharthaG09/gridlock/tree/master/benchmarks"

# Order is the usual small-to-large listing of the eleven ISCAS'85 circuits.
CATALOG = [
    ("c17", "Example", "6-NAND smoke test"),
    ("c432", "Control", "27-channel interrupt controller"),
    ("c499", "Coding", "32-bit single-error-correcting circuit"),
    ("c880", "Arithmetic", "8-bit ALU"),
    ("c1355", "Coding", "32-bit single-error-correcting circuit"),
    ("c1908", "Coding", "16-bit error detector and corrector"),
    ("c2670", "Arithmetic", "12-bit ALU and controller"),
    ("c3540", "Arithmetic", "8-bit ALU"),
    ("c5315", "Arithmetic", "9-bit ALU"),
    ("c6288", "Arithmetic", "16×16 combinational multiplier"),
    ("c7552", "Arithmetic", "32-bit adder and magnitude comparator"),
]

INPUT_RE = re.compile(r"^INPUT\((.+)\)\s*$", re.IGNORECASE)
OUTPUT_RE = re.compile(r"^OUTPUT\((.+)\)\s*$", re.IGNORECASE)
GATE_RE = re.compile(r"^(\S+)\s*=\s*([A-Za-z][A-Za-z0-9_]*)\((.*)\)\s*$")


def parse_bench(path: Path) -> dict:
    inputs: list[str] = []
    outputs: list[str] = []
    gates: list[tuple[str, str, list[str]]] = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        matched = INPUT_RE.match(line)
        if matched:
            inputs.append(matched.group(1).strip())
            continue
        matched = OUTPUT_RE.match(line)
        if matched:
            outputs.append(matched.group(1).strip())
            continue
        matched = GATE_RE.match(line)
        if not matched:
            raise ValueError(f"{path.name}: unrecognized line: {raw}")
        args = [part.strip() for part in matched.group(3).split(",") if part.strip()]
        gates.append((matched.group(1), matched.group(2).upper(), args))
    return {"inputs": inputs, "outputs": outputs, "gates": gates}


def ranks_for(parsed: dict) -> dict[str, int]:
    fanin: dict[str, list[str]] = {name: [] for name in parsed["inputs"]}
    for output, _gate, args in parsed["gates"]:
        fanin[output] = args
    memo: dict[str, int] = {}

    def rank(name: str, stack: set[str]) -> int:
        if name in memo:
            return memo[name]
        if name in stack or name not in fanin or not fanin[name]:
            memo[name] = 0
            return 0
        stack.add(name)
        value = 1 + max(rank(item, stack) for item in fanin[name])
        stack.remove(name)
        memo[name] = value
        return value

    for name in list(fanin):
        rank(name, set())
    return memo


def circuit_rows(name: str, role: str, function: str, parsed: dict) -> tuple[dict, list[dict], list[tuple[str, str]]]:
    level = ranks_for(parsed)
    output_names = set(parsed["outputs"])
    nodes: list[dict] = []
    seen: set[str] = set()
    for pin in parsed["inputs"]:
        seen.add(pin)
        nodes.append(
            {
                "name": pin,
                "kind": "output" if pin in output_names else "input",
                "gate": "",
                "rank": level.get(pin, 0),
            }
        )
    wires: list[tuple[str, str]] = []
    for output, gate, args in parsed["gates"]:
        seen.add(output)
        nodes.append(
            {
                "name": output,
                "kind": "output" if output in output_names else "gate",
                "gate": gate,
                "rank": level.get(output, 0),
            }
        )
        for src in args:
            wires.append((src, output))
            if src not in seen and src not in {item[0] for item in parsed["gates"]}:
                seen.add(src)
                nodes.append(
                    {
                        "name": src,
                        "kind": "input",
                        "gate": "",
                        "rank": level.get(src, 0),
                    }
                )
    summary = {
        "name": name,
        "role": role,
        "function": function,
        "n_inputs": len(parsed["inputs"]),
        "n_outputs": len(parsed["outputs"]),
        "n_gates": len(parsed["gates"]),
        "n_wires": len(wires),
    }
    return summary, nodes, wires


def write_gexf(path: Path, title: str, description: str, nodes: list[dict], wires: list[tuple[str, str]]) -> None:
    colors = {
        "input": (29, 78, 137),
        "gate": (184, 67, 47),
        "output": (15, 118, 110),
    }
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gexf xmlns="http://www.gexf.net/1.2draft" xmlns:viz="http://www.gexf.net/1.2draft/viz" version="1.2">',
        "  <meta>",
        "    <creator>gephi-ic</creator>",
        f"    <description>{xml.escape(description)}</description>",
        "  </meta>",
        '  <graph mode="static" defaultedgetype="directed">',
        '    <attributes class="node">',
        '      <attribute id="0" title="kind" type="string"/>',
        '      <attribute id="1" title="gate" type="string"/>',
        '      <attribute id="2" title="rank" type="integer"/>',
        "    </attributes>",
        "    <nodes>",
    ]
    columns: dict[int, list[dict]] = {}
    for node in nodes:
        columns.setdefault(int(node["rank"]), []).append(node)
    position: dict[str, tuple[float, float]] = {}
    for rank, column in columns.items():
        column.sort(key=lambda item: item["name"])
        for index, node in enumerate(column):
            position[node["name"]] = (float(rank * 140), float(index * 28))
    for node in nodes:
        label = node["name"] if not node["gate"] else f'{node["name"]} {node["gate"]}'
        red, green, blue = colors.get(node["kind"], (120, 113, 108))
        x_pos, y_pos = position[node["name"]]
        lines.append(
            f'      <node id="{xml.escape(node["name"])}" label="{xml.escape(label)}">'
        )
        lines.append("        <attvalues>")
        lines.append(f'          <attvalue for="0" value="{xml.escape(node["kind"])}"/>')
        lines.append(f'          <attvalue for="1" value="{xml.escape(node["gate"])}"/>')
        lines.append(f'          <attvalue for="2" value="{int(node["rank"])}"/>')
        lines.append("        </attvalues>")
        lines.append(f'        <viz:color r="{red}" g="{green}" b="{blue}"/>')
        lines.append(f'        <viz:position x="{x_pos:.1f}" y="{y_pos:.1f}" z="0.0"/>')
        lines.append("      </node>")
    lines.append("    </nodes>")
    lines.append("    <edges>")
    for index, (src, dst) in enumerate(wires):
        lines.append(
            f'      <edge id="{index}" source="{xml.escape(src)}" target="{xml.escape(dst)}"/>'
        )
    lines.append("    </edges>")
    lines.append("  </graph>")
    lines.append("</gexf>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if title:
        return


def build() -> list[dict]:
    GEXF_DIR.mkdir(parents=True, exist_ok=True)
    summaries: list[dict] = []
    catalog_nodes: list[dict] = []
    catalog_wires: list[tuple[str, str]] = []
    roles: set[str] = set()

    if DB_PATH.exists():
        DB_PATH.unlink()
    connection = sqlite3.connect(DB_PATH)
    connection.executescript(
        """
        CREATE TABLE circuits (
          name TEXT PRIMARY KEY,
          role TEXT NOT NULL,
          function TEXT NOT NULL,
          source TEXT NOT NULL,
          n_inputs INTEGER NOT NULL,
          n_outputs INTEGER NOT NULL,
          n_gates INTEGER NOT NULL,
          n_wires INTEGER NOT NULL
        );
        CREATE TABLE nodes (
          circuit TEXT NOT NULL,
          name TEXT NOT NULL,
          kind TEXT NOT NULL,
          gate TEXT NOT NULL,
          rank INTEGER NOT NULL,
          PRIMARY KEY (circuit, name)
        );
        CREATE TABLE wires (
          circuit TEXT NOT NULL,
          src TEXT NOT NULL,
          dst TEXT NOT NULL
        );
        CREATE INDEX wires_circuit ON wires(circuit);
        """
    )

    for name, role, function in CATALOG:
        path = BENCH_DIR / f"{name}.bench"
        parsed = parse_bench(path)
        summary, nodes, wires = circuit_rows(name, role, function, parsed)
        summaries.append(summary)
        connection.execute(
            """
            INSERT INTO circuits (name, role, function, source, n_inputs, n_outputs, n_gates, n_wires)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                summary["name"],
                summary["role"],
                summary["function"],
                SOURCE,
                summary["n_inputs"],
                summary["n_outputs"],
                summary["n_gates"],
                summary["n_wires"],
            ),
        )
        connection.executemany(
            "INSERT INTO nodes (circuit, name, kind, gate, rank) VALUES (?, ?, ?, ?, ?)",
            [(name, node["name"], node["kind"], node["gate"], node["rank"]) for node in nodes],
        )
        connection.executemany(
            "INSERT INTO wires (circuit, src, dst) VALUES (?, ?, ?)",
            [(name, src, dst) for src, dst in wires],
        )
        write_gexf(
            GEXF_DIR / f"{name}.gexf",
            name,
            f"ISCAS'85 {name}: {function}. Source: {SOURCE}",
            nodes,
            wires,
        )
        catalog_nodes.append(
            {
                "name": name,
                "kind": "gate",
                "gate": role,
                "rank": 1,
            }
        )
        if role not in roles:
            roles.add(role)
            catalog_nodes.append({"name": role, "kind": "input", "gate": "", "rank": 0})
        catalog_wires.append((role, name))

    connection.execute(
        """
        INSERT INTO circuits (name, role, function, source, n_inputs, n_outputs, n_gates, n_wires)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "iscas85-catalog",
            "Catalog",
            "Circuits grouped by the block they implement",
            SOURCE,
            len(roles),
            0,
            len(CATALOG),
            len(catalog_wires),
        ),
    )
    connection.executemany(
        "INSERT INTO nodes (circuit, name, kind, gate, rank) VALUES (?, ?, ?, ?, ?)",
        [
            ("iscas85-catalog", node["name"], node["kind"], node["gate"], node["rank"])
            for node in catalog_nodes
        ],
    )
    connection.executemany(
        "INSERT INTO wires (circuit, src, dst) VALUES (?, ?, ?)",
        [("iscas85-catalog", src, dst) for src, dst in catalog_wires],
    )

    connection.commit()
    connection.close()
    write_gexf(
        GEXF_DIR / "iscas85-catalog.gexf",
        "ISCAS'85",
        "ISCAS'85 circuits grouped by the block they implement.",
        catalog_nodes,
        catalog_wires,
    )
    return summaries


def connect() -> sqlite3.Connection:
    if not DB_PATH.exists():
        build()
    return sqlite3.connect(DB_PATH)


def list_circuits() -> list[dict]:
    connection = connect()
    connection.row_factory = sqlite3.Row
    rows = connection.execute(
        """
        SELECT name, role, function, source, n_inputs, n_outputs, n_gates, n_wires
        FROM circuits
        WHERE name != 'iscas85-catalog'
        ORDER BY n_gates, name
        """
    ).fetchall()
    connection.close()
    return [dict(row) for row in rows]


def graph(name: str) -> dict | None:
    if not re.fullmatch(r"c[0-9]+|iscas85-catalog", name):
        return None
    connection = connect()
    connection.row_factory = sqlite3.Row
    circuit = connection.execute("SELECT * FROM circuits WHERE name = ?", (name,)).fetchone()
    if circuit is None:
        connection.close()
        return None
    nodes = connection.execute(
        "SELECT name, kind, gate, rank FROM nodes WHERE circuit = ? ORDER BY rank, name",
        (name,),
    ).fetchall()
    wires = connection.execute(
        "SELECT src, dst FROM wires WHERE circuit = ?",
        (name,),
    ).fetchall()
    connection.close()
    return {
        "circuit": dict(circuit),
        "gexf": str(GEXF_DIR / f"{name}.gexf"),
        "nodes": [dict(row) for row in nodes],
        "links": [{"source": row["src"], "target": row["dst"]} for row in wires],
    }


def main() -> None:
    summaries = build()
    c17 = next(item for item in summaries if item["name"] == "c17")
    if c17["n_gates"] != 6 or c17["n_inputs"] != 5 or c17["n_outputs"] != 2:
        raise SystemExit(f"c17 did not parse as the published 5/2/6 netlist: {c17}")
    total_gates = sum(item["n_gates"] for item in summaries)
    print(f"Loaded {len(summaries)} ISCAS'85 circuits, {total_gates} gates")
    print(f"SQLite: {DB_PATH}")
    print(f"GEXF:   {GEXF_DIR}")
    for item in summaries:
        print(
            f"  {item['name']:6}  {item['n_inputs']:4} in  {item['n_outputs']:4} out  "
            f"{item['n_gates']:5} gates  {item['function']}"
        )


if __name__ == "__main__":
    main()
