# main.py

from cpu_core import CPUState
from pipeline import PipelineCPU
from cache import CacheConfig
from performance import print_performance_report
from visualize import print_pipeline_timeline, plot_pipeline_graph
from experiments import run_all_experiments, compare_baseline_vs_pipeline
from exporter import export_timeline_csv, export_performance_csv
from multicore import MultiCoreSystem  



last_cpu = None


# ------------------------------------------------------
# Demo programs
# ------------------------------------------------------
PROGRAM_SIMPLE_LOOP = """
MOV R1, 0
MOV R2, 3
ADD R1, R1, R2
SUB R2, R2, 1
BEQ R2, R0, 6
JMP 2
HALT
"""

PROGRAM_MEM_HEAVY = """
MOV R1, 0
MOV R2, 8

LOAD R3, 100
LOAD R4, 104
STORE R3, 108
STORE R4, 112
ADD R1, R1, 1
SUB R2, R2, 1
BEQ R2, R0, 10
JMP 2
HALT
"""

PROGRAM_BRANCH_HEAVY = """
MOV R1, 0
MOV R2, 6
MOV R3, 1

ADD R1, R1, R3
SUB R4, R1, 2
BEQ R4, R0, 11
BEQ R1, R2, 12
JMP 3
HALT
HALT
"""


# ------------------------------------------------------
# Helpers: choose program / cache
# ------------------------------------------------------
def choose_program():
    print("\nChoose demo program:")
    print("  1) Simple loop with branches")
    print("  2) Memory-heavy loop (LOAD/STORE)")
    print("  3) Branch-heavy loop (high misprediction)")
    choice = input("Enter choice [1/2/3] (default=1): ").strip()

    if choice == "2":
        return PROGRAM_MEM_HEAVY, "Memory-heavy loop"
    elif choice == "3":
        return PROGRAM_BRANCH_HEAVY, "Branch-heavy loop"
    else:
        return PROGRAM_SIMPLE_LOOP, "Simple loop with branches"


def choose_cache():
    print("\nUse cache configuration:")
    print("  1) No cache")
    print("  2) Small cache (4 lines, 4 words)  [default]")
    print("  3) Bigger cache (8 lines, 4 words)")
    choice = input("Enter choice [1/2/3] (default=2): ").strip()

    if choice == "1":
        return False, None
    elif choice == "3":
        cfg = CacheConfig(num_lines=8, line_size=4, write_back=True, write_allocate=True)
        return True, cfg
    else:
        cfg = CacheConfig(num_lines=4, line_size=4, write_back=True, write_allocate=True)
        return True, cfg


# ------------------------------------------------------
# Option (1): single-core pipeline demo
# ------------------------------------------------------
def run_pipeline_demo():
    global last_cpu

    program, desc = choose_program()
    use_cache, cache_cfg = choose_cache()

    print("\n=====================================")
    print(" Running pipeline demo")
    print(" Program :", desc)
    print(" Cache   :", "Enabled" if use_cache else "Disabled")
    print("=====================================")

    state = CPUState(memory_size=256)
    cpu = PipelineCPU(
        state,
        use_cache=use_cache,
        cache_config=cache_cfg,
        verbose=False
    )

    cpu.load_program_from_string(program)
    cpu.run()

    last_cpu = cpu  # keep it for export / plot

    print("\n=== Final CPU state ===")
    state.dump_registers()
    print_pipeline_timeline(cpu.timeline)
    print_performance_report(cpu)


