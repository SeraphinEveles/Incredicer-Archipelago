"""Everything that knows about the inside of Incredicer 1.0.4: addresses, patches and the save file."""
import math
import struct
from dataclasses import dataclass
from typing import Protocol

from . import effects
from .data import DICE
from .nodes import NODES


class Memory(Protocol):
    base: int

    def read(self, address: int, size: int) -> bytes: ...

    def write(self, address: int, data: bytes) -> None: ...

    def write_code(self, address: int, data: bytes) -> None: ...


class GameError(Exception):
    """The running game cannot be used. The message is shown to the player."""


# ---- save file ----------------------------------------------------------------------------------------------------
SAVE_SIZE = 0x33E0
SAVE_VERSION = 0x1774
SAVE_LENGTH_FIELD = 0x1778
# The first 0x1774 bytes of the save are never used by the game, but it loads and saves them. We keep our notes there.
MARKER = 0x100
MARKER_MAGIC = b"APINCRED"
MARKER_FORMAT = "<8s16sIdd"      # magic, seed id, filler items handed out, best money/s, best dark matter/s


@dataclass
class Notes:
    seed_id: str
    filler_done: int = 0
    money_rate: float = 0.0
    dark_matter_rate: float = 0.0

    def pack(self) -> bytes:
        return struct.pack(MARKER_FORMAT, MARKER_MAGIC, self.seed_id.encode("ascii"), self.filler_done,
                           self.money_rate, self.dark_matter_rate)

    @classmethod
    def unpack(cls, data: bytes) -> "Notes | None":
        magic, seed, done, money, matter = struct.unpack(MARKER_FORMAT, data)
        if magic != MARKER_MAGIC:
            return None
        return cls(seed.decode("ascii", "replace"), done, money, matter)


def new_save(seed_id: str) -> bytes:
    """An empty save. The game sees that there are no dice in it and starts a new game."""
    save = bytearray(SAVE_SIZE)
    struct.pack_into("<I", save, SAVE_VERSION, 1)
    struct.pack_into("<Q", save, SAVE_LENGTH_FIELD, SAVE_SIZE)
    notes = Notes(seed_id).pack()
    save[MARKER:MARKER + len(notes)] = notes
    return bytes(save)


# ---- addresses ----------------------------------------------------------------------------------------------------
P_APP, P_STATE, P_SAVE = 0xCA298, 0xCA278, 0xCA280   # pointers in the exe
SCENE_READY = 0xCA560

MONEY, DARK_MATTER, DARK_MATTER_SHOWN, DICE_COUNT = 0x0, 0x108, 0x110, 0x25C   # offsets in the state block
SHOP = 0x3AED08         # 7 dice, then helper hands. 32 bytes each: base, price, growth, count, max
UPGRADE = 0x3AEE08      # 7 dice, then cursor area. Same layout
ENTRY = 0x20
NODE_ARRAY, NODE_SIZE, NODE_SLOTS = 0x3B0AD0, 0x28, 463
N_BASE, N_PRICE, N_LEVEL, N_MAX = 0x10, 0x14, 0x1C, 0x20
MATTER_BOUGHT, MATTER_UNLOCKED = 0x3B5080, 0x3B5081      # the second one is an unused byte that we add
MATTER_FLYING, MATTER_FLIGHT_START = 0x3B5088, 0x3B508C  # the blob moving from the shop to the corner
MATTER_POSITION = 0x244
# Reads of "dark matter bought" that mean "may be collected and shown". The shop entry keeps using the original.
MATTER_READS = (0x60BD2, 0x63ACF, 0x63BFF, 0x77A4D, 0x77DA8, 0x7C19E, 0x7C287)
MATTER_FLY_ON_BUY = 0x635BE
SHOW_ENDING, ENDING_TIMER = 0x3AF201, 0x3AF204
MONEY_LAST_SECOND, MATTER_LAST_SECOND = 0x3B5188, 0x3B5198
ENDING_SEEN, ENDING_TIME, PLAY_TIME = 0x3150, 0x3158, 0x33B0   # offsets in the save block

