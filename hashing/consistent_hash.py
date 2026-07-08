"""
Consistent hashing data structure for ICS 4104 Assignment 1, Task 2.

See docs/TEAM.md section 3 (Person B) for full specification.
See the assignment PDF (docs/DS_Assign_LB_2024_1.pdf) for the algorithm description.

PARAMETERS (from spec):
    M (slots)    = 512
    K (virtuals) = 9    (= log_2(512))
    H(i)         = i*i + 2*i + 17           (request -> slot)
    Phi(i, j)    = i*i + j*j + 2*j + 25     (server (i, j) -> slot)
    All results taken % M.

Probing strategy: Linear probing.
When a virtual server hashes to an occupied slot, we try slot+1, slot+2, etc.
(wrapping around at M-1 -> 0) until we find an empty slot.
Linear probing was chosen for its simplicity. With only K=9 virtual nodes
out of M=512 slots, collisions are rare enough that clustering is not
a significant concern.
"""


def H(i: int) -> int:
    """Hash function for mapping request IDs to slots.
    Modified for A-4: H(i) = i^3 + i + 17
    """
    return i * i * i + i + 17


def Phi(i: int, j: int) -> int:
    """Hash function for mapping virtual servers to slots.
    Modified for A-4: Phi(i, j) = (i^2 + j^2 + 2j + 25) ^ 0x5A
    i = server_id, j = virtual replica index (0..K-1)
    """
    return (i * i + j * j + 2 * j + 25) ^ 0x5A


class ConsistentHash:
    def __init__(self, slots: int = 512, virtuals: int = 150):
        """Initialize empty ring with `slots` positions and `virtuals` virtuals per server.

        Data structure choice: list[Optional[int]] of length M.
        - ring[i] = server_id means slot i is occupied by that server
        - ring[i] = None means slot i is empty
        - O(1) slot access, O(M) clockwise scan for get_server
        """
        self.slots = slots
        self.virtuals = virtuals

        # The ring: a list of 512 slots, all empty (None) at the start
        self.ring = [None] * slots

        # A set tracking which server IDs are currently active
        # A set automatically avoids duplicates
        self._servers = set()

    def add_server(self, server_id: int) -> None:
        """Place K virtual replicas of `server_id` in the ring.
        For j in 0..virtuals-1, compute Phi(server_id, j) % slots and place there.
        On collision: linear probing (try slot+1, slot+2, ... wrapping around).
        """
        for j in range(self.virtuals):
            # Calculate which slot this virtual copy wants
            slot = Phi(server_id, j) % self.slots

            # Linear probing: if the slot is taken, move one step clockwise
            # We try at most self.slots times to avoid an infinite loop
            probe = 0
            while self.ring[slot] is not None and probe < self.slots:
                slot = (slot + 1) % self.slots
                probe += 1

            # Place this server at the found empty slot
            if probe < self.slots:
                self.ring[slot] = server_id

        # Record that this server is now active
        self._servers.add(server_id)

    def remove_server(self, server_id: int) -> None:
        """Remove all virtual replicas of `server_id` from the ring.
        No-op if server_id is not present.
        """
        # Scan every slot and clear any that belong to this server
        for i in range(self.slots):
            if self.ring[i] == server_id:
                self.ring[i] = None

        # Remove from our tracking set (discard won't error if not present)
        self._servers.discard(server_id)

    def get_server(self, request_id: int) -> int:
        """Map `request_id` to a server_id via clockwise lookup from H(request_id) % slots.
        Raise IndexError if the ring is empty.
        """
        if not self._servers:
            raise IndexError("No servers in the ring")

        # Find the starting slot for this request
        slot = H(request_id) % self.slots

        # Walk clockwise until we find an occupied slot
        for i in range(self.slots):
            check = (slot + i) % self.slots
            if self.ring[check] is not None:
                return self.ring[check]

        # Should never reach here if _servers is non-empty
        raise IndexError("No server found — ring may be corrupt")

    def list_servers(self) -> list[int]:
        """Return list of currently registered server_ids (unique, any order)."""
        return list(self._servers)