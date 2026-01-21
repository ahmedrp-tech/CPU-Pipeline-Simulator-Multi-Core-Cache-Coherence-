# performance.py

from dataclasses import dataclass
from typing import Any
from colorama import Fore, Style, init

init(autoreset=True)


@dataclass
class PerformanceStats:
    total_cycles: int = 0
    committed_instructions: int = 0
    stall_cycles: int = 0
    bubbles_injected: int = 0

    def cpi(self) -> float:
        if self.committed_instructions == 0:
            return 0.0
        return self.total_cycles / self.committed_instructions


def _bar(percent: float, width: int = 20) -> str:
    """Return a small ASCII progress bar for a percentage."""
    if percent < 0:
        percent = 0.0
    if percent > 1:
        percent = 1.0
    filled = int(percent * width)
    return "[" + "#" * filled + "-" * (width - filled) + "]"


def print_performance_report(cpu: Any):
    """
    Pretty performance dashboard:
    - cycles, CPI, stalls
    - branch stats with accuracy bar
    - cache stats with hit-rate bar
    """
    perf: PerformanceStats = cpu.perf

    print("\n" + "=" * 60)
    print(Fore.CYAN + Style.BRIGHT + "           PERFORMANCE REPORT")
    print("=" * 60 + Style.RESET_ALL)

    # Core metrics
    print(Fore.YELLOW + "-- Core metrics --" + Style.RESET_ALL)
    print(f"Total cycles            : {perf.total_cycles}")
    print(f"Committed instructions  : {perf.committed_instructions}")
    print(f"Stall cycles (data haz) : {perf.stall_cycles}")
    print(f"Bubbles injected        : {perf.bubbles_injected}")
    print(f"CPI                     : {perf.cpi():.3f}")

    # Branch stats
    print("\n" + Fore.YELLOW + "-- Branch stats --" + Style.RESET_ALL)
    if getattr(cpu, "branch_count", 0) > 0:
        bc = cpu.branch_count
        bm = cpu.branch_mispredictions
        acc = 1.0 - (bm / bc)
        acc_percent = acc * 100.0

        color = Fore.GREEN if acc >= 0.7 else (Fore.YELLOW if acc >= 0.4 else Fore.RED)

        print(f"Branches               : {bc}")
        print(f"Mispredictions         : {bm}")
        print(
            f"Accuracy               : "
            f"{color}{acc_percent:5.2f}% {Style.RESET_ALL}{_bar(acc)}"
        )
    else:
        print("No branches executed.")

    # Cache stats
    print("\n" + Fore.YELLOW + "-- Cache stats --" + Style.RESET_ALL)
    cache = getattr(cpu, "cache", None)
    if cache is not None:
        stats = cache.get_stats()
        total_accesses = stats["total_accesses"]
        if total_accesses > 0:
            overall = stats["overall_hit_rate"]
            overall_percent = overall * 100.0
            color = Fore.GREEN if overall >= 0.8 else (Fore.YELLOW if overall >= 0.5 else Fore.RED)

            print(f"Total accesses         : {total_accesses}")
            print(
                f"Overall hit rate       : "
                f"{color}{overall_percent:5.2f}% {Style.RESET_ALL}{_bar(overall)}"
            )
            print(f"Read hit rate          : {stats['read_hit_rate'] * 100:.2f}%")
            print(f"Write hit rate         : {stats['write_hit_rate'] * 100:.2f}%")
        else:
            print("No memory accesses (no LOAD/STORE).")
    else:
        print("No cache used.")

    print("=" * 60)
