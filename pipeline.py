# pipeline.py
"""
Simple 5-stage pipelined CPU:
- Stages: IF, ID, EX, MEM, WB
- Instructions: MOV, ADD, SUB, LOAD, STORE, BEQ, JMP, HALT
- Timeline tracking for each cycle (for CSV/GUI/plots)
- Basic performance stats (cycles, committed instructions, stalls, bubbles)
- Optional cache usage via CacheConfig
- Optional coherence_notifier(core_id, op, addr) for multi-core coherence (MSI)
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Dict, List

from cache import CacheConfig
from cpu_core import CPUState


# =========================
# Instruction model
# =========================

@dataclass
class Instruction:
    op: str
    rd: Optional[str] = None
    rs: Optional[str] = None
    rt: Optional[str] = None
    imm: Optional[int] = None
    addr: Optional[int] = None
    target: Optional[int] = None
    raw: str = ""  # original text for debug

    def short(self) -> str:
        """Short label for timeline."""
        if self.op == "NOP":
            return "NOP"
        if self.op == "HALT":
            return "HALT"
        return self.op



# =========================
# Performance stats
# =========================
@dataclass
class PerfStats:
    total_cycles: int = 0
    committed_instructions: int = 0   # the name the rest of the files use
    stall_cycles: int = 0
    bubbles_injected: int = 0

    def cpi(self) -> float:
        if self.committed_instructions <= 0:
            return 0.0
        return self.total_cycles / float(self.committed_instructions)


# =========================
# Pipeline CPU
# =========================

class PipelineCPU:
    def __init__(
        self,
        state: Optional[CPUState] = None,
        use_cache: bool = False,
        cache_config: Optional[CacheConfig] = None,
        verbose: bool = False,
    ) -> None:
        self.state = state or CPUState(memory_size=256)
        self.use_cache = use_cache
        self.cache_config = cache_config
        self.verbose = verbose

        # program as list of Instruction
        self.program: List[Instruction] = []
        self.program_loaded = False

        # pipeline registers (each is either dict or None)
        self.if_id: Optional[Dict] = None
        self.id_ex: Optional[Dict] = None
        self.ex_mem: Optional[Dict] = None
        self.mem_wb: Optional[Dict] = None

        self.cycle: int = 0
        self.timeline: List[Dict] = []

        self.perf = PerfStats()
        self.halted: bool = False
        self.halt_seen: bool = False  # HALT fetched
        self.halt_committed: bool = False  # HALT reached WB

        # for multi-core / coherence
        self.core_id: int = 0
        self.coherence_notifier = None  # callback: (op, addr)
        self.branch_count = 0
        self.mispred_count = 0

        # simple cache stub (optional)
        self._init_cache()

    # ----------------------------
    # Cache hook (simple)
    # ----------------------------
    def _init_cache(self):
        
        
        self.cache = None

    def _read_memory(self, addr: int) -> int:
        addr = max(0, min(addr, len(self.state.memory) - 1))
        if self.coherence_notifier is not None:
            self.coherence_notifier("load", addr)
        return self.state.memory[addr]

    def _write_memory(self, addr: int, value: int) -> None:
        addr = max(0, min(addr, len(self.state.memory) - 1))
        self.state.memory[addr] = value & 0xFFFFFFFF
        if self.coherence_notifier is not None:
            self.coherence_notifier("store", addr)

    # ----------------------------
    # Program loading
    # ----------------------------

    def load_program_from_string(self, text: str) -> None:
        """
        Parse simple assembly-like text into instructions.
        Supported syntax:
        MOV R1, 5
        MOV R1, R2
        ADD R1, R2, R3
        SUB R1, R2, R3
        LOAD R1, 100
        STORE R1, 100
        BEQ R1, R2, 10
        JMP 4
        HALT
        """
        lines = text.strip().splitlines()
        program: List[Instruction] = []

        for line in lines:
            raw = line.strip()
            if not raw or raw.startswith(";") or raw.startswith("#"):
                continue
            # remove comments
            if ";" in raw:
                raw = raw.split(";", 1)[0].strip()
            if "#" in raw:
                raw = raw.split("#", 1)[0].strip()
            if not raw:
                continue

            parts = raw.replace(",", " ").split()
            op = parts[0].upper()

            instr = Instruction(op="NOP", raw=raw)

            if op == "HALT":
                instr = Instruction(op="HALT", raw=raw)

            elif op == "MOV":
                # MOV rd, imm or rd, rs
                rd = parts[1].upper()
                src = parts[2].upper()
                if src.startswith("R"):
                    instr = Instruction(op="MOV", rd=rd, rs=src, raw=raw)
                else:
                    instr = Instruction(op="MOV", rd=rd, imm=int(src), raw=raw)

            elif op in ("ADD", "SUB"):
                # ADD rd, rs, rt
                rd = parts[1].upper()
                rs = parts[2].upper()
                rt = parts[3].upper()
                instr = Instruction(op=op, rd=rd, rs=rs, rt=rt, raw=raw)

            elif op == "LOAD":
                # LOAD rd, addr
                rd = parts[1].upper()
                addr = int(parts[2])
                instr = Instruction(op="LOAD", rd=rd, addr=addr, raw=raw)

            elif op == "STORE":
                # STORE rs, addr
                rs = parts[1].upper()
                addr = int(parts[2])
                instr = Instruction(op="STORE", rs=rs, addr=addr, raw=raw)

            elif op == "BEQ":
                # BEQ rs, rt, target_index
                rs = parts[1].upper()
                rt = parts[2].upper()
                target = int(parts[3])
                instr = Instruction(op="BEQ", rs=rs, rt=rt, target=target, raw=raw)

            elif op == "JMP":
                target = int(parts[1])
                instr = Instruction(op="JMP", target=target, raw=raw)

            else:
                # NOP or unknown -> treat as NOP
                instr = Instruction(op="NOP", raw=raw)

            program.append(instr)

        self.program = program
        self.program_loaded = True
        self.state.pc = 0
        self.if_id = self.id_ex = self.ex_mem = self.mem_wb = None
        self.cycle = 0
        self.timeline = []
        self.perf = PerfStats()
        self.halted = False
        self.halt_seen = False
        self.halt_committed = False

    # ----------------------------
    # Top-level stepping & running
    # ----------------------------

    def run(self, max_cycles: int = 1000) -> None:
        while not self.halted and self.cycle < max_cycles:
            self.step_cycle()

    def step_cycle(self) -> None:
        if not self.program_loaded:
            return
        if self.halted:
            return

        self.cycle += 1
        self.perf.total_cycles += 1

        timeline_entry = {
            "cycle": self.cycle,
            "IF": ".",
            "ID": ".",
            "EX": ".",
            "MEM": ".",
            "WB": ".",
            "stall": "no",
            "event": "-", 
        }

        # ---------------- WB stage ----------------
        if self.mem_wb is not None:
            instr: Instruction = self.mem_wb["instr"]
            if instr.op not in ("NOP",):
                if instr.op != "HALT":
                    self.perf.committed_instructions += 1
                else:
                    self.halt_committed = True
            timeline_entry["WB"] = instr.short()
        else:
            timeline_entry["WB"] = "."

        # ---------------- MEM stage ----------------
        next_mem_wb = None
        if self.ex_mem is not None:
            instr: Instruction = self.ex_mem["instr"]
            timeline_entry["MEM"] = instr.short()

            # perform memory access if needed
            if instr.op == "LOAD":
                addr = self.ex_mem["addr"]
                val = self._read_memory(addr)
                self.ex_mem["value"] = val
            elif instr.op == "STORE":
                addr = self.ex_mem["addr"]
                val = self.ex_mem["value"]
                self._write_memory(addr, val)

            next_mem_wb = self.ex_mem
        else:
            timeline_entry["MEM"] = "."

        # ---------------- EX stage ----------------
        next_ex_mem = None
        branch_taken = False
        branch_target = None

        if self.id_ex is not None:
            instr: Instruction = self.id_ex["instr"]
            timeline_entry["EX"] = instr.short()

            if instr.op == "ADD":
                v = self.state.registers.get(instr.rs, 0) + self.state.registers.get(instr.rt, 0)
                self.id_ex["alu_result"] = v & 0xFFFFFFFF

            elif instr.op == "SUB":
                v = self.state.registers.get(instr.rs, 0) - self.state.registers.get(instr.rt, 0)
                self.id_ex["alu_result"] = v & 0xFFFFFFFF

            elif instr.op == "LOAD":
                addr = instr.addr or 0
                self.id_ex["addr"] = addr

            elif instr.op == "STORE":
                addr = instr.addr or 0
                val = self.state.registers.get(instr.rs, 0)
                self.id_ex["addr"] = addr
                self.id_ex["value"] = val

            elif instr.op == "MOV":
                if instr.imm is not None:
                    self.id_ex["alu_result"] = instr.imm
                elif instr.rs is not None:
                    self.id_ex["alu_result"] = self.state.registers.get(instr.rs, 0)

            elif instr.op == "BEQ":
                rs_val = self.state.registers.get(instr.rs, 0)
                rt_val = self.state.registers.get(instr.rt, 0)
                if rs_val == rt_val:
                    branch_taken = True
                    branch_target = instr.target
                    timeline_entry["event"] = "branch_taken"

            elif instr.op == "JMP":
                branch_taken = True
                branch_target = instr.target
                timeline_entry["event"] = "jump"

            next_ex_mem = self.id_ex
        else:
            timeline_entry["EX"] = "."

        
        # ---------------- ID stage ----------------
        next_id_ex = None
        stall_in_this_cycle = False

        if self.if_id is not None:
            instr: Instruction = self.if_id["instr"]
            timeline_entry["ID"] = instr.short()

            # does this instruction actually read rs/rt?
            needs_rs = instr.rs and instr.op not in ("STORE", "JMP", "HALT", "NOP")
            needs_rt = instr.rt and instr.op in ("ADD", "SUB", "BEQ")

            def will_write_reg(stage_dict: Optional[Dict]) -> Optional[str]:
                if stage_dict is None:
                    return None
                st_instr: Instruction = stage_dict["instr"]
                if st_instr.op in ("ADD", "SUB", "MOV", "LOAD"):
                    return st_instr.rd
                return None

            hazard_regs = []
            write_ex = will_write_reg(self.id_ex)
            write_mem = will_write_reg(self.ex_mem)

            read_regs = []
            if needs_rs:
                read_regs.append(instr.rs)
            if needs_rt:
                read_regs.append(instr.rt)

            for rr in read_regs:
                if rr is None:
                    continue
                if rr == write_ex or rr == write_mem:
                    hazard_regs.append(rr)

            if hazard_regs:
                
                stall_in_this_cycle = True
                self.perf.stall_cycles += 1
                self.perf.bubbles_injected += 1

                timeline_entry["stall"] = "yes"
                timeline_entry["event"] = "data_hazard"

                next_id_ex = {"instr": Instruction(op="NOP", raw="NOP")}
            else:
                
                next_id_ex = {"instr": instr}
        else:
            
            timeline_entry["ID"] = "."
            next_id_ex = None




        # ---------------- IF stage ----------------
        next_if_id = None
        fetched_instr: Optional[Instruction] = None

        if not self.halt_seen:
            pc = self.state.pc
            if 0 <= pc < len(self.program):
                fetched_instr = self.program[pc]
                timeline_entry["IF"] = fetched_instr.short()
                self.state.pc += 1
                if fetched_instr.op == "HALT":
                    self.halt_seen = True
            else:
                fetched_instr = Instruction(op="NOP", raw="NOP")
                timeline_entry["IF"] = "NOP"
        else:
            # after HALT fetched, no more fetch
            fetched_instr = None
            timeline_entry["IF"] = "."

        if fetched_instr is not None:
            next_if_id = {"instr": fetched_instr}

        # ---------------- Branch handling ----------------
        if branch_taken and branch_target is not None:
            # update PC
            self.state.pc = branch_target
            # flush instruction that was fetched in this cycle
            next_if_id = None
            # we can consider these bubbles
            self.perf.bubbles_injected += 1

        # ---------------- Write-back register updates ----------------
        # (using mem_wb which holds completed stage)
        if next_mem_wb is not None:
            instr: Instruction = next_mem_wb["instr"]
            if instr.op == "ADD":
                rd = instr.rd
                if rd:
                    self.state.registers[rd] = next_mem_wb.get("alu_result", 0)
            elif instr.op == "SUB":
                rd = instr.rd
                if rd:
                    self.state.registers[rd] = next_mem_wb.get("alu_result", 0)
            elif instr.op == "MOV":
                rd = instr.rd
                if rd:
                    self.state.registers[rd] = next_mem_wb.get("alu_result", 0)
            elif instr.op == "LOAD":
                rd = instr.rd
                if rd:
                    self.state.registers[rd] = next_mem_wb.get("value", 0)
            # STORE already wrote in MEM
            # BEQ/JMP/HALT no register write

        # ---------------- Advance pipeline registers ----------------
        self.mem_wb = next_mem_wb
        self.ex_mem = next_ex_mem
        self.id_ex = next_id_ex
        self.if_id = next_if_id

        # ---------------- Check if completely halted ----------------
        if self.halt_committed:
            empty = (self.if_id is None and
                    self.id_ex is None and
                    self.ex_mem is None and
                    self.mem_wb is None)
            if empty:
                self.halted = True
            if stall_in_this_cycle:
                timeline_entry["stall"] = "yes"

        # ---------------- Save timeline entry ----------------
        self.timeline.append(timeline_entry)

        if self.verbose:
            self._debug_print_cycle(timeline_entry, stall_in_this_cycle)

    # ----------------------------
    # Debug helper
    # ----------------------------

    def _debug_print_cycle(self, timeline_entry: Dict, stalled: bool) -> None:
        line = (
            f"Cycle {timeline_entry['cycle']:3d}: "
            f"IF={timeline_entry['IF']:<5} "
            f"ID={timeline_entry['ID']:<5} "
            f"EX={timeline_entry['EX']:<5} "
            f"MEM={timeline_entry['MEM']:<5} "
            f"WB={timeline_entry['WB']:<5}"
        )
        if stalled:
            line += "  [STALL]"
        print(line)
