# experiments.py
"""
Run multiple experiments on the pipeline CPU simulator and compare
performance (CPI, stalls, cache hit-rate, branch accuracy).

This file is BONUS: it is NOT required for the main simulator to run.
"""

from typing import List, Dict, Any, Tuple
from tabulate import tabulate

from cpu_core import CPUState
from pipeline import PipelineCPU
from cache import CacheConfig


# ------------------------------------------------------------
# 1) Define some benchmark programs
# ------------------------------------------------------------

def build_programs() -> Dict[str, str]:
    """
    Define a small set of synthetic programs to stress different aspects:
    - simple_loop: arithmetic + branches, little memory
    - mem_heavy: many loads/stores, almost no branches
    - branch_heavy: many branches with different outcomes
    """
    programs: Dict[str, str] = {}

    # 1) Simple loop (same idea as main demo)
    programs["simple_loop"] = """
    MOV R1, 0        ; index 0
    MOV R2, 3        ; index 1
    ADD R1, R1, R2   ; index 2
    SUB R2, R2, 1    ; index 3
    BEQ R2, R0, 6    ; index 4 -> if R2 == 0 jump to index 6
    JMP 2            ; index 5 -> jump to index 2
    HALT             ; index 6
    """

    # 2) Memory-heavy: many loads/stores in a small region
    programs["mem_heavy"] = """
    MOV R1, 0        ; loop counter
    MOV R2, 8        ; number of iterations

    ; loop start at index 2
    LOAD R3, 100     ; repeated loads from nearby addresses
    LOAD R4, 104
    STORE R3, 108
    STORE R4, 112
    ADD R1, R1, 1
    SUB R2, R2, 1
    BEQ R2, R0, 10   ; exit when R2 == 0
    JMP 2
    HALT             ; index 10
    """

    # 3) Branch-heavy: many BEQ/JMP with alternating outcomes
    programs["branch_heavy"] = """
    MOV R1, 0        ; counter
    MOV R2, 6        ; limit
    MOV R3, 1        ; constant 1

    ; loop start at index 3
    ADD R1, R1, R3   ; R1++
    SUB R4, R1, 2    ; will be zero every time R1 == 2
    BEQ R4, R0, 11   ; sometimes taken (when R1 == 2)
    BEQ R1, R2, 12   ; exit when R1 == 6
    JMP 3
    HALT             ; index 11
    HALT             ; index 12
    """

    return programs


# ------------------------------------------------------------
# 2) Run a single experiment
# ------------------------------------------------------------

def run_one_experiment(
    prog_name: str,
    program: str,
    cache_cfg: CacheConfig,
    use_cache: bool = True,
) -> Dict[str, Any]:
    """
    Run PipelineCPU on a single program with a given cache config.
    Returns a dict with performance & cache/branch metrics.
    """
    state = CPUState(memory_size=256)

    cpu = PipelineCPU(
        state,
        use_cache=use_cache,
        cache_config=cache_cfg,
        verbose=False,   # do not spam per-cycle logs in experiments
    )

    cpu.load_program_from_string(program)
    cpu.run()

    perf = cpu.perf

    result: Dict[str, Any] = {
        "program": prog_name,
        "use_cache": use_cache,
        "num_lines": cache_cfg.num_lines if use_cache else 0,
        "line_size": cache_cfg.line_size if use_cache else 0,
        "total_cycles": perf.total_cycles,
        "committed_instr": perf.committed_instructions,
        "CPI": perf.cpi(),
        "stall_cycles": perf.stall_cycles,
        "bubbles": perf.bubbles_injected,
    }

    # Branch stats
    if cpu.branch_count > 0:
        bc = cpu.branch_count
        bm = cpu.branch_mispredictions
        acc = 1.0 - (bm / bc)
        result.update(
            {
                "branches": bc,
                "mispreds": bm,
                "branch_acc": acc * 100.0,
            }
        )
    else:
        result.update(
            {
                "branches": 0,
                "mispreds": 0,
                "branch_acc": None,
            }
        )

    # Cache stats
    if cpu.cache is not None:
        cstats = cpu.cache.get_stats()
        result.update(
            {
                "cache_read_hit": cstats["read_hit_rate"] * 100.0,
                "cache_write_hit": cstats["write_hit_rate"] * 100.0,
                "cache_overall_hit": cstats["overall_hit_rate"] * 100.0,
            }
        )
    else:
        result.update(
            {
                "cache_read_hit": None,
                "cache_write_hit": None,
                "cache_overall_hit": None,
            }
        )

    return result