# Reads of "is this unlock node bought" that really mean "may the player use this". They are pointed at the node's base
# price instead, which the game no longer needs once it has started. The client keeps 0 or 1 in there.
UNLOCK_READS: dict[str, tuple[int, ...]] = {
    "Bronze": (0x7881F, 0x78FB6, 0x7A8E5), "Silver": (0x7890E, 0x790A2, 0x7A8DC, 0x7E364),
    "Gold": (0x789FD, 0x791B0, 0x7A8C6), "Emerald": (0x78AEC, 0x792BE, 0x7A8B0),
    "Ruby": (0x78BDB, 0x793CC, 0x7A89A), "Diamond": (0x78CCA, 0x794DA, 0x7A884),
    "Helper Hand": (0x78DB9,), "Cursor Area": (0x60C5F, 0x60C83, 0x77457, 0x795E8),
    "Idle Mode": (0x60C48, 0x63992, 0x639AA, 0x639C9, 0x6593D, 0x78136),
}
EFFECT_JUMPS = (0x69256, 0x6A016)       # "effect number out of range, skip" -> "always skip"
TOOLTIP_CALLS = (0x690D0, 0x69E88)
PRINT_WIDE = 0x81A90
CAVE = 0xAA700                          # unused space at the end of the code section
TEXT_SLOT = 512                         # bytes per node
HIGHLIGHT = TEXT_SLOT - 2               # the end of each slot picks a special color for the node

# The game draws a node green or red depending on whether you can pay for it. This runs right after that choice and
# swaps in another color for highlighted nodes. Between the parts go the address of the first node and of the texts,
# and the colors follow the code.
COLOR_LOADS = (0x68D71, 0x69B31)
COLOR_VALUE = 0xB3540
COLOR_CAVE = 0xAA900
COLOR_STUB = (
    bytes.fromhex("F3440F1005378C00004989D34889D848B9"),
    bytes.fromhex("4829C831D2B92800000048F7F148C1E00948B9"),
    bytes.fromhex("0FB78408FE01000085C07427FFC8C1E00549C1E3044901C3488D05150000004C01D8F3440F1008F3440F105004"
                  "F3440F104008C3"),
)
COLOR_PLAIN, COLOR_KEY, COLOR_HINTED = 0, 1, 2      # what the end of a text slot can say
COLORS = struct.pack("<16f", *(
    0.20, 0.75, 1.0, 1.0,               # key item, affordable: bright blue
    0.12, 0.20, 0.90, 1.0,              # key item, too expensive: dark blue
    0.90, 0.35, 1.0, 1.0,               # hinted, affordable: bright purple
    0.55, 0.10, 0.85, 1.0,              # hinted, too expensive: darker purple
))

# Unbought nodes get a dark film on top. Highlighted ones get a see-through film instead, so that they shine.
FILM_LOADS = (0x68F31, 0x69CF1)
FILM_COLOR = 0xB3580
FILM_CAVE = 0xAAA00
FILM_STUB = (
    bytes.fromhex("0F57C04889D848B9"),
    bytes.fromhex("4829C831D2B92800000048F7F148C1E00948B9"),
    bytes.fromhex("6683BC08FE0100000075070F2805438B0000C3"),
)

# With shop checks on, buying a die or a hand should only cost money. The routine for buying income upgrades does exactly
# that for any shop entry (its income bonus is overwritten by us anyway), so those clicks are sent there instead.
BUY_DIE, BUY_HAND, BUY_UPGRADE = 0x548E0, 0x54BD0, 0x545A0
BUY_DIE_CALLS = (0x63274, 0x632AA, 0x632E0, 0x63316, 0x6334C, 0x63382, 0x633BA)
BUY_HAND_CALL = 0x6322E
CAMERA, CAMERA_CALL = 0x54350, 0x60C0E  # runs once per frame, a good moment to add dice
GRANT_CAVE = 0xAA800
DIE_TYPES, HAND_COUNT = 0x21D74, 0x23038
MAX_DICE, MAX_HANDS = 100, 200          # of each kind

