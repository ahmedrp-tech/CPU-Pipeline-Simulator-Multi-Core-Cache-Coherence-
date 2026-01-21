# coherence.py
"""
Simple MSI cache coherence manager (conceptual).

- We track, for each core and cache line, a state in {M, S, I}.
- on_load(core, addr)  -> BusRd if needed, update states.
- on_store(core, addr) -> BusRdX, invalidate other cores' lines.

This doesn't change correctness of memory (shared_memory handles data),
it only tracks coherence states + statistics, useful for analysis / GUI.
"""

from __future__ import annotations
from typing import List, Literal, Optional


MSIState = Literal["M", "S", "I"]


class CoherenceManagerMSI:
    def __init__(
        self,
        num_cores: int,
        memory_size: int,
        num_lines: int = 8,
        line_size: int = 4,
    ) -> None:
        self.num_cores = num_cores
        self.memory_size = memory_size
        self.num_lines = num_lines
        self.line_size = line_size

        # states[core_id][line_index] -> "M" / "S" / "I"
        self.states: List[List[MSIState]] = [
            ["I"] * num_lines for _ in range(num_cores)
        ]

        # simple statistics
        self.bus_rd_count = 0
        self.bus_rdx_count = 0
        self.invalidations_count = 0

    # ----------------- helpers -----------------

    def _line_index(self, addr: int) -> int:
        if addr < 0:
            addr = 0
        if addr >= self.memory_size:
            addr = self.memory_size - 1
        return (addr // self.line_size) % self.num_lines

    # ----------------- public API -----------------

    def on_load(self, core_id: int, addr: int) -> None:
        """
        Core wants to read 'addr'.
        If no other core owns the line, we simulate a BusRd.
        If some core has M, we downgrade it to S, and the requester gets S.
        If some core already has S, the requester just joins S.
        """
        line = self._line_index(addr)

        # check other cores
        other_has_M = any(
            cid != core_id and self.states[cid][line] == "M"
            for cid in range(self.num_cores)
        )
        other_has_S = any(
            cid != core_id and self.states[cid][line] == "S"
            for cid in range(self.num_cores)
        )

        if other_has_M or other_has_S:
            # line already cached somewhere
            if other_has_M:
                # downgrade others M -> S
                for cid in range(self.num_cores):
                    if self.states[cid][line] == "M":
                        self.states[cid][line] = "S"
            # requester gets S
            self.states[core_id][line] = "S"
        else:
            # no one has it -> BusRd from memory
            self.bus_rd_count += 1
            self.states[core_id][line] = "S"

    def on_store(self, core_id: int, addr: int) -> None:
        """
        Core wants to write 'addr'.
        We simulate a BusRdX:
        - Requester gets M
        - All other cores with S or M on that line go to I
        """
        line = self._line_index(addr)
        self.bus_rdx_count += 1

        # invalidate others
        for cid in range(self.num_cores):
            if cid == core_id:
                continue
            if self.states[cid][line] in ("S", "M"):
                self.states[cid][line] = "I"
                self.invalidations_count += 1

        # requester becomes Modified
        self.states[core_id][line] = "M"

    # ----------------- reporting -----------------

    def get_state_table(self) -> List[List[MSIState]]:
        """
        Returns a copy of states table [core][line].
        Useful for GUI.
        """
        return [row[:] for row in self.states]

    def summary(self) -> str:
        lines = [
            "=== Coherence (MSI) summary ===",
            f"BusRd events   : {self.bus_rd_count}",
            f"BusRdX events  : {self.bus_rdx_count}",
            f"Invalidations  : {self.invalidations_count}",
        ]
        return "\n".join(lines)

    def table_str(self) -> str:
        """
        Text table of MSI states (for CLI / debug).
        Rows = cores, cols = lines.
        """
        header = "Line : " + " ".join(f"{i:>2}" for i in range(self.num_lines))
        lines = [header]
        for cid in range(self.num_cores):
            row = f"C{cid:>2}  : " + " ".join(self.states[cid][i] for i in range(self.num_lines))
            lines.append(row)
        return "\n".join(lines)
