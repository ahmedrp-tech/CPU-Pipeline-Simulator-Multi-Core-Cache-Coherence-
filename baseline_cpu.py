# baseline_cpu.py


from cpu_core import CPUState, parse_program, Instruction


class BaselineCPU:
    def __init__(self, state: CPUState, verbose: bool = False):
        self.state = state
        self.verbose = verbose
        self.program = []      # type: list[Instruction]
        self.pc = 0
        self.total_cycles = 0
        self.halted = False

    def load_program_from_string(self, program_text: str):
        """Parse the program text into a list of Instruction objects."""
        self.program = parse_program(program_text)
        self.pc = 0
        self.total_cycles = 0
        self.halted = False

    def _get_val(self, token: str) -> int:
        """Return value from register or immediate."""
        t = token.strip().upper()
        if t.startswith("R"):
            return self.state.registers[t]
        return int(t)

    def step(self):
        """Execute exactly one instruction (1 cycle)."""
        if self.halted:
            return

        if self.pc < 0 or self.pc >= len(self.program):
            # Out of range => treat as HALT
            self.halted = True
            return

        instr = self.program[self.pc]
        op = instr.op.upper()
        args = instr.args

        if self.verbose:
            print(f"[cycle {self.total_cycles}] PC={self.pc} EXEC: {op} {args}")

        if op == "MOV":
            dest, src = args
            val = self._get_val(src)
            self.state.registers[dest.upper()] = val
            self.pc += 1

        elif op == "ADD":
            dest, r1, r2 = args
            v1 = self._get_val(r1)
            v2 = self._get_val(r2)
            self.state.registers[dest.upper()] = v1 + v2
            self.pc += 1

        elif op == "SUB":
            dest, r1, r2 = args
            v1 = self._get_val(r1)
            v2 = self._get_val(r2)
            self.state.registers[dest.upper()] = v1 - v2
            self.pc += 1

        elif op == "LOAD":
            dest, addr = args
            addr_int = int(addr)
            if 0 <= addr_int < len(self.state.memory):
                val = self.state.memory[addr_int]
            else:
                val = 0
            self.state.registers[dest.upper()] = val
            self.pc += 1

        elif op == "STORE":
            src, addr = args
            addr_int = int(addr)
            if 0 <= addr_int < len(self.state.memory):
                self.state.memory[addr_int] = self.state.registers[src.upper()]
            self.pc += 1

        elif op == "JMP":
            target = int(args[0])
            self.pc = target

        elif op == "BEQ":
            r1, r2, target = args
            v1 = self.state.registers[r1.upper()]
            v2 = self.state.registers[r2.upper()]
            if v1 == v2:
                self.pc = int(target)
            else:
                self.pc += 1

        elif op == "HALT":
            self.halted = True

        else:
            # Unknown op -> skip
            self.pc += 1

        self.total_cycles += 1

    def run(self, max_cycles: int = 1000):
        while not self.halted and self.total_cycles < max_cycles:
            self.step()