# Adds received dice and hands, up to one of each kind per frame, by calling the game's own routine with a free shop
# entry. Between the parts go the address of the mailbox and of the state block.
#   mailbox: 8 counters (7 dice, hands), a shop entry at 0x20, 8 start positions at 0x40
#   for each kind with a counter above 0: reset the entry to price 0, level 0, max 1; skip if too many are still flying
#   in; call the routine; lower the counter. Then continue with the camera routine this replaced.
GRANT_STUB = (
    bytes.fromhex("53564883EC3848BB"),
    bytes.fromhex("31F6833CB300746148C7432800000000C7433400000000C7433801000000488D4B2048B8"),
    bytes.fromhex("83FE07741D81B8E8D3020058020000732C89F24C8B44F3400F28DEE884A0FAFFEB1881B82CF3020096000000730F488B"
                  "53780F28D6E85AA3FAFFFF0CB3FFC683FE0872924883C4385E5BE9C59AFAFF"),
)
GRANT_SOURCES = (172.0, 272.0, 372.0, 472.0, 572.0, 672.0, 772.0, 872.0)    # height of the shop buttons


def _node_offset(index: int) -> int:
    return NODE_ARRAY + NODES[index].slot * NODE_SIZE


UNLOCK_NODES: dict[str, int] = {
    **{DICE[n.die]: i for i, n in enumerate(NODES) if n.effect == 0 and n.die < 7},
    **{{7: "Helper Hand", 8: "Cursor Area", 9: "Idle Mode"}[n.die]: i
       for i, n in enumerate(NODES) if n.effect == 0 and n.die >= 7},
}


def _call(offset: int, target: int) -> bytes:
    return b"\xE8" + struct.pack("<i", target - offset - 5)


def _tooltip_stub(state: int, texts: int) -> bytes:
    """Swaps the tooltip text for ours when there is one. Entered with rbx = node, r9 = original text."""
    code = b"\x48\x89\xD8"                                            # mov rax, rbx
    code += b"\x49\xBA" + struct.pack("<Q", state + NODE_ARRAY)       # mov r10, first node
    code += b"\x4C\x29\xD0"                                           # sub rax, r10
    code += b"\x31\xD2"                                               # xor edx, edx
    code += b"\x41\xBB" + struct.pack("<I", NODE_SIZE)                # mov r11d, node size
    code += b"\x49\xF7\xF3"                                           # div r11
    code += b"\x48\xC1\xE0\x09"                                       # shl rax, 9 (512 bytes per text)
    code += b"\x49\xBA" + struct.pack("<Q", texts)                    # mov r10, texts
    code += b"\x4C\x01\xD0"                                           # add rax, r10
    code += b"\xBA\x00\x08\x00\x00"                                   # mov edx, 0x800
    code += b"\x66\x83\x38\x00"                                       # cmp word ptr [rax], 0
    code += b"\x74\x03"                                               # je +3
    code += b"\x49\x89\xC1"                                           # mov r9, rax
    jump = CAVE + len(code) + 5
    return code + b"\xE9" + struct.pack("<i", PRINT_WIDE - jump)      # jmp print


@dataclass(frozen=True)
class Snapshot:
    node_levels: tuple[int, ...]
    dice_bought: tuple[int, ...]
    hands_bought: int
    upgrades: tuple[int, ...]
    area_upgrades: int
    dice_on_table: tuple[int, ...]
    hands_on_table: int
    matter_bought: bool
    money_rate: int
    matter_rate: int


