"""Generate ATPG witnesses, verify them, and find a minimum complete test set."""

import csv
import re
import subprocess
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

sites = "p0 g0 t0 c1 s0 p1 g1 t1 s1 extra cout".split()
build = Path("build")
out = Path("results")
for directory in (build, out):
    directory.mkdir(exist_ok=True)


def save_csv(name, header, rows):
    with (out / name).open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def save_plot(fig, name):
    fig.tight_layout()
    for ext in ("png", "svg"):
        path = out / f"{name}.{ext}"
        fig.savefig(path, dpi=160, metadata={"Date": None})
        if ext == "png":
            with Image.open(path) as image:
                image.verify()
        else:
            lines = path.read_bytes().splitlines()
            path.write_bytes(b"\n".join(line.rstrip() for line in lines) + b"\n")
            ElementTree.parse(path)
    plt.close(fig)


# Icarus builds the exhaustive detection matrix. The SAT solver does not
# receive this matrix when it searches for a detecting input.
subprocess.run(
    ["iverilog", "-g2012", "-Wall", "-s", "exhaustive", "-o",
     "build/test", "rtl/adder.sv", "tb/exhaustive.sv"],
    check=True,
)
simulation = subprocess.check_output(["vvp", "build/test"], text=True)
matrix = {}
for line in simulation.splitlines():
    if line.startswith("ROW "):
        _, vector, bits = line.split()
        if not re.fullmatch("[01]{22}", bits) or int(vector) in matrix:
            raise ValueError(f"Invalid simulation row: {line}")
        matrix[int(vector)] = int(bits, 2)

if set(matrix) != set(range(32)):
    raise ValueError("Incomplete simulation matrix")


# One SAT query for each site and polarity. Validate each returned pattern
# against the corresponding Icarus row and each UNSAT against all 32 rows.
rows = []
witnesses = set()
target = 0

for fault in range(22):
    site, stuck = divmod(fault, 2)
    commands = (
        f"read_verilog -sv rtl/adder.sv; "
        f"chparam -set SITE {site} -set STUCK {stuck} miter; "
        "prep -top miter -flatten; "
        "sat -set mismatch 1 -show x"
    )
    log = subprocess.check_output(["yosys", "-Q", "-p", commands], text=True)
    (build / f"fault-{fault}.log").write_text(log)

    match = re.search(
        r"^\s*\\x\s+\d+\s+[0-9a-fA-F]+\s+([01]{5})\s*$", log, re.M
    )
    possible = [v for v in matrix if matrix[v] & (1 << fault)]

    if match:
        vector = int(match[1], 2)
        if vector not in possible:
            raise ValueError(f"Invalid SAT witness for fault {fault}")
        witnesses.add(vector)
        target |= 1 << fault
    elif "SAT solving finished - no model found" not in log or possible:
        raise ValueError(f"Unconfirmed solver result for fault {fault}")

    rows.append((
        sites[site], stuck, "SAT" if match else "UNSAT",
        match[1] if match else "", len(possible)
    ))

if [r[:2] for r in rows if r[2] == "UNSAT"] != [("extra", 0)]:
    raise ValueError("Unexpected untestable fault list")


def coverage(patterns):
    mask = 0
    for vector in patterns:
        mask |= matrix[vector]
    return mask


if coverage(witnesses) != target:
    raise ValueError("SAT witness union missed a detectable fault")

# Exact compaction over all legal inputs. Once a subset succeeds, every
# smaller cardinality has already been exhausted.
minimum = None
for size in range(1, len(witnesses) + 1):
    minimum = next(
        (s for s in combinations(range(32), size) if coverage(s) == target),
        None,
    )
    if minimum is not None:
        break

if minimum is None or len(minimum) != 3:
    raise ValueError(f"Unexpected minimum set: {minimum}")

labels = [f"{r[0]}/{r[1]}" for r in rows]
save_csv(
    "faults.csv",
    ["site", "stuck", "status", "sat_input", "detecting_inputs"],
    rows,
)
save_csv(
    "matrix.csv",
    ["input", *labels],
    [(f"{v:05b}", *[(matrix[v] >> f) & 1 for f in range(22)])
     for v in range(32)],
)
save_csv(
    "minimum.csv",
    ["input", "a", "b", "cin"],
    [(f"{v:05b}", v >> 3, (v >> 1) & 3, v & 1) for v in minimum],
)

plt.rcParams["svg.hashsalt"] = "adder-atpg"

fig, ax = plt.subplots(figsize=(10, 6))
ax.imshow(
    [[(matrix[v] >> f) & 1 for v in range(32)] for f in range(22)],
    cmap="Blues", vmin=0, vmax=1, aspect="auto", interpolation="nearest",
)
ax.set_yticks(range(22), labels, fontsize=8)
ax.set(
    xlabel="Input vector (decimal)",
    ylabel="Fault site / stuck value",
    title="Which inputs detect each fault? Dark cells indicate detection",
)
save_plot(fig, "matrix")

fig, ax = plt.subplots(figsize=(7, 4))
counts = [coverage(minimum[:n]).bit_count() for n in range(len(minimum) + 1)]
ax.plot(range(len(counts)), counts, "o-")
ax.set_xticks(range(len(counts)))
ax.set(
    xlabel="Patterns applied from the minimum set",
    ylabel="Distinct faults detected",
    title="Cumulative detection with the selected test patterns",
)
save_plot(fig, "patterns")

print("PASS: 32 arithmetic checks and 704 fault/input combinations")
print("PASS: 21 SAT witnesses matched simulation; extra/0 confirmed UNSAT")
print("Distinct inputs returned by SAT:", len(witnesses))
print("Exact minimum:", len(minimum), "patterns:",
      " ".join(f"{v:05b}" for v in minimum))
print("PASS: two PNGs and two SVGs generated and checked")
