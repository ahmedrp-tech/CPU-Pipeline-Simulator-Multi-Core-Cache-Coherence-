# accelerator.py

from dataclasses import dataclass
from typing import List, Tuple, Dict, Any


@dataclass
class AcceleratorConfig:
    """
    Configuration of the simple accelerator.
    - lanes:     how many elements can be processed in parallel
    - op_latency: base latency (in cycles) per vector operation
    """
    lanes: int = 4
    op_latency: int = 1


@dataclass
class AcceleratorStats:
    total_ops: int = 0
    total_cycles: int = 0

    def avg_cycles_per_op(self) -> float:
        if self.total_ops == 0:
            return 0.0
        return self.total_cycles / self.total_ops


class Accelerator:
    """
    Simple vector/matrix accelerator simulator.
    It does not modify CPU registers directly. Instead, it
    simulates the time (cycles) that offloaded operations would take.
    """

    def __init__(self, config: AcceleratorConfig = None):
        self.config = config if config is not None else AcceleratorConfig()
        self.stats = AcceleratorStats()

    # -------- internal helpers --------

    def _round_up_chunks(self, n: int) -> int:
        """
        Number of chunks of size 'lanes' needed to process n elements.
        """
        lanes = self.config.lanes
        return (n + lanes - 1) // lanes

    def _account_cycles(self, ops: int, chunks: int):
        """
        Update stats based on how many operations and chunks we executed.
        Each vector op costs 'op_latency' cycles per chunk.
        """
        cycles_for_op = chunks * self.config.op_latency
        self.stats.total_ops += ops
        self.stats.total_cycles += cycles_for_op

    # -------- public operations --------

    def vector_add(self, a: List[float], b: List[float]) -> Tuple[List[float], int]:
        """
        Compute c = a + b element-wise using the accelerator model.
        Returns (result_vector, cycles_taken).
        """
        if len(a) != len(b):
            raise ValueError("vector_add: vectors must have the same length")

        n = len(a)
        chunks = self._round_up_chunks(n)

        # compute result in Python (instant), but simulate accelerator time
        c = [x + y for x, y in zip(a, b)]

        # each element-wise add considered as 1 op
        self._account_cycles(ops=n, chunks=chunks)
        cycles = chunks * self.config.op_latency

        return c, cycles

    def dot_product(self, a: List[float], b: List[float]) -> Tuple[float, int]:
        """
        Compute dot(a, b) using the accelerator model.
        Returns (result, cycles_taken).
        """
        if len(a) != len(b):
            raise ValueError("dot_product: vectors must have the same length")

        n = len(a)
        chunks = self._round_up_chunks(n)

        result = sum(x * y for x, y in zip(a, b))

        # each multiply-add pair counts as 1 op here (simplified)
        self._account_cycles(ops=n, chunks=chunks)
        cycles = chunks * self.config.op_latency

        return result, cycles

    def matmul(self, A: List[List[float]], B: List[List[float]]) -> Tuple[List[List[float]], int]:
        """
        Matrix multiplication C = A x B (naive O(n^3) version),
        while simulating accelerator time assuming we can compute
        'lanes' multiply-adds in parallel.
        Returns (matrix_C, cycles_taken).
        """
        if not A or not B:
            raise ValueError("matmul: matrices must be non-empty")

        rows_a = len(A)
        cols_a = len(A[0])
        rows_b = len(B)
        cols_b = len(B[0])

        if cols_a != rows_b:
            raise ValueError("matmul: incompatible dimensions")

        # compute C in Python
        C = [[0.0 for _ in range(cols_b)] for _ in range(rows_a)]

        total_mac_ops = 0  # multiply-add operations
        for i in range(rows_a):
            for j in range(cols_b):
                acc = 0.0
                for k in range(cols_a):
                    acc += A[i][k] * B[k][j]
                    total_mac_ops += 1
                C[i][j] = acc

        # simulate time: we have 'lanes' MACs in parallel
        chunks = self._round_up_chunks(total_mac_ops)
        self._account_cycles(ops=total_mac_ops, chunks=chunks)
        cycles = chunks * self.config.op_latency

        return C, cycles

    # -------- reporting --------

    def get_stats(self) -> Dict[str, Any]:
        """
        Return a dictionary with accelerator statistics.
        """
        return {
            "lanes": self.config.lanes,
            "op_latency": self.config.op_latency,
            "total_ops": self.stats.total_ops,
            "total_cycles": self.stats.total_cycles,
            "avg_cycles_per_op": self.stats.avg_cycles_per_op(),
        }

    def reset_stats(self):
        self.stats = AcceleratorStats()
