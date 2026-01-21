# hazards.py

from typing import List, Optional
from cpu_core import Instruction


# A shared NOP instruction to use as a bubble in the pipeline
NOP_INSTRUCTION = Instruction("NOP", [], "NOP")


def get_write_reg(instr: Instruction) -> Optional[str]:
    """
    Return the destination register that this instruction writes (if any).
    """
    op = instr.op
    args = instr.args

    if op in ("MOV", "ADD", "SUB", "LOAD"):
        if len(args) >= 1:
            dest = args[0].upper()
            if dest.startswith("R"):
                return dest
    # STORE, NOP, HALT, JMP, BEQ: no register write (for now)
    return None


def get_read_regs(instr: Instruction) -> List[str]:
    """
    Return a list of source registers that this instruction reads.
    """
    op = instr.op
    args = instr.args
    regs: List[str] = []

    if op == "MOV":
        if len(args) >= 2:
            src = args[1].upper()
            if src.startswith("R"):
                regs.append(src)

    elif op in ("ADD", "SUB"):
        # ADD dest, r1, r2
        if len(args) >= 3:
            r1 = args[1].upper()
            r2 = args[2].upper()
            if r1.startswith("R"):
                regs.append(r1)
            if r2.startswith("R"):
                regs.append(r2)

    elif op == "LOAD":
        # LOAD dest, addr  -> we treat addr as immediate for now
        pass

    elif op == "STORE":
        # STORE src, addr
        if len(args) >= 1:
            src = args[0].upper()
            if src.startswith("R"):
                regs.append(src)

    elif op == "BEQ":
        # BEQ r1, r2, target
        if len(args) >= 2:
            r1 = args[0].upper()
            r2 = args[1].upper()
            if r1.startswith("R"):
                regs.append(r1)
            if r2.startswith("R"):
                regs.append(r2)

    # NOP, HALT, JMP: no register reads that matter for hazards now
    return regs


def has_data_hazard(id_instr: Instruction,
                    ex_instr: Optional[Instruction],
                    mem_instr: Optional[Instruction]) -> bool:
    """
    Check if the instruction in ID has a RAW (read-after-write)
    hazard with instructions in EX or MEM.
    We assume no forwarding in this phase.
    """
    if id_instr is None:
        return False

    id_reads = get_read_regs(id_instr)

    # Ignore if ID reads nothing
    if not id_reads:
        return False

    # Check against EX
    if ex_instr is not None and ex_instr.op != "NOP":
        ex_dest = get_write_reg(ex_instr)
        if ex_dest is not None and ex_dest in id_reads:
            return True

    # Check against MEM
    if mem_instr is not None and mem_instr.op != "NOP":
        mem_dest = get_write_reg(mem_instr)
        if mem_dest is not None and mem_dest in id_reads:
            return True

    return False
