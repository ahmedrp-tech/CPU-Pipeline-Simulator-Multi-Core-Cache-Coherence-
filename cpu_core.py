# cpu_core.py

from typing import List, Dict, Optional


# ==============
# 1) Instruction
# ==============

class Instruction:

    def __init__(self, op: str, args: List[str], raw_line: str = ""):
        self.op = op.upper().strip()
        self.args = [a.strip() for a in args]
        self.raw_line = raw_line  

    def __repr__(self):
        return f"Instruction({self.op}, {self.args})"


# =================
# 2) CPU State Model
# =================

class CPUState:
    
    
    def __init__(self, num_registers: int = 8, memory_size: int = 256):
        # registers R0..R{n-1}
        self.registers: Dict[str, int] = {
            f"R{i}": 0 for i in range(num_registers)
        }

        # simple byte-addressable memory
        self.memory: List[int] = [0] * memory_size

        # Program Counter
        self.PC: int = 0

        # running flag
        self.running: bool = True

    def dump_registers(self):
        print("=== REGISTERS ===")
        for name, value in self.registers.items():
            print(f"{name}: {value}")
        print("=================")

    def dump_memory(self, start: int = 0, end: int = 32):
        print(f"=== MEMORY [{start}:{end}] ===")
        for addr in range(start, min(end, len(self.memory))):
            print(f"[{addr:03}] = {self.memory[addr]}")
        print("==============================")


# =======================
# 3) Simple Program Parser
# =======================

def parse_program(program_text: str) -> List[Instruction]:

    instructions: List[Instruction] = []

    for line in program_text.splitlines():
        raw = line.strip()
        if not raw:
            continue

        
        if ";" in raw:
            raw = raw.split(";", 1)[0].strip()
        if "#" in raw:
            raw = raw.split("#", 1)[0].strip()

        if not raw:
            continue

        
        parts = raw.replace(",", " ").split()
        if not parts:
            continue

        op = parts[0]
        args = parts[1:]

        instructions.append(Instruction(op, args, raw_line=line))

    return instructions


# =========================
# 4) Simple CPU (no pipeline)
# =========================

class SimpleCPU:


    def __init__(self, state: Optional[CPUState] = None):
        self.state = state if state is not None else CPUState()
        self.program: List[Instruction] = []

    def load_program_from_string(self, program_text: str):
        self.program = parse_program(program_text)
        self.state.PC = 0
        self.state.running = True
        print(f"Loaded {len(self.program)} instructions.")

    # ========= helpers على الـ registers =========

    def get_reg(self, name: str) -> int:
        return self.state.registers[name.upper()]

    def set_reg(self, name: str, value: int):
        self.state.registers[name.upper()] = int(value)



    def execute_instruction(self, instr: Instruction):
        op = instr.op
        args = instr.args

        
        next_pc = self.state.PC + 1

        if op == "MOV":
            # MOV R1, 10  أو MOV R1, R2
            dest = args[0]
            src = args[1]
            if src.upper().startswith("R"):
                value = self.get_reg(src)
            else:
                value = int(src)
            self.set_reg(dest, value)

        elif op == "ADD":
            # ADD R1, R2, R3   => R1 = R2 + R3
            dest, r1, r2 = args
            v1 = self.get_reg(r1)
            v2 = self.get_reg(r2)
            self.set_reg(dest, v1 + v2)

        elif op == "SUB":
            # SUB R1, R2, R3   => R1 = R2 - R3
            dest, r1, r2 = args
            v1 = self.get_reg(r1)
            v2 = self.get_reg(r2)
            self.set_reg(dest, v1 - v2)

        elif op == "LOAD":
            # LOAD R1, 100
            dest = args[0]
            addr = int(args[1])
            if 0 <= addr < len(self.state.memory):
                self.set_reg(dest, self.state.memory[addr])
            else:
                print(f"Memory read out of range: {addr}")

        elif op == "STORE":
            # STORE R1, 100
            src = args[0]
            addr = int(args[1])
            value = self.get_reg(src)
            if 0 <= addr < len(self.state.memory):
                self.state.memory[addr] = value
            else:
                print(f"Memory write out of range: {addr}")

        elif op == "JMP":
            
            target = int(args[0])
            next_pc = target

        elif op == "BEQ":
            # BEQ R1, R2, 7
            r1, r2, target = args
            v1 = self.get_reg(r1)
            v2 = self.get_reg(r2)
            if v1 == v2:
                next_pc = int(target)

        elif op == "NOP":
            
            pass

        elif op == "HALT":
            self.state.running = False
            print("HALT encountered. Stopping CPU.")

        else:
            print(f"Unknown instruction: {op}")

        
        self.state.PC = next_pc

    # ============= step & run =============

    def step(self):
    
        if not self.state.running:
            print("CPU halted.")
            return

        if self.state.PC < 0 or self.state.PC >= len(self.program):
            print("PC out of range, halting CPU.")
            self.state.running = False
            return

        instr = self.program[self.state.PC]
        print(f"PC={self.state.PC} | Executing: {instr.raw_line.strip()}")
        self.execute_instruction(instr)

    def run(self, max_steps: int = 1000):
        
        steps = 0
        while self.state.running and steps < max_steps:
            self.step()
            steps += 1

        print(f"Program finished after {steps} steps.")
