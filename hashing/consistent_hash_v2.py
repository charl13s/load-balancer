"""
Alternative consistent hash implementation for Task 4 A-4.

Same class API and file layout as consistent_hash.py — drop-in replacement.
Only H() and Phi() differ.

Design goal: spread K=9 virtuals per server across the FULL ring, so no
one server dominates the clockwise-lookup wrap-around region.

Technique: multiply inputs by large numbers coprime to M=512 (i.e. odd),
add a shift constant, XOR-mix the two dimensions. Standard integer-hash
trick; deterministic; no external dependencies.
"""

# 32-bit mask so multiplications don't grow unbounded before mod M
MASK32 = 0xFFFFFFFF


def H(i: int) -> int:
    """Request-to-slot hash (v2).
    Fibonacci-style multiplier + a shift so small i values don't map to small outputs."""
    return ((i * 2654435761) + 0xA5A5A5A5) & MASK32


def Phi(i: int, j: int) -> int:
    """Virtual-server-to-slot hash (v2).
    XOR-mix two independently-scaled inputs so nothing clusters."""
    return ((i * 2246822519) ^ (j * 2654435761)) & MASK32


class ConsistentHash:
    def __init__(self, slots: int = 512, virtuals: int = 9):
        self.slots = slots
        self.virtuals = virtuals
        self.ring = [None] * slots
        self._servers = set()

    def add_server(self, server_id: int) -> None:
        for j in range(self.virtuals):
            slot = Phi(server_id, j) % self.slots
            probe = 0
            while self.ring[slot] is not None and probe < self.slots:
                slot = (slot + 1) % self.slots
                probe += 1
            if probe < self.slots:
                self.ring[slot] = server_id
        self._servers.add(server_id)

    def remove_server(self, server_id: int) -> None:
        for i in range(self.slots):
            if self.ring[i] == server_id:
                self.ring[i] = None
        self._servers.discard(server_id)

    def get_server(self, request_id: int) -> int:
        if not self._servers:
            raise IndexError("No servers in the ring")
        slot = H(request_id) % self.slots
        for i in range(self.slots):
            check = (slot + i) % self.slots
            if self.ring[check] is not None:
                return self.ring[check]
        raise IndexError("No server found — ring corrupted")

    def list_servers(self) -> list[int]:
        return list(self._servers)