class Game:
    """A running, patched copy of the game."""

    def __init__(self, memory: Memory) -> None:
        self.memory = memory
        self.state = self._pointer(P_STATE)
        self.save = self._pointer(P_SAVE)
        self.texts = 0
        self.mailbox = 0
        self._text_cache: dict[int, tuple[str, int]] = {}

    def _pointer(self, offset: int) -> int:
        return struct.unpack("<Q", self.memory.read(self.memory.base + offset, 8))[0]

    @staticmethod
    def is_ready(memory: Memory) -> bool:
        """True once the game has loaded its save and set up the skill tree."""
        if memory.read(memory.base + SCENE_READY, 1) != b"\x01":
            return False
        state = struct.unpack("<Q", memory.read(memory.base + P_STATE, 8))[0]
        if not state:
            return False
        dice = struct.unpack("<I", memory.read(state + DICE_COUNT, 4))[0]
        last_node = struct.unpack("<I", memory.read(state + _node_offset(len(NODES) - 1) + N_MAX, 4))[0]
        return dice > 0 and last_node > 0

    # ---- notes in the save ----
    def read_notes(self) -> Notes | None:
        return Notes.unpack(self.memory.read(self.save + MARKER, struct.calcsize(MARKER_FORMAT)))

    def write_notes(self, notes: Notes) -> None:
        self.memory.write(self.save + MARKER, notes.pack())

    # ---- patches ----
    def _patch(self, offset: int, old: bytes, new: bytes) -> None:
        address = self.memory.base + offset
        current = self.memory.read(address, len(old))
        if current == new:
            return
        if current != old:
            raise GameError("This version of Incredicer is not supported (expected 1.0.4). "
                            f"Unexpected code at {offset:#x}.")
        self.memory.write_code(address, new)

    def _find_text_space(self) -> int:
        """The game grabs 256 MB at startup and only uses a part of it. Our tooltip texts go at the very end."""
        app = self._pointer(P_APP)
        arena = struct.unpack("<Q", self.memory.read(app + 0x50, 8))[0]
        start, size, used = struct.unpack("<QQQ", self.memory.read(arena, 24))
        needed = NODE_SLOTS * TEXT_SLOT + 0x1000
        if size - used < needed:
            raise GameError("Could not find room for the item texts in the game's memory.")
        return (start + size - needed) & ~0xFFF

    def patch(self, shop_checks: bool) -> None:
        # check the whole set first, so an unknown version is left alone
        jobs: list[tuple[int, bytes, bytes]] = []
        for offset in EFFECT_JUMPS:
            jobs.append((offset, b"\x0F\x87", b"\x90\xE9"))
        for name, offsets in UNLOCK_READS.items():
            node = _node_offset(UNLOCK_NODES[name])
            jobs += [(offset, struct.pack("<I", node + N_LEVEL), struct.pack("<I", node + N_BASE))
                     for offset in offsets]
        self.texts = self._find_text_space()
        stub = _tooltip_stub(self.state, self.texts)
        for offset in TOOLTIP_CALLS:
            jobs.append((offset, _call(offset, PRINT_WIDE), _call(offset, CAVE)))
        for offset in COLOR_LOADS:      # a 9 byte load instruction
            jobs.append((offset, b"\x66\x44\x0F\x6E\x05" + struct.pack("<i", COLOR_VALUE - offset - 9),
                         _call(offset, COLOR_CAVE) + b"\x90" * 4))
        for offset in FILM_LOADS:       # a 7 byte load instruction
            jobs.append((offset, b"\x0F\x28\x05" + struct.pack("<i", FILM_COLOR - offset - 7),
                         _call(offset, FILM_CAVE) + b"\x90" * 2))
        if shop_checks:
            jobs += [(offset, _call(offset, BUY_DIE), _call(offset, BUY_UPGRADE)) for offset in BUY_DIE_CALLS]
            jobs += [(offset, struct.pack("<I", MATTER_BOUGHT), struct.pack("<I", MATTER_UNLOCKED))
                     for offset in MATTER_READS]
            jobs.append((MATTER_FLY_ON_BUY, b"\x01", b"\x00"))
            jobs.append((BUY_HAND_CALL, _call(BUY_HAND_CALL, BUY_HAND), _call(BUY_HAND_CALL, BUY_UPGRADE)))
            jobs.append((CAMERA_CALL, _call(CAMERA_CALL, CAMERA), _call(CAMERA_CALL, GRANT_CAVE)))
        for offset, old, new in jobs:
            if self.memory.read(self.memory.base + offset, len(old)) not in (old, new):
                raise GameError("This version of Incredicer is not supported (expected 1.0.4). "
                                f"Unexpected code at {offset:#x}.")
        self._patch(CAVE, bytes(len(stub)), stub)
        addresses = [struct.pack("<Q", self.state + NODE_ARRAY), struct.pack("<Q", self.texts)]
        for cave, parts, data in ((COLOR_CAVE, COLOR_STUB, COLORS), (FILM_CAVE, FILM_STUB, b"")):
            code = parts[0] + addresses[0] + parts[1] + addresses[1] + parts[2] + data
            self._patch(cave, bytes(len(code)), code)
        if shop_checks:
            self.mailbox = self.texts + NODE_SLOTS * TEXT_SLOT
            self.memory.write(self.mailbox + 0x20, struct.pack("<QQfIQ", 0, 0, 1.0, 0, 1))
            self.memory.write(self.mailbox + 0x40, b"".join(struct.pack("<ff", 1597.0, y) for y in GRANT_SOURCES))
            grant = (GRANT_STUB[0] + struct.pack("<Q", self.mailbox) + GRANT_STUB[1] + struct.pack("<Q", self.state)
                     + GRANT_STUB[2])
            self._patch(GRANT_CAVE, bytes(len(grant)), grant)
        for job in jobs:
            self._patch(*job)

    # ---- keeping the game in line with the multiworld ----
    def _put(self, address: int, data: bytes) -> None:
        if self.memory.read(address, len(data)) != data:
            self.memory.write(address, data)

    def set_costs(self, levels: tuple[int, ...], checks_per_node: int, cost_percent: int) -> None:
        for index, node in enumerate(NODES):
            address = self.state + _node_offset(index)
            maximum = min(checks_per_node, node.max_level)
            self._put(address + N_MAX, struct.pack("<I", maximum))
            cost = node.cost * cost_percent / 100
            if index not in UNLOCK_NODES.values():
                self._put(address + N_BASE, struct.pack("<I", max(1, math.floor(cost + 0.5))))
            if levels[index] < maximum:
                price = max(1, math.floor(cost * node.growth ** levels[index] + 0.5))
                self._put(address + N_PRICE, struct.pack("<I", price))

    def apply(self, levels: dict[str, int], upgrades: tuple[int, ...], area: int, money_multiplier: float) -> None:
        for offset, data in effects.stat_writes(levels, upgrades, area, money_multiplier):
            self._put(self.save + offset, data)
        limits = effects.limits(levels)
        for die, maximum in enumerate(limits.dice):
            self._put(self.state + SHOP + die * ENTRY + 0x18, struct.pack("<I", maximum))
        self._put(self.state + SHOP + 7 * ENTRY + 0x18, struct.pack("<I", limits.hands))
        self._put(self.state + UPGRADE + 7 * ENTRY + 0x18, struct.pack("<I", limits.cursor))
        unlocks = effects.unlocks(levels)
        flags = dict(zip(DICE[1:], unlocks.dice))
        flags |= {"Helper Hand": unlocks.helper_hand, "Cursor Area": unlocks.cursor_area,
                  "Idle Mode": unlocks.idle_mode}
        for name, allowed in flags.items():
            self._put(self.state + _node_offset(UNLOCK_NODES[name]) + N_BASE, struct.pack("<I", int(allowed)))

    def set_node(self, index: int, text: str, highlight: int) -> None:
        if self._text_cache.get(index) == (text, highlight):
            return
        # the game's font only covers plain characters
        clean = "".join(c if " " <= c <= "~" and c != "%" else "?" for c in text)[:TEXT_SLOT // 2 - 2]
        slot = self.texts + NODES[index].slot * TEXT_SLOT
        self.memory.write(slot, clean.encode("utf-16-le") + b"\0\0")
        self.memory.write(slot + HIGHLIGHT, struct.pack("<H", highlight))
        self._text_cache[index] = (text, highlight)

    def snapshot(self) -> Snapshot:
        nodes = self.memory.read(self.state + NODE_ARRAY, NODE_SLOTS * NODE_SIZE)
        shop = self.memory.read(self.state + SHOP, 16 * ENTRY)
        total = struct.unpack("<I", self.memory.read(self.state + DICE_COUNT, 4))[0]
        types = self.memory.read(self.state + DIE_TYPES, min(total, 2000)) if total else b""
        counts = [struct.unpack_from("<I", shop, i * ENTRY + 0x14)[0] for i in range(16)]
        return Snapshot(
            tuple(struct.unpack_from("<I", nodes, node.slot * NODE_SIZE + N_LEVEL)[0] for node in NODES),
            tuple(counts[:7]), counts[7], tuple(counts[8:15]), counts[15],
            tuple(types.count(die) for die in range(7)),
            struct.unpack("<I", self.memory.read(self.state + HAND_COUNT, 4))[0],
            self.memory.read(self.state + MATTER_BOUGHT, 1) != b"\0",
            *(struct.unpack("<Q", self.memory.read(self.state + offset, 8))[0]
              for offset in (MONEY_LAST_SECOND, MATTER_LAST_SECOND)))

    def grant(self, dice: list[int], hands: int) -> None:
        """Bring the dice and hands on the table up to these numbers. Extra ones are never removed."""
        if any(self.memory.read(self.mailbox, 32)):
            return      # the game is still working on the last delivery
        # Look at the table only after the empty mailbox: everything delivered before is on it now.
        table = self.snapshot()
        missing = [max(0, min(MAX_DICE, want) - have) for want, have in zip(dice, table.dice_on_table)]
        missing.append(max(0, min(MAX_HANDS, hands) - table.hands_on_table))
        if any(missing):
            self.memory.write(self.mailbox, struct.pack("<8I", *missing))

    def set_dark_matter(self, unlocked: bool, bought: bool) -> None:
        if not unlocked:
            if bought:      # its picture would stay behind in the shop
                self._put(self.state + MATTER_POSITION, struct.pack("<ff", -1000.0, -1000.0))
            return
        if self.memory.read(self.state + MATTER_UNLOCKED, 1) == b"\0":
            now = struct.unpack("<d", self.memory.read(self._pointer(P_APP), 8))[0]
            self.memory.write(self.state + MATTER_FLIGHT_START, struct.pack("<f", now))
            self.memory.write(self.state + MATTER_FLYING, b"\x01")
            self.memory.write(self.state + MATTER_UNLOCKED, b"\x01")

    def hide_vanilla_ending(self) -> None:
        """The game ends when its own purchase counters are full, which would come too early with other goals."""
        self._put(self.save + 0x1FF4, bytes(4))

    def add(self, money: int = 0, dark_matter: int = 0) -> None:
        for offset, amount in ((MONEY, money), (DARK_MATTER, dark_matter), (DARK_MATTER_SHOWN, dark_matter)):
            if amount:
                current = struct.unpack("<Q", self.memory.read(self.state + offset, 8))[0]
                self.memory.write(self.state + offset, struct.pack("<Q", current + amount))

    def show_ending(self) -> None:
        """Opens the game's own "you completed the Incredicer" panel, once per save."""
        if self.memory.read(self.save + ENDING_SEEN, 1) != b"\0":
            return
        self.memory.write(self.save + ENDING_TIME, self.memory.read(self.save + PLAY_TIME, 24))
        self.memory.write(self.save + ENDING_SEEN, b"\x01")
        self.memory.write(self.state + ENDING_TIMER, bytes(4))
        self.memory.write(self.state + SHOW_ENDING, b"\x01")
