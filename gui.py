# gui.py
"""
Dark Dashboard GUI for CPU Pipeline Simulator
- Single-core + Multi-core
- Control panel on the left
- Registers as cards (R0..R7)
- Colored grid timeline (IF/ID/EX/MEM/WB)
- Performance cards at the bottom
"""

import tkinter as tk
import ttkbootstrap as tb
from ttkbootstrap.constants import *

from cpu_core import CPUState
from pipeline import PipelineCPU
from cache import CacheConfig
from multicore import MultiCoreSystem
from exporter import export_timeline_csv, export_performance_csv
from visualize import plot_pipeline_graph


# ---------------------------
# Sample programs (same idea as main)
# ---------------------------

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

PROGRAMS = {
    "Simple loop": PROGRAM_SIMPLE_LOOP,
    "Memory-heavy loop": PROGRAM_MEM_HEAVY,
    "Branch-heavy loop": PROGRAM_BRANCH_HEAVY,
}


# ===============================
# Main Dashboard GUI
# ===============================

class DashboardGUI:
    def __init__(self, root: tb.Window):
        self.root = root
        self.root.title("CPU Pipeline Simulator - Dark Dashboard")
        
        self.root.geometry("1200x720")

        # ---------- state ----------
        self.mode = tk.StringVar(value="single")       # "single" or "multi"
        self.program_name = tk.StringVar(value="Simple loop")
        self.cache_mode = tk.StringVar(value="small")  # "none" / "small" / "large"
        self.num_cores = tk.IntVar(value=2)
        self.selected_core_index = tk.IntVar(value=0)

        self.single_cpu: PipelineCPU | None = None
        self.multi_system: MultiCoreSystem | None = None

        # init CPU as single-core
        self._create_single_cpu()

        # build UI
        self._build_layout()
        self.update_views()

    # =========================
    # CPU / SYSTEM creation
    # =========================

    def _get_cache_config(self):
        mode = self.cache_mode.get()
        if mode == "none":
            return False, None
        elif mode == "large":
            cfg = CacheConfig(num_lines=8, line_size=4,
                            write_back=True, write_allocate=True)
            return True, cfg
        else:  # small
            cfg = CacheConfig(num_lines=4, line_size=4,
                            write_back=True, write_allocate=True)
            return True, cfg

    def _get_program_text(self) -> str:
        return PROGRAMS.get(self.program_name.get(), PROGRAM_SIMPLE_LOOP)

    def _create_single_cpu(self):
        use_cache, cache_cfg = self._get_cache_config()
        prog = self._get_program_text()

        state = CPUState(memory_size=256)
        cpu = PipelineCPU(
            state=state,
            use_cache=use_cache,
            cache_config=cache_cfg,
            verbose=False
        )
        cpu.load_program_from_string(prog)

        self.single_cpu = cpu
        self.multi_system = None

    def _create_multi_system(self):
        use_cache, cache_cfg = self._get_cache_config()
        n = max(2, int(self.num_cores.get() or 2))
        self.num_cores.set(n)

        system = MultiCoreSystem(
            num_cores=n,
            use_cache=use_cache,
            cache_config=cache_cfg,
            verbose=False
        )


        programs_per_core = [
            ("Simple loop", PROGRAM_SIMPLE_LOOP),
            ("Memory-heavy loop", PROGRAM_MEM_HEAVY),
            ("Branch-heavy loop", PROGRAM_BRANCH_HEAVY),
        ]

        for core_id in range(n):
            if core_id < len(programs_per_core):
                name, prog_text = programs_per_core[core_id]
            else:
                name, prog_text = programs_per_core[0]  # the remaining cores run the simple loop
            system.load_program_on_core(core_id, prog_text)

        self.multi_system = system
        self.single_cpu = None
        self.selected_core_index.set(0)


    # =========================
    # Layout
    # =========================

    def _build_layout(self):
        # main container
        main = tb.Frame(self.root)
        main.pack(fill=BOTH, expand=YES)

        main.columnconfigure(0, weight=0)   # controls
        main.columnconfigure(1, weight=1)   # display
        main.rowconfigure(0, weight=1)

        # ---------- Left: Control Panel ----------
        ctrl = tb.Frame(main, padding=10)
        ctrl.grid(row=0, column=0, sticky="nsw")
        ctrl.columnconfigure(0, weight=1)

        title = tb.Label(ctrl,
                        text="Control Panel",
                        font=("Segoe UI", 13, "bold"))
        title.grid(row=0, column=0, sticky="w", pady=(0, 8))

        # Program
        prog_frame = tb.Labelframe(ctrl, text="Program", padding=8)
        prog_frame.grid(row=1, column=0, sticky="ew", pady=4)
        prog_frame.columnconfigure(0, weight=1)

        tb.Label(prog_frame, text="Select program:").grid(row=0, column=0, sticky="w")
        prog_combo = tb.Combobox(
            prog_frame,
            textvariable=self.program_name,
            values=list(PROGRAMS.keys()),
            state="readonly",
            width=22
        )
        prog_combo.grid(row=1, column=0, sticky="ew", pady=3)

        # Cache
        cache_frame = tb.Labelframe(ctrl, text="Cache configuration", padding=8)
        cache_frame.grid(row=2, column=0, sticky="ew", pady=4)

        tb.Radiobutton(cache_frame, text="No cache",
                    variable=self.cache_mode, value="none").grid(row=0, column=0, sticky="w")
        tb.Radiobutton(cache_frame, text="Small cache (4x4)",
                    variable=self.cache_mode, value="small").grid(row=1, column=0, sticky="w")
        tb.Radiobutton(cache_frame, text="Large cache (8x4)",
                    variable=self.cache_mode, value="large").grid(row=2, column=0, sticky="w")

        # Mode
        mode_frame = tb.Labelframe(ctrl, text="Mode", padding=8)
        mode_frame.grid(row=3, column=0, sticky="ew", pady=4)

        tb.Radiobutton(mode_frame, text="Single-core",
                    variable=self.mode, value="single",
                    command=self._on_mode_change).grid(row=0, column=0, sticky="w")
        tb.Radiobutton(mode_frame, text="Multi-core",
                    variable=self.mode, value="multi",
                    command=self._on_mode_change).grid(row=1, column=0, sticky="w")

        tb.Label(mode_frame, text="Cores (if multi):").grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.core_spin = tb.Spinbox(
            mode_frame, from_=2, to=8,
            textvariable=self.num_cores,
            width=6
        )
        self.core_spin.grid(row=3, column=0, sticky="w")

        # Actions
        act_frame = tb.Labelframe(ctrl, text="Actions", padding=8)
        act_frame.grid(row=4, column=0, sticky="ew", pady=4)
        act_frame.columnconfigure(0, weight=1)

        tb.Button(act_frame, text="Apply / Reset",
                bootstyle=PRIMARY,
                command=self._on_reset).grid(row=0, column=0, sticky="ew", pady=2)
        tb.Button(act_frame, text="Step 1 cycle",
                bootstyle=INFO,
                command=self._on_step).grid(row=1, column=0, sticky="ew", pady=2)
        tb.Button(act_frame, text="Run until HALT",
                bootstyle=SUCCESS,
                command=self._on_run).grid(row=2, column=0, sticky="ew", pady=2)
        tb.Button(act_frame, text="Export CSV",
                bootstyle=SECONDARY,
                command=self._on_export).grid(row=3, column=0, sticky="ew", pady=2)
        tb.Button(act_frame, text="Show pipeline graph",
                bootstyle=(WARNING, OUTLINE),
                command=self._on_show_graph).grid(row=4, column=0, sticky="ew", pady=2)

        # info label
        self.info_label = tb.Label(
            ctrl,
            text="",
            justify=LEFT,
            font=("Segoe UI", 9)
        )
        self.info_label.grid(row=5, column=0, sticky="w", pady=(8, 0))

        # ---------- Right side: Display ----------
        disp = tb.Frame(main, padding=10)
        disp.grid(row=0, column=1, sticky="nsew")
        disp.columnconfigure(0, weight=1)
        disp.rowconfigure(1, weight=1)
        disp.rowconfigure(2, weight=2)
        disp.rowconfigure(3, weight=0)

        # top bar: selected core + perf
        top_bar = tb.Frame(disp)
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        top_bar.columnconfigure(0, weight=1)
        top_bar.columnconfigure(1, weight=1)

        self.core_select_label = tb.Label(top_bar, text="")
        self.core_select_label.grid(row=0, column=0, sticky="w")

        self.core_select = tb.Combobox(
            top_bar, state="readonly", width=10
        )
        self.core_select.grid(row=0, column=0, sticky="w", padx=(90, 0))
        self.core_select.bind("<<ComboboxSelected>>", self._on_core_change)

        self.perf_label = tb.Label(
            top_bar,
            text="Cycles: 0 | CPI: 0.000 | Stalls: 0 | Bubbles: 0",
            anchor="e"
        )
        self.perf_label.grid(row=0, column=1, sticky="e")

        # Registers cards
        regs_frame = tb.Labelframe(disp, text="Registers", padding=8)
        regs_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 5))
        regs_frame.columnconfigure((0, 1, 2, 3), weight=1)
        regs_frame.rowconfigure((0, 1), weight=1)

        self.register_cards: dict[str, tb.Label] = {}
        reg_names = [f"R{i}" for i in range(8)]
        for idx, name in enumerate(reg_names):
            r = idx // 4
            c = idx % 4
            # use a plain Frame without bootstyle so every version works
            card = tb.Frame(regs_frame, padding=6)
            card.grid(row=r, column=c, padx=4, pady=4, sticky="nsew")
            card.columnconfigure(0, weight=1)

            tb.Label(card, text=name,
                    font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w")

            val_label = tb.Label(card, text="0", font=("Consolas", 11))
            val_label.grid(row=1, column=0, sticky="e")

            self.register_cards[name] = val_label


        # Timeline grid (colored)
        time_frame = tb.Labelframe(disp, text="Pipeline timeline (last 15 cycles)", padding=5)
        time_frame.grid(row=2, column=0, sticky="nsew", pady=(0, 5))
        time_frame.rowconfigure(0, weight=1)
        time_frame.columnconfigure(0, weight=1)

        self.timeline_canvas = tk.Canvas(time_frame, highlightthickness=0)
        self.timeline_canvas.grid(row=0, column=0, sticky="nsew")

        # Performance cards
        perf_frame = tb.Frame(disp)
        perf_frame.grid(row=3, column=0, sticky="ew")
        perf_frame.columnconfigure((0, 1, 2, 3), weight=1)

        self.perf_cards = {}
        for idx, metric in enumerate(["Cycles", "CPI", "Stalls", "Bubbles"]):
            # plain Frame without bootstyle
            card = tb.Frame(perf_frame, padding=6)
            card.grid(row=0, column=idx, padx=4, pady=2, sticky="ew")
            tb.Label(card, text=metric,
                    font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w")
            val = tb.Label(card, text="-", font=("Consolas", 11))
            val.grid(row=1, column=0, sticky="e")
            self.perf_cards[metric] = val


    # =========================
    # Event handlers
    # =========================

    def _on_mode_change(self):
        # what actually runs when Apply / Reset is pressed
        pass

    def _on_reset(self):
        if self.mode.get() == "single":
            self._create_single_cpu()
        else:
            self._create_multi_system()
        self.update_views()

    def _on_step(self):
        if self.mode.get() == "single":
            if self.single_cpu and not getattr(self.single_cpu, "halted", False):
                self.single_cpu.step_cycle()
        else:
            if self.multi_system:
                self.multi_system.step_all()
        self.update_views()

    def _on_run(self):
        if self.mode.get() == "single":
            if self.single_cpu:
                self.single_cpu.run(max_cycles=1000)
        else:
            if self.multi_system:
                self.multi_system.run(max_cycles=1000)
        self.update_views()

    def _on_export(self):
        cpu = self._get_active_cpu()
        if cpu is None:
            print("[GUI] No CPU to export.")
            return
        export_timeline_csv(cpu.timeline, "timeline_gui.csv")
        export_performance_csv(cpu.perf, "performance_gui.csv")
        print("[GUI] Exported timeline_gui.csv and performance_gui.csv")

    def _on_show_graph(self):
        cpu = self._get_active_cpu()
        if cpu is None:
            print("[GUI] No CPU to plot.")
            return
        plot_pipeline_graph(cpu.timeline)

    def _on_core_change(self, event=None):
        idx = self.core_select.current()
        self.selected_core_index.set(idx)
        self.update_views()

    # =========================
    # Helpers
    # =========================

    def _get_active_cpu(self) -> PipelineCPU | None:
        if self.mode.get() == "single":
            return self.single_cpu
        if self.multi_system is None:
            return None
        idx = self.selected_core_index.get()
        if 0 <= idx < len(self.multi_system.cores):
            return self.multi_system.cores[idx]
        return None

    # =========================
    # Drawing / View update
    # =========================

    def update_views(self):
        # Left info text
        cache_text = {
            "none": "No cache",
            "small": "Small (4x4)",
            "large": "Large (8x4)",
        }[self.cache_mode.get()]

        if self.mode.get() == "single":
            mode_text = "Single-core"
            info = (
                f"Mode: {mode_text}\n"
                f"Program: {self.program_name.get()}\n"
                f"Cache: {cache_text}"
            )
        else:
            n = self.num_cores.get()
            mode_text = f"Multi-core ({n} cores)"
            info = (
                f"Mode: {mode_text}\n"
                f"Core 0: Simple loop\n"
                f"Core 1: Memory-heavy loop (if exists)\n"
                f"Core 2: Branch-heavy loop (if exists)\n"
                f"Other cores: Simple loop\n"
                f"Cache: {cache_text}"
            )

        self.info_label.config(text=info)


        # Core selector (for multi)
        if self.mode.get() == "multi" and self.multi_system is not None:
            n = self.num_cores.get()
            values = [f"Core {i}" for i in range(n)]
            self.core_select_label.config(text="Selected core:")
            self.core_select.configure(values=values, state="readonly")
            if self.selected_core_index.get() >= n:
                self.selected_core_index.set(0)
            self.core_select.current(self.selected_core_index.get())
        else:
            self.core_select_label.config(text="")
            self.core_select.set("")
            self.core_select.configure(state="disabled")

        cpu = self._get_active_cpu()
        if cpu is None:
            # clear displays
            for name in self.register_cards:
                self.register_cards[name].config(text="0")
            self.timeline_canvas.delete("all")
            self.perf_label.config(text="Cycles: - | CPI: - | Stalls: - | Bubbles: -")
            for k in self.perf_cards:
                self.perf_cards[k].config(text="-")
            return

        # update registers cards
        for name in self.register_cards:
            val = cpu.state.registers.get(name, 0)
            self.register_cards[name].config(text=str(val))

        # update timeline grid (colored)
        self._draw_timeline(cpu)

        # performance
        try:
            cycles = cpu.perf.total_cycles
            stalls = cpu.perf.stall_cycles
            bubbles = cpu.perf.bubbles_injected
            cpi_val = cpu.perf.cpi()
        except Exception:
            cycles = 0
            stalls = 0
            bubbles = 0
            cpi_val = 0.0

        self.perf_label.config(
            text=f"Cycles: {cycles} | CPI: {cpi_val:.3f} | Stalls: {stalls} | Bubbles: {bubbles}"
        )

        self.perf_cards["Cycles"].config(text=str(cycles))
        self.perf_cards["CPI"].config(text=f"{cpi_val:.3f}")
        self.perf_cards["Stalls"].config(text=str(stalls))
        self.perf_cards["Bubbles"].config(text=str(bubbles))

    def _draw_timeline(self, cpu: PipelineCPU):
        """
        Draw last N cycles as colored grid:
        Rows: IF, ID, EX, MEM, WB
        Columns: cycles
        """
        self.timeline_canvas.delete("all")

        rows = ["IF", "ID", "EX", "MEM", "WB"]
        last_cycles = cpu.timeline[-15:]  # last 15 cycles

        if not last_cycles:
            return

        col_width = 60
        row_height = 26
        margin_left = 60
        margin_top = 25

        # colors per stage
        stage_colors = {
            "IF":  "#1f77b4",
            "ID":  "#ff7f0e",
            "EX":  "#2ca02c",
            "MEM": "#d62728",
            "WB":  "#9467bd",
            "NOP": "#6c757d",
        }

        def cell_color(stage_name: str) -> str:
            if stage_name is None:
                return "#343a40"
            s = str(stage_name).upper()
            if s in stage_colors:
                return stage_colors[s]
            if "STALL" in s or "BUBBLE" in s:
                return "#ffc107" 
            if s.strip() in {".", ""}:
                return "#343a40"
            return "#495057"

        # canvas size
        width = margin_left + col_width * len(last_cycles) + 10
        height = margin_top + row_height * len(rows) + 10
        self.timeline_canvas.config(width=width, height=height)

        # row labels
        for r, name in enumerate(rows):
            y = margin_top + r * row_height + row_height / 2
            self.timeline_canvas.create_text(
                10, y, text=name, anchor="w",
                fill="#ced4da", font=("Consolas", 9, "bold")
            )

        # draw grid cells
        for c, row_data in enumerate(last_cycles):
            cycle_num = row_data.get("cycle", c)
            x0_col = margin_left + c * col_width
            x_center = x0_col + col_width / 2

            # cycle number at top
            self.timeline_canvas.create_text(
                x_center, 10,
                text=str(cycle_num),
                fill="#adb5bd",
                font=("Consolas", 8, "bold")
            )

            for r, stage_name in enumerate(rows):
                value = row_data.get(stage_name, "")
                y0 = margin_top + r * row_height
                x1 = x0_col + col_width - 4
                y1 = y0 + row_height - 4

                fill = cell_color(value)
                rect = self.timeline_canvas.create_rectangle(
                    x0_col, y0, x1, y1,
                    outline="#212529",
                    width=1,
                    fill=fill
                )

                # text inside the cell
                label_text = str(value) if value not in (None, "", ".") else ""
                self.timeline_canvas.create_text(
                    (x0_col + x1) / 2,
                    (y0 + y1) / 2,
                    text=label_text,
                    fill="white",
                    font=("Consolas", 8)
                )

    # ----------------------------


if __name__ == "__main__":
    
    app = tb.Window(themename="darkly")
    gui = DashboardGUI(app)
    app.mainloop()
