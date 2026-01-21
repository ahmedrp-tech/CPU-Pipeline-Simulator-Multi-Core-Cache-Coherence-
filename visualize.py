# visualize.py

from typing import List, Dict, Any
from tabulate import tabulate
from colorama import Fore, Style, init

init(autoreset=True)


def print_pipeline_timeline(timeline: List[Dict[str, Any]]):
    """
    Pretty-print the pipeline timeline as a colored table.
    Each row in timeline is expected to have:
    cycle, IF, ID, EX, MEM, WB, stall, event
    """
    print("\n" + "=" * 70)
    print(Fore.CYAN + Style.BRIGHT + "      PIPELINE TIMELINE (per cycle)")
    print("=" * 70 + Style.RESET_ALL)

    if not timeline:
        print("No cycles recorded.")
        return

    rows = []
    for row in timeline:
        stall = row.get("stall", "no")

        # Stall column in red if there is a stall
        if stall == "yes":
            stall_str = Fore.RED + "yes" + Style.RESET_ALL
        else:
            stall_str = "no"

        # Color events: green for correct, red for mis-pred, yellow for info
        event = row.get("event", "-") or "-"
        if "MIS-PRED" in event:
            event = Fore.RED + event + Style.RESET_ALL
        elif "CORRECT" in event:
            event = Fore.GREEN + event + Style.RESET_ALL
        elif event and event != "-":
            event = Fore.YELLOW + event + Style.RESET_ALL

        if "MIS-PRED" in event:
            event = Fore.RED + event + Style.RESET_ALL
        elif "CORRECT" in event:
            event = Fore.GREEN + event + Style.RESET_ALL
        elif event:
            event = Fore.YELLOW + event + Style.RESET_ALL

        rows.append([
            row["cycle"],
            row["IF"],
            row["ID"],
            row["EX"],
            row["MEM"],
            row["WB"],
            stall_str,
            event,
        ])

    print(
        tabulate(
            rows,
            headers=[
                "Cycle",
                "IF",
                "ID",
                "EX",
                "MEM",
                "WB",
                "Stall?",
                "Event",
            ],
            tablefmt="github",
        )
    )
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np

STAGES = ["IF", "ID", "EX", "MEM", "WB"]


def plot_pipeline_graph(timeline):
    """
    Ultra-Clear pipeline graph:
    - Heatmap with vivid colors
    - Smooth utilization curve
    - Large readable labels
    """

    if not timeline:
        print("[plot_pipeline_graph] Timeline is empty – run the CPU first.")
        return

    cycles = [row["cycle"] for row in timeline]
    n_cycles = len(cycles)

    # ===== BUILD HEATMAP MATRIX =====
    heat = np.zeros((len(STAGES), n_cycles), dtype=int)
    utilization = []

    for c_idx, row in enumerate(timeline):
        busy = 0
        for s_idx, stage in enumerate(STAGES):
            op = row.get(stage, ".")
            if op != ".":
                heat[s_idx, c_idx] = 1
                busy += 1
        utilization.append(busy)

    # ===== CUSTOM COLORS =====
    cmap = mcolors.LinearSegmentedColormap.from_list(
        "pipeline_colors",
        [
            (0.0, "#2e2e2e"),   # dark grey for idle
            (0.5, "#5ab4ff"),   # blue mid
            (1.0, "#00ff7f"),   # green bright busy
        ]
    )

    # ===== DRAW FIGURE =====
    plt.style.use("ggplot")
    fig = plt.figure(figsize=(15, 7))
    gs = fig.add_gridspec(2, 1, height_ratios=[3, 1])

    # ---------- 1) HEATMAP ----------
    ax1 = fig.add_subplot(gs[0])
    im = ax1.imshow(
        heat,
        aspect="auto",
        interpolation="nearest",
        cmap=cmap,
        origin="lower",
        extent=[cycles[0] - 0.5, cycles[-1] + 0.5, -0.5, len(STAGES) - 0.5]
    )

    ax1.set_yticks(range(len(STAGES)))
    ax1.set_yticklabels(STAGES, fontsize=12)
    ax1.set_title("Pipeline Stage Activity", fontsize=16, pad=10)
    ax1.set_ylabel("Stage", fontsize=12)

    ax1.grid(True, which="both", axis="x", linestyle="--", linewidth=0.4)

    # ---------- 2) UTILIZATION CURVE ----------
    ax2 = fig.add_subplot(gs[1])
    ax2.plot(
        cycles,
        utilization,
        marker="o",
        markersize=4,
        linewidth=2.5,
        color="#00e0ff",
        label="Active stages",
    )

    ax2.set_ylim(0, len(STAGES) + 0.5)
    ax2.set_xlabel("Cycle", fontsize=12)
    ax2.set_ylabel("Busy stages", fontsize=12)
    ax2.set_title("Pipeline Utilization", fontsize=14)
    ax2.grid(True, linestyle="--", linewidth=0.4)

    ax2.legend(fontsize=12)

    fig.tight_layout()
    plt.show()

