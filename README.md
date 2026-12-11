# CPU Pipeline Simulator: pipelining, caches, hazards and MSI coherence

A Python CPU simulator built to make pipeline behaviour visible instead of theoretical. It models a 5-stage pipelined core, configurable data caches, a static branch predictor and a shared-memory multi-core machine with MSI cache coherence, and it prints the pipeline timeline cycle by cycle so stalls, bubbles and flushes can be inspected rather than inferred.

Started as a computer architecture course assignment, then extended with the cache, multi-core, coherence, experiment and GUI layers.

**Status:** complete and runnable. It is a teaching model, not a cycle-accurate implementation of a real processor, and the instruction set is the small one defined in `cpu_core.py`.

## What it models

- **5-stage pipeline** (IF, ID, EX, MEM, WB) over a register file and a 256-word memory. Instruction set: `MOV`, `ADD`, `SUB`, `LOAD`, `STORE`, `BEQ`, `JMP`, `HALT`.
- **Load-use hazards.** A dependent instruction is held and a bubble is injected, so it never reads a register the `LOAD` has not written back yet.
- **Branch handling.** Static prediction (not taken). A taken branch flushes the younger instructions and the misprediction is counted, giving a branch-accuracy figure.
- **Data cache.** Three presets: none, 4 lines x 4 words, 8 lines x 4 words. Write-back with write-allocate, hit and miss counters, and the resulting CPI.
- **Multi-core.** Several cores (the menu defaults to 2), each a full `PipelineCPU`, over one shared memory array, with an MSI (modified, shared, invalid) manager tracking state per core per line and printing the state table at the end of the run.
- **Baseline comparison.** A non-pipelined CPU runs the same program so the CPI of the two designs can be put side by side.
- **Experiments.** Automated CPI sweeps with and without cache, plus a small vector-accelerator cost model (`accelerator.py`: lanes and per-operation latency) used by the same experiment harness.
- **Output.** CLI menu with 8 options, a `ttkbootstrap` GUI dashboard with a coloured timeline grid, register view and pipeline graph, CSV export of timeline and counters, and matplotlib plots.

## Run it

There is no `requirements.txt` in the repository, so install the five packages directly:

```bash
pip install colorama tabulate matplotlib numpy ttkbootstrap
```

```bash
python main.py     # menu: pipeline demo, experiments, baseline comparison,
                   # CSV export, timeline plot, multicore demo, GUI
python gui.py      # open the GUI dashboard directly
```

Three demo programs are built in: a simple loop, a memory-heavy loop (`LOAD`/`STORE`) and a branch-heavy loop. The multicore demo loads a different program on each core so the cores visibly diverge.

## Layout

| File | Role |
| --- | --- |
| `cpu_core.py` | Register file, memory, instruction decoding, program parsing |
| `pipeline.py` | 5-stage pipeline, forwarding rules, stalls, branch flush, timeline |
| `hazards.py` | Load-use hazard detection |
| `branch_predictor.py` | Static not-taken predictor and accuracy tracking |
| `cache.py` | Line model, write-back and write-allocate, hit and miss counters |
| `coherence.py` | MSI coherence state machine and statistics |
| `multicore.py` | Shared memory, per-core pipelines, coherence wiring |
| `baseline_cpu.py` | Non-pipelined reference core |
| `performance.py` | CPI, stall cycles and bubble accounting |
| `experiments.py` | Automated experiment runs and comparisons |
| `accelerator.py` | Vector-accelerator cost model used by the experiments |
| `exporter.py` | CSV export |
| `visualize.py` | CLI timeline printout and matplotlib graph |
| `gui.py` | `ttkbootstrap` dashboard |
| `main.py` | CLI menu and demo programs |

## Limits

- No exceptions, interrupts, virtual memory or instruction cache. One data cache per core.
- Cache geometry is limited to the three presets in the menu; there is no CLI flag for arbitrary sizes.
- The MSI manager tracks coherence state and statistics for analysis. It does not enforce correctness on the data path, because every core reads and writes the same Python memory array.
- Timing is counted in modelled cycles, not wall clock.
