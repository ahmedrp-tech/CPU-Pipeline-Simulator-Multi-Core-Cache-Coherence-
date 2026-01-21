# multicore.py
"""
Multi-core system for the CPU pipeline simulator.

- Each core = one PipelineCPU (same as single-core).
- All cores share ONE physical memory array (shared_memory).
- Simple round-robin scheduler to step all cores together.
- Optional MSI coherence manager that tracks per-core cache line states
(for analysis/GUI, doesn't change functional correctness of memory).
"""

from __future__ import annotations
from typing import List, Optional

from cpu_core import CPUState
from pipeline import PipelineCPU
from cache import CacheConfig
from coherence import CoherenceManagerMSI


class CoreTask:
    """
    Simple wrapper to label which program runs on each core.
    """
    def __init__(self, name: str, program_text: str):
        self.name = name
        self.program_text = program_text


class MultiCoreSystem:
    def __init__(
        self,
        num_cores: int,
        use_cache: bool = True,
        cache_config: Optional[CacheConfig] = None,
        memory_size: int = 256,
        enable_coherence: bool = True,
        verbose: bool = False,
    ) -> None:
        if num_cores < 2:
            raise ValueError("MultiCoreSystem requires at least 2 cores.")

        self.num_cores = num_cores
        self.use_cache = use_cache
        self.cache_config = cache_config
        self.memory_size = memory_size
        self.verbose = verbose

        # -------- Shared memory --------
        
        self.shared_memory: List[int] = [0] * memory_size

        # list of PipelineCPU objects
        self.cores: List[PipelineCPU] = []

        
        self.core_tasks: List[Optional[CoreTask]] = [None] * num_cores

        # Coherence manager (MSI) – optional
        self.enable_coherence = enable_coherence and use_cache
        self.coherence: Optional[CoherenceManagerMSI] = None
        if self.enable_coherence:
            self.coherence = CoherenceManagerMSI(
                num_cores=num_cores,
                memory_size=memory_size,
                num_lines=8,
                line_size=4,
            )

        self._build_cores()

    # ---------------------------------------------------------------------
    # Internal helpers
    # ---------------------------------------------------------------------

    def _build_cores(self) -> None:
        """Create cores and attach them to shared memory + coherence hooks."""
        self.cores.clear()

        for core_id in range(self.num_cores):
            
            state = CPUState(memory_size=self.memory_size)
            state.memory = self.shared_memory

            cpu = PipelineCPU(
                state=state,
                use_cache=self.use_cache,
                cache_config=self.cache_config,
                verbose=self.verbose,
            )

        
            cpu.core_id = core_id

            
            cpu.coherence_notifier = (
                lambda op, addr, cid=core_id: self.notify_memory_access(cid, op, addr)
            )

            self.cores.append(cpu)

        if self.verbose:
            print(f"[MultiCore] Built {self.num_cores} cores with shared memory.")

    # ---------------------------------------------------------------------
    # Public API
    # ---------------------------------------------------------------------

    def reset(self) -> None:
        
        self.shared_memory = [0] * self.memory_size
        self.core_tasks = [None] * self.num_cores

        if self.enable_coherence and self.coherence is not None:
            self.coherence = CoherenceManagerMSI(
                num_cores=self.num_cores,
                memory_size=self.memory_size,
                num_lines=self.coherence.num_lines,
                line_size=self.coherence.line_size,
            )

        self._build_cores()

    def load_program_on_core(self, core_id: int, program_text: str, name: str = "") -> None:
        
        if not (0 <= core_id < self.num_cores):
            raise IndexError("Invalid core_id")

        cpu = self.cores[core_id]
        cpu.load_program_from_string(program_text)

        if not name:
            name = f"Program@Core{core_id}"

        self.core_tasks[core_id] = CoreTask(name=name, program_text=program_text)

        if self.verbose:
            print(f"[MultiCore] Loaded program on core {core_id}: {name}")

    def load_program_on_all_cores(self, program_text: str, base_name: str = "Program") -> None:
    
        for cid in range(self.num_cores):
            self.load_program_on_core(cid, program_text, name=f"{base_name}_core{cid}")

    # ---------------------------------------------------------------------
    # Coherence hook
    # ---------------------------------------------------------------------

    def notify_memory_access(self, core_id: int, op: str, addr: int) -> None:
    
        if not self.enable_coherence or self.coherence is None:
            return

        if op == "load":
            self.coherence.on_load(core_id, addr)
        elif op == "store":
            self.coherence.on_store(core_id, addr)

    # ---------------------------------------------------------------------
    # Execution / Scheduler
    # ---------------------------------------------------------------------

    def _all_halted(self) -> bool:
        return all(getattr(core, "halted", False) for core in self.cores)

    def step_all(self) -> None:
    
        for core_id, core in enumerate(self.cores):
            if not getattr(core, "halted", False):
                core.step_cycle()
        

    def run(self, max_cycles: int = 1000) -> None:

        for cycle in range(max_cycles):
            if self._all_halted():
                if self.verbose:
                    print(f"[MultiCore] All cores halted after {cycle} cycles.")
                break

            self.step_all()

            if self.verbose:
                active = sum(not getattr(c, "halted", False) for c in self.cores)
                print(f"[MultiCore] Cycle {cycle+1}: active cores = {active}")

    # ---------------------------------------------------------------------
    # Debug / reporting helpers
    # ---------------------------------------------------------------------

    def core_state_summary(self, core_id: int) -> str:
        
        if not (0 <= core_id < len(self.cores)):
            return f"Core {core_id}: <invalid>"

        core = self.cores[core_id]
        regs = core.state.registers

        lines = [f"=== Core {core_id} state ==="]
        task = self.core_tasks[core_id]
        if task is not None:
            lines.append(f"Task: {task.name}")
        lines.append("")
        for r in sorted(regs.keys()):
            lines.append(f"{r}: {regs[r]}")
        return "\n".join(lines)

    def print_all_cores_state(self) -> None:
        for cid in range(self.num_cores):
            print(self.core_state_summary(cid))
            print()

    def global_performance_summary(self) -> str:

        total_cycles = 0
        total_stalls = 0
        total_bubbles = 0

        for core in self.cores:
            if hasattr(core, "perf"):
                total_cycles = max(total_cycles, core.perf.total_cycles)
                total_stalls += core.perf.stall_cycles
                total_bubbles += core.perf.bubbles_injected

        lines = [
            "=== Multi-core performance summary ===",
            f"System cycles (max over cores): {total_cycles}",
            f"Total stall cycles (sum)      : {total_stalls}",
            f"Total bubbles (sum)          : {total_bubbles}",
        ]

        # لو coherence شغال، ضيف summary بتاعة MSI
        if self.enable_coherence and self.coherence is not None:
            lines.append("")
            lines.append(self.coherence.summary())

        return "\n".join(lines)

    def print_coherence_table(self) -> None:
    
        if not self.enable_coherence or self.coherence is None:
            print("[MultiCore] Coherence disabled.")
            return

        print(self.coherence.table_str())
        print()