# ------------------------------------------------------------
# 3) Run all experiments & print summary table
# ------------------------------------------------------------

def run_all_experiments():
    """
    Run all programs with multiple cache configurations and print a summary table.
    """
    programs = build_programs()

    # Different cache settings to compare
    cache_configs: List[Tuple[str, CacheConfig, bool]] = [
        ("no_cache", CacheConfig(num_lines=0, line_size=0), False),
        ("small_cache", CacheConfig(num_lines=4, line_size=4), True),
        ("bigger_cache", CacheConfig(num_lines=8, line_size=4), True),
    ]

    results: List[Dict[str, Any]] = []

    for prog_name, prog_text in programs.items():
        for cfg_name, cfg, use_cache in cache_configs:
            print(f"\n[EXPERIMENT] program={prog_name}, cache={cfg_name}")
            res = run_one_experiment(
                prog_name=f"{prog_name}/{cfg_name}",
                program=prog_text,
                cache_cfg=cfg,
                use_cache=use_cache,
            )
            results.append(res)

    # Build summary table
    rows = []
    for r in results:
        rows.append(
            [
                r["program"],
                "YES" if r["use_cache"] else "NO",
                r["num_lines"],
                r["line_size"],
                f"{r['CPI']:.3f}",
                r["total_cycles"],
                r["stall_cycles"],
                r["bubbles"],
                r["branches"],
                r["mispreds"],
                f"{r['branch_acc']:.2f}%" if r["branch_acc"] is not None else "-",
                f"{r['cache_overall_hit']:.2f}%" if r["cache_overall_hit"] is not None else "-",
            ]
        )

    print("\n\n=== EXPERIMENT SUMMARY ===")
    print(
        tabulate(
            rows,
            headers=[
                "program/cache",
                "cache?",
                "lines",
                "line_sz",
                "CPI",
                "cycles",
                "stalls",
                "bubbles",
                "branches",
                "mispreds",
                "branch_acc",
                "cache_hit",
            ],
            tablefmt="github",
        )
    )
from baseline_cpu import BaselineCPU
from cpu_core import CPUState
from pipeline import PipelineCPU


def compare_baseline_vs_pipeline():
    """
    Compare NON-pipelined CPU vs PIPELINED CPU on the same program.
    Shows the effect of hazards on total cycles and CPI.
    """
    print("\n=== BASELINE vs PIPELINED CPU ===")

    program = """
    MOV R1, 0
    MOV R2, 3
    ADD R1, R1, R2
    SUB R2, R2, 1
    BEQ R2, R0, 6
    JMP 2
    HALT
    """

    # Baseline CPU
    s1 = CPUState()
    base = BaselineCPU(s1, verbose=False)
    base.load_program_from_string(program)
    base.run()

    # Pipelined CPU (no cache here, just control + data hazards)
    s2 = CPUState()
    pipe = PipelineCPU(s2, use_cache=False, cache_config=None, verbose=False)
    pipe.load_program_from_string(program)
    pipe.run()

    print(f"\nBaseline CPU cycles : {base.total_cycles}")
    print(f"Pipelined CPU cycles: {pipe.perf.total_cycles}")
    if pipe.perf.total_cycles > 0:
        speedup = float(base.total_cycles) / float(pipe.perf.total_cycles)
        print(f"Speedup (baseline/pipeline) = {speedup:.3f}")
    else:
        print("Speedup: undefined (pipeline cycles = 0)")



if __name__ == "__main__":
    run_all_experiments()
