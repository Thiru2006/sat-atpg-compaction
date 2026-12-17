# SAT-based ATPG and exact test-set compaction

For each single stuck-at fault in a two-bit ripple-carry adder, this
project asks Yosys to find a primary input that makes the healthy and
faulty circuits disagree. An Icarus Verilog testbench checks all 32
inputs against all 22 faults and verifies the healthy adder against
integer addition.

## Results

| Measurement | Result |
|---|---:|
| Named gate-output stems | 11 |
| Single stuck-at faults | 22 |
| Detectable faults | 21 |
| Untestable faults | 1 |
| Exhaustive input/fault pairs | 704 |
| Minimum patterns covering all detectable faults | 3 |

The patterns are `00000`, `00111`, and `11111`. Bit order is
`{a[1:0], b[1:0], cin}`. They cover 21/22 modeled faults (95.45%)
and 21/21 detectable faults (100%).

![Detection matrix for all faults and inputs](results/matrix.svg)

## Why one fault is untestable

The final carry includes `g1 | t1 | extra`, where `extra = g1 & c1`.
Whenever `extra` is one, `g1` is already one. Clamping `extra` to zero
therefore preserves the carry output for every legal input. The other
polarity is detectable. This term was included deliberately to exercise
the UNSAT path.

## How the minimum was established

Yosys generates one witness per detectable fault. Different faults can
share a witness, and one input can detect several faults. The compactor
searches the full input space in order of increasing subset size. It
checks all 32 single patterns and all 496 pairs before finding a
three-pattern cover. Other minimum sets may exist.

![Cumulative detection with three patterns](results/patterns.svg)

## Reproduce

Install Icarus Verilog, Yosys, GNU Make, Python 3.10+ and Matplotlib.
From the repository root run `make verify`.

- [Fault classifications and SAT witnesses](results/faults.csv)
- [Exhaustive detection matrix](results/matrix.csv)
- [Minimum test patterns](results/minimum.csv)

The full Yosys transcript for fault ID `f` is saved in `build/fault-f.log`.
The fault ID is twice the zero-based site index plus the stuck value.
The two engines use the same declared RTL fault sites. The reported
coverage applies to those sites before synthesis optimization.
