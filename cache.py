# cache.py

from typing import List, Optional, Dict
from dataclasses import dataclass


@dataclass
class CacheConfig:
    num_lines: int = 8          # number of cache lines
    line_size: int = 4          # bytes per line (block size)
    write_back: bool = True     # write-back vs write-through
    write_allocate: bool = True # write-allocate vs no-write-allocate


@dataclass
class CacheLine:
    valid: bool = False
    tag: int = 0
    data: List[int] = None
    dirty: bool = False


class Cache:
    """
    Simple direct-mapped cache simulator.
    Address mapping:
      block_addr = addr // line_size
    index      = block_addr % num_lines
      tag        = block_addr // num_lines
    offset     = addr % line_size
    """

    def __init__(self, memory: List[int], config: Optional[CacheConfig] = None):
        self.memory = memory
        self.config = config if config is not None else CacheConfig()

        self.lines: List[CacheLine] = [
            CacheLine(valid=False,
                    tag=0,
                      data=[0] * self.config.line_size,
                    dirty=False)
            for _ in range(self.config.num_lines)
        ]

        # stats
        self.read_hits = 0
        self.read_misses = 0
        self.write_hits = 0
        self.write_misses = 0

    # -------- address helpers --------

    def _decode_address(self, addr: int):
        if addr < 0 or addr >= len(self.memory):
            raise IndexError(f"Address out of range: {addr}")

        block_addr = addr // self.config.line_size
        index = block_addr % self.config.num_lines
        tag = block_addr // self.config.num_lines
        offset = addr % self.config.line_size
        return index, tag, offset, block_addr

    def _write_back_line(self, index: int):
        line = self.lines[index]
        if not line.valid or not line.dirty:
            return

        # compute block base address
        block_addr = line.tag * self.config.num_lines + index
        base = block_addr * self.config.line_size

        for i in range(self.config.line_size):
            mem_addr = base + i
            if mem_addr < len(self.memory):
                self.memory[mem_addr] = line.data[i]

        line.dirty = False

    def _load_block(self, index: int, tag: int, block_addr: int):
        # write back if needed
        self._write_back_line(index)

        base = block_addr * self.config.line_size
        new_data = [0] * self.config.line_size

        for i in range(self.config.line_size):
            mem_addr = base + i
            if 0 <= mem_addr < len(self.memory):
                new_data[i] = self.memory[mem_addr]

        self.lines[index].valid = True
        self.lines[index].tag = tag
        self.lines[index].data = new_data
        self.lines[index].dirty = False

    # -------- public API --------

    def read(self, addr: int) -> int:
        index, tag, offset, block_addr = self._decode_address(addr)
        line = self.lines[index]

        if line.valid and line.tag == tag:
            # hit
            self.read_hits += 1
            return line.data[offset]
        else:
            # miss
            self.read_misses += 1
            # load block from memory
            self._load_block(index, tag, block_addr)
            return self.lines[index].data[offset]

    def write(self, addr: int, value: int):
        index, tag, offset, block_addr = self._decode_address(addr)
        line = self.lines[index]

        if line.valid and line.tag == tag:
            # hit
            self.write_hits += 1
            # write in cache
            line.data[offset] = int(value)
            if self.config.write_back:
                line.dirty = True
            else:
                # write-through
                self._write_through(addr, value)
        else:
            # miss
            self.write_misses += 1
            if self.config.write_allocate:
                # bring block into cache, then write
                self._load_block(index, tag, block_addr)
                line = self.lines[index]
                line.data[offset] = int(value)
                if self.config.write_back:
                    line.dirty = True
                else:
                    self._write_through(addr, value)
            else:
                # no-write-allocate: write directly to memory
                self._write_through(addr, value)

    def _write_through(self, addr: int, value: int):
        if 0 <= addr < len(self.memory):
            self.memory[addr] = int(value)
        else:
            raise IndexError(f"Address out of range in write-through: {addr}")

    def flush(self):
        """
        Write back all dirty lines to memory.
        """
        for i in range(self.config.num_lines):
            self._write_back_line(i)

    def get_stats(self) -> Dict[str, float]:
        total_reads = self.read_hits + self.read_misses
        total_writes = self.write_hits + self.write_misses
        total_accesses = total_reads + total_writes

        read_hit_rate = (self.read_hits / total_reads) if total_reads > 0 else 0.0
        write_hit_rate = (self.write_hits / total_writes) if total_writes > 0 else 0.0
        overall_hit_rate = (
            (self.read_hits + self.write_hits) / total_accesses
            if total_accesses > 0 else 0.0
        )

        return {
            "read_hits": self.read_hits,
            "read_misses": self.read_misses,
            "write_hits": self.write_hits,
            "write_misses": self.write_misses,
            "total_reads": total_reads,
            "total_writes": total_writes,
            "total_accesses": total_accesses,
            "read_hit_rate": read_hit_rate,
            "write_hit_rate": write_hit_rate,
            "overall_hit_rate": overall_hit_rate,
        }