# ------------------------------------------------------
# Option (7): multicore demo (text mode) with shared memory + coherence
# ------------------------------------------------------
def run_multicore_demo():
    print("\n=====================================")
    print(" Multi-Core Pipeline Demo")
    print("  - Shared-memory multi-core")
    print("  - Optional cache + MSI coherence")
    print("=====================================")

    # number of cores
    try:
        num = input("Enter number of cores [default=2]: ").strip()
        num_cores = int(num) if num else 2
    except ValueError:
        num_cores = 2

    # use cache?
    use_cache = input("Use cache? [y/N]: ").strip().lower() == "y"
    cache_cfg = None
    if use_cache:
        cache_cfg = CacheConfig(
            num_lines=4,
            line_size=4,
            write_back=True,
            write_allocate=True
        )

    # the new MultiCoreSystem (with shared memory + MSI)
    system = MultiCoreSystem(
        num_cores=num_cores,
        use_cache=use_cache,
        cache_config=cache_cfg,
        memory_size=256,
        enable_coherence=True,
        verbose=False,
    )

    # load a program on each core:
    # Core 0: simple loop
    # Core 1: memory-heavy
    # Core 2: branch-heavy
    if num_cores >= 1:
        system.load_program_on_core(0, PROGRAM_SIMPLE_LOOP, name="Simple loop")
    if num_cores >= 2:
        system.load_program_on_core(1, PROGRAM_MEM_HEAVY, name="Memory-heavy")
    if num_cores >= 3:
        system.load_program_on_core(2, PROGRAM_BRANCH_HEAVY, name="Branch-heavy")
    # remaining cores (more than 3) also get the simple loop
    for cid in range(3, num_cores):
        system.load_program_on_core(cid, PROGRAM_SIMPLE_LOOP, name=f"Simple loop (core {cid})")

    print("\nRunning all cores together...")
    system.run(max_cycles=500)

    # show the results
    print("\n=== FINAL REGISTERS FOR ALL CORES ===\n")
    for cid in range(num_cores):
        print(system.core_state_summary(cid))
        print()

    print(system.global_performance_summary())
    print()

    # MSI table when coherence is on
    print("=== Coherence MSI table (per core / per line) ===")
    system.print_coherence_table()

    input("\nPress Enter to return to main menu...")


def open_gui_dashboard():
    import ttkbootstrap as tb
    from gui import DashboardGUI

    root = tb.Window(themename="darkly")
    app = DashboardGUI(root)
    root.mainloop()


# ------------------------------------------------------
# Main Menu
# ------------------------------------------------------
def main_menu():
    global last_cpu

    while True:
        print("\n=====================================")
        print(" CPU Pipeline Simulator - Main Menu")
        print(" Welcome, sir.")
        print("=====================================")
        print("1) Run pipeline demo program (single core)")
        print("2) Run experiments (CPI / cache)")
        print("3) Compare baseline vs pipelined CPU")
        print("4) Export last run to CSV")
        print("5) Plot last pipeline timeline graph")
        print("6) Exit")
        print("7) Run multicore demo (multi-core text only)")
        print("8) Open GUI dashboard")
        choice = input("Select option [1-8]: ").strip()

        # ---------------------------- OPTION 1 ----------------------------
        if choice == "1":
            run_pipeline_demo()
            input("\nPress Enter to return to main menu...")

        # ---------------------------- OPTION 2 ----------------------------
        elif choice == "2":
            run_all_experiments()
            input("\nPress Enter to return to main menu...")

        # ---------------------------- OPTION 3 ----------------------------
        elif choice == "3":
            compare_baseline_vs_pipeline()
            input("\nPress Enter to return to main menu...")

        # ---------------------------- OPTION 4 ----------------------------
        elif choice == "4":
            if last_cpu is None:
                print("\n[No run available. Run option (1) first!]")
            else:
                export_timeline_csv(last_cpu.timeline, "timeline.csv")
                export_performance_csv(last_cpu.perf, "performance.csv")
                print("\nExported timeline.csv and performance.csv successfully.")
            input("\nPress Enter to return to main menu...")

        # ---------------------------- OPTION 5 ----------------------------
        elif choice == "5":
            if last_cpu is None:
                print("\n[No run available. Run option (1) first!]")
            else:
                plot_pipeline_graph(last_cpu.timeline)
            input("\nPress Enter to return to main menu...")

        # ---------------------------- OPTION 6 ----------------------------
        elif choice == "6":
            print("\nExiting simulator. Goodbye.")
            break

        # ---------------------------- OPTION 7 ----------------------------
        elif choice == "7":
            run_multicore_demo()

        # ---------------------------- OPTION 8 (GUI) ----------------------------
        elif choice == "8":
            open_gui_dashboard()

        # ---------------------------- INVALID ----------------------------
        else:
            print("\nInvalid choice. Please select a number from 1-8.")


if __name__ == "__main__":
    main_menu()
