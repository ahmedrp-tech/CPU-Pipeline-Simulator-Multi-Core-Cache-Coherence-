# exporter.py

from pathlib import Path
import csv

# Always use the folder of this file as base directory
BASE_DIR = Path(__file__).parent


def export_timeline_csv(timeline, filename="timeline.csv"):
    """
    Export pipeline timeline to CSV in the project folder.
    Each entry in timeline is a dict (cycle, IF, ID, EX, MEM, WB, stall, event, ...).
    """
    if not timeline:
        print("No timeline available to export.")
        return

    # Automatically get all keys from first entry (safer & flexible)
    keys = list(timeline[0].keys())
    out_path = BASE_DIR / filename

    with out_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        for entry in timeline:
            writer.writerow(entry)

    print(f"[OK] Timeline exported to {out_path.name}")


def export_performance_csv(perf, filename="performance.csv"):
    """
    Export performance statistics (cycles, CPI, stalls, bubbles) to CSV
    in the project folder.
    """
    out_path = BASE_DIR / filename

    with out_path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Metric", "Value"])
        writer.writerow(["Total Cycles", perf.total_cycles])
        writer.writerow(["Committed Instructions", perf.committed_instructions])
        writer.writerow(["Stall Cycles", perf.stall_cycles])
        writer.writerow(["Bubbles Injected", perf.bubbles_injected])
        writer.writerow(["CPI", perf.cpi()])

    print(f"[OK] Performance exported to {out_path.name}")
