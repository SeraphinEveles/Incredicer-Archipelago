"""Turns received items into the game's stat block.

The client never adds to the game's stats, it always writes the finished values. That way a restart, a reconnect or an
old save can never count an item twice.
"""
import struct
from dataclasses import dataclass

from .data import DICE, DICE_SHOPS

DIE_BLOCK = 0x2C50      # seven blocks, one per die, inside the save data
DIE_BLOCK_SIZE = 0xB4
INCOME_STEP = (1, 2, 10, 30, 120, 500, 2000)
EXTRA_INCOME = (5, 10, 50, 150, 600, 2500, 10000)
GENERAL_INCOME = (5, 10, 15, 25, 40, 80, 200)
AREA_BASE = 32.0
AREA_STEP = 1.6


@dataclass(frozen=True)
class Limits:
    dice: tuple[int, ...]
    hands: int
    cursor: int


@dataclass(frozen=True)
class Unlocks:
    dice: tuple[bool, ...]      # Bronze to Diamond
    helper_hand: bool
    cursor_area: bool
    idle_mode: bool


def _unlock_chance(level: int, start: int, step: int) -> int:
    return start + step * (level - 1) if level else 0


def die_block(die: int, levels: dict[str, int], upgrades: int) -> bytes:
    prefix = f"{DICE[die]} Dice "

    def lv(name: str) -> int:
        return levels.get(prefix + name, 0)

    step = INCOME_STEP[die]
    out = struct.pack("<iffii", step * (lv("Income") + upgrades) + EXTRA_INCOME[die] * lv("Extra Income"),
                      1.0 + 0.1 * lv("Multiplier") + 0.5 * lv("Extra Multiplier"),
                      1.0 - 0.05 * lv("Roll Speed"), lv("Dark Matter"), lv("Luck"))
    out += struct.pack("<6i", *(step * lv(f"Income on {face}") for face in range(1, 7)))
    out += struct.pack("<6f", *(1.0 + 0.1 * lv(f"Multiplier on {face}") for face in range(1, 7)))
    out += struct.pack("<5i", _unlock_chance(lv("Double Income"), 5, 5), _unlock_chance(lv("Random Roll"), 5, 1),
                       _unlock_chance(lv("Roll Again"), 5, 1), _unlock_chance(lv("Collide Roll"), 5, 1),
                       _unlock_chance(lv("Collide Reroll"), 5, 1))
    out += struct.pack("<iiii", bool(lv("Projectile")), _unlock_chance(lv("Projectile"), 5, 1),
                       _unlock_chance(lv("Projectile Pierce"), 10, 10),
                       1 + lv("Projectile Count") if lv("Projectile") else 0)
    out += struct.pack("<ifffii", bool(lv("Same Combo")), 0.05 + 0.05 * lv("Same Combo Growth"),
                       1.0 + 0.1 * lv("Same Combo Base"), 1.0 + 0.5 * lv("Same Combo Time"),
                       _unlock_chance(lv("Same Combo Auto Roll"), 10, 5), _unlock_chance(lv("Same Combo Repeat"), 10, 5))
    out += struct.pack("<iif", bool(lv("Wave")), _unlock_chance(lv("Wave"), 5, 1),
                       80.0 + 5.0 * lv("Wave Size") if lv("Wave") else 0.0)
    area = lv("Area Projectile")
    out += struct.pack("<iiff", bool(area), _unlock_chance(area, 3, 1),
                       30.0 + 5.0 * lv("Area Projectile Size") if area else 0.0,
                       500.0 + 120.0 * lv("Area Projectile Distance") if area else 0.0)
    rising = bool(lv("Rising Combo"))
    out += struct.pack("<ifffii", rising, 0.05 + 0.05 * lv("Rising Combo Growth") if rising else 0.0,
                       1.0 + 0.1 * lv("Rising Combo Base") if rising else 0.0,
                       1.0 + 0.5 * lv("Rising Combo Time") if rising else 0.0,
                       _unlock_chance(lv("Rising Combo Auto Roll"), 10, 5),
                       _unlock_chance(lv("Rising Combo Repeat"), 10, 5))
    assert len(out) == DIE_BLOCK_SIZE
    return out


def stat_writes(levels: dict[str, int], upgrades: tuple[int, ...], area: int,
                money_multiplier: float) -> list[tuple[int, bytes]]:
    """(offset in the save data, bytes) for every stat controlled by items."""
    writes = [(DIE_BLOCK + die * DIE_BLOCK_SIZE, die_block(die, levels, upgrades[die])) for die in range(7)]
    multiplier = levels["General Multiplier"]
    general = 1.0 + 0.1 * min(1, multiplier) + 0.15 * max(0, multiplier - 1)
    writes.append((0x313C, struct.pack("<fiff", general * money_multiplier,
                                       sum(GENERAL_INCOME[:levels["General Income"]]),
                                       1.0 - 0.05 * levels["Helper Hand Speed"],
                                       1.0 + 0.1 * levels["Helper Hand Recovery"])))
    writes.append((0x3174, struct.pack("<fff", 1.3 - 0.05 * levels["Idle Mode Speed"],
                                       5.0 + levels["Idle Mode Duration"],
                                       1.0 + 0.1 * levels["Idle Mode Recovery"])))
    writes.append((0x314C, struct.pack("<f", AREA_BASE + AREA_STEP * area)))
    return writes


def limits(levels: dict[str, int]) -> Limits:
    return Limits(tuple(50 + 5 * levels[f"{name} Dice Max Limit"] for name in DICE),
                  50 + 5 * levels["Helper Hand Limit"], 10 + 5 * levels["Cursor Area Limit"])


def unlocks(levels: dict[str, int]) -> Unlocks:
    return Unlocks(tuple(bool(levels[name]) for name in DICE_SHOPS[1:]), bool(levels["Helper Hand Shop"]),
                   bool(levels["Cursor Area"]), bool(levels["Idle Mode"]))
