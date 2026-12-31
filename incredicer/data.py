"""Names and groupings for everything the randomizer touches. No Archipelago imports, so the client can share it."""
from collections import Counter
from dataclasses import dataclass, field

from .nodes import NODES, Node

GAME = "Incredicer"
BASE_ID = 3929760000  # Steam app id * 1000

DICE = ("Just", "Bronze", "Silver", "Gold", "Emerald", "Ruby", "Diamond")

# Effects that belong to one die. Names double as item names and location names.
DIE_EFFECTS: dict[int, str] = {
    0x01: "Income", 0x02: "Roll Speed", 0x03: "Dark Matter", 0x04: "Luck", 0x05: "Multiplier", 0x06: "Max Limit",
    0x07: "Income on 1", 0x08: "Income on 2", 0x09: "Income on 3",
    0x0A: "Income on 4", 0x0B: "Income on 5", 0x0C: "Income on 6",
    0x0D: "Multiplier on 1", 0x0E: "Multiplier on 2", 0x0F: "Multiplier on 3",
    0x10: "Multiplier on 4", 0x11: "Multiplier on 5", 0x12: "Multiplier on 6",
    0x13: "Double Income", 0x14: "Double Income Chance",
    0x15: "Random Roll", 0x16: "Random Roll Chance",
    0x17: "Roll Again", 0x18: "Roll Again Chance",
    0x19: "Collide Roll", 0x1A: "Collide Roll Chance",
    0x1B: "Collide Reroll", 0x1C: "Collide Reroll Chance",
    0x25: "Extra Income", 0x26: "Extra Multiplier",
    0x27: "Projectile", 0x28: "Projectile Chance", 0x29: "Projectile Count",
    0x2A: "Projectile Pierce", 0x2B: "Projectile Pierce Chance",
    0x2C: "Same Combo", 0x2D: "Same Combo Base", 0x2E: "Same Combo Growth", 0x2F: "Same Combo Time",
    0x30: "Same Combo Auto Roll", 0x31: "Same Combo Auto Roll Chance",
    0x32: "Same Combo Repeat", 0x33: "Same Combo Repeat Chance",
    0x34: "Wave", 0x35: "Wave Chance", 0x36: "Wave Size",
    0x37: "Area Projectile", 0x38: "Area Projectile Chance",
    0x39: "Area Projectile Size", 0x3A: "Area Projectile Distance",
    0x3B: "Rising Combo", 0x3C: "Rising Combo Base", 0x3D: "Rising Combo Growth", 0x3E: "Rising Combo Time",
    0x3F: "Rising Combo Auto Roll", 0x40: "Rising Combo Auto Roll Chance",
    0x41: "Rising Combo Repeat", 0x42: "Rising Combo Repeat Chance",
}
# "<X> Chance" nodes do nothing without "<X>", so both feed one progressive item: first copy unlocks, the rest upgrade.
UNLOCK_PAIRS: dict[int, int] = {0x14: 0x13, 0x16: 0x15, 0x18: 0x17, 0x1A: 0x19, 0x1C: 0x1B, 0x28: 0x27, 0x2B: 0x2A,
                                0x31: 0x30, 0x33: 0x32, 0x35: 0x34, 0x38: 0x37, 0x40: 0x3F, 0x42: 0x41}
UNLOCKS = frozenset(UNLOCK_PAIRS.values())

SPECIAL_ITEMS: dict[tuple[int, int], str] = {
    (7, 0x00): "Helper Hand Shop", (7, 0x06): "Helper Hand Limit", (7, 0x1D): "Helper Hand Speed",
    (7, 0x1E): "Helper Hand Recovery",
    (8, 0x00): "Cursor Area", (8, 0x06): "Cursor Area Limit",
    (9, 0x00): "Idle Mode", (9, 0x1F): "Idle Mode Speed", (9, 0x20): "Idle Mode Duration",
    (9, 0x21): "Idle Mode Recovery",
}
SPECIAL_NAMES = {7: "Helper Hand", 8: "Cursor Area", 9: "Idle Mode"}
PROGRESSIVE_DICE = "Progressive Dice Shop"
DARK_MATTER_LOCATION = "Shop: Unlock Dark Matter"
DARK_MATTER_ITEM = "Dark Matter Unlock"

# What buying things in the shop would have given you
DIE_ITEMS: tuple[str, ...] = tuple(f"{name} Die" for name in DICE)
HAND_ITEM = "Extra Helper Hand"
INCOME_ITEMS: tuple[str, ...] = tuple(f"{name} Dice Income Upgrade" for name in DICE)
AREA_ITEM = "Area Increase"
SHOP_ITEMS: dict[str, int] = {**{name: 100 for name in DIE_ITEMS}, HAND_ITEM: 200}
SHOP_ITEMS[DIE_ITEMS[0]] = 99       # you start with one
UPGRADE_ITEMS: dict[str, int] = {**{name: 10 for name in INCOME_ITEMS}, AREA_ITEM: 70}

FILLER = ("Money Pouch", "Dark Matter Vial", "Money Vault", "Dark Matter Canister")


def item_for_node(node: Node) -> str:
    if node.effect in (0x22, 0x23):
        return "General Multiplier"
    if node.effect == 0x24:
        return "General Income"
    if node.die >= 7:
        return SPECIAL_ITEMS[node.die, node.effect]
    if node.effect == 0:
        return f"{DICE[node.die]} Dice Shop"
    return f"{DICE[node.die]} Dice {DIE_EFFECTS[UNLOCK_PAIRS.get(node.effect, node.effect)]}"


def branch(index: int) -> int:
    """The die whose part of the tree this node hangs off."""
    while index >= 0:
        node = NODES[index]
        if node.effect == 0 and node.die < 7:
            return node.die
        index = node.parent
    return 0


def _node_location(index: int) -> str:
    node = NODES[index]
    if node.effect == 0:
        return f"{DICE[node.die]} Dice: Unlock" if node.die < 7 else f"{SPECIAL_NAMES[node.die]}: Unlock"
    if node.effect in (0x22, 0x23):
        return f"{DICE[branch(index)]} Branch: General Multiplier"
    if node.effect == 0x24:
        return f"{DICE[branch(index)]} Branch: General Income"
    if node.effect in (0x25, 0x26):
        return f"{DICE[branch(index)]} Branch: {DICE[node.die]} Dice {DIE_EFFECTS[node.effect]}"
    if node.effect == 0x06 and node.die >= 7:
        return f"{DICE[branch(index)]} Branch: {SPECIAL_ITEMS[node.die, 6]}"
    if node.die >= 7:
        main = SPECIAL_NAMES[node.die]
        return f"{main}: {SPECIAL_ITEMS[node.die, node.effect].removeprefix(main + ' ')}"
    return f"{DICE[node.die]} Dice: {DIE_EFFECTS[node.effect]}"


NODE_NAMES: tuple[str, ...] = tuple(_node_location(i) for i in range(len(NODES)))
assert len(set(NODE_NAMES)) == len(NODES)


def node_location(index: int, level: int) -> str:
    return NODE_NAMES[index] if level == 1 else f"{NODE_NAMES[index]} (Level {level})"


def node_location_id(index: int, level: int) -> int:
    return BASE_ID + index * 32 + level


def node_cost(index: int, level: int) -> float:
    """Dark matter price of one level in the unmodified game."""
    return NODES[index].cost * NODES[index].growth ** (level - 1)


# ---- shop and upgrade tab locations -------------------------------------------------------------------------------
@dataclass(frozen=True)
class ShopLocation:
    name: str
    id: int
    kind: str     # "dice", "hand", "upgrade", "cursor"
    die: int
    amount: int


SHOP_LOCATIONS: list[ShopLocation] = []
UPGRADE_LOCATIONS: list[ShopLocation] = []
for _die, _name in enumerate(DICE):
    # you start with the first Just Die, so buying begins at the second
    SHOP_LOCATIONS += [ShopLocation(f"Shop: {_name} Dice {_i}", BASE_ID + 20000 + _die * 100 + _i, "dice", _die, _i)
                       for _i in range(2 if _die == 0 else 1, 101)]
    UPGRADE_LOCATIONS += [ShopLocation(f"Upgrade: {_name} Income {_i}", BASE_ID + 21000 + _die * 10 + _i, "upgrade",
                                       _die, _i) for _i in range(1, 11)]
SHOP_LOCATIONS += [ShopLocation(f"Shop: Helper Hand {_i}", BASE_ID + 20700 + _i, "hand", 0, _i)
                   for _i in range(1, 201)]
UPGRADE_LOCATIONS += [ShopLocation(f"Upgrade: Area Increase {_i}", BASE_ID + 21100 + _i, "cursor", 0, _i)
                      for _i in range(1, 71)]
DARK_MATTER_LOCATION_ID = BASE_ID + 22000

LOCATION_IDS: dict[str, int] = {node_location(i, lv): node_location_id(i, lv)
                                for i, n in enumerate(NODES) for lv in range(1, n.max_level + 1)}
LOCATION_IDS.update({loc.name: loc.id for loc in SHOP_LOCATIONS + UPGRADE_LOCATIONS})
LOCATION_IDS[DARK_MATTER_LOCATION] = DARK_MATTER_LOCATION_ID
assert len(set(LOCATION_IDS.values())) == len(LOCATION_IDS)


# ---- items --------------------------------------------------------------------------------------------------------
@dataclass
class ItemInfo:
    name: str
    nodes: list[int] = field(default_factory=list)

    @property
    def levels(self) -> int:
        """Levels of effect the whole set of copies is worth."""
        return sum(NODES[i].max_level for i in self.nodes)

    @property
    def is_progressive_unlock(self) -> bool:
        return any(NODES[i].effect in UNLOCKS for i in self.nodes)

    def copies(self, checks_per_node: int) -> int:
        return sum(min(checks_per_node, NODES[i].max_level) for i in self.nodes)

    def level_for(self, received: int, checks_per_node: int) -> int:
        """Effect level given by `received` copies. All copies together always give the full effect."""
        copies = self.copies(checks_per_node)
        received = min(received, copies)
        if received <= 0:
            return 0
        if self.is_progressive_unlock:
            if copies == 1:
                return self.levels
            return 1 + (self.levels - 1) * (received - 1) // (copies - 1)
        return self.levels * received // copies


ITEMS: dict[str, ItemInfo] = {}
for _i, _node in enumerate(NODES):
    ITEMS.setdefault(item_for_node(_node), ItemInfo(item_for_node(_node))).nodes.append(_i)

ITEM_IDS: dict[str, int] = {name: BASE_ID + 1 + i for i, name in enumerate(ITEMS)}
ITEM_IDS[PROGRESSIVE_DICE] = BASE_ID + 900
ITEM_IDS[DARK_MATTER_ITEM] = BASE_ID + 901
ITEM_IDS.update({name: BASE_ID + 950 + i for i, name in enumerate(FILLER)})

ITEM_IDS.update({name: BASE_ID + 1000 + i for i, name in enumerate((*SHOP_ITEMS, *UPGRADE_ITEMS))})

DICE_SHOPS: tuple[str, ...] = tuple(f"{name} Dice Shop" for name in DICE)  # index 0 is never an item


def levels_from_received(received: Counter, checks_per_node: int) -> dict[str, int]:
    levels = {name: info.level_for(received[name], checks_per_node) for name, info in ITEMS.items()}
    for tier in range(1, min(6, received[PROGRESSIVE_DICE]) + 1):
        levels[DICE_SHOPS[tier]] = 1
    return levels


# ---- logic --------------------------------------------------------------------------------------------------------
# Nothing in an incremental game is ever strictly out of reach, so logic is about not asking for a miserable grind.
# Income-boosting items are worth points, and expensive checks want more points.
POWER_WEIGHTS: dict[str, int] = {"Cursor Area": 2, "Idle Mode": 1}
POWER_WEIGHTS.update({f"{name} Dice {what}": 1 for name in DICE for what in ("Dark Matter", "Roll Speed")})
# Dice and hands come from the shop, so opening the shop is what counts...
SHOP_POWER: dict[str, tuple[int, int]] = {PROGRESSIVE_DICE: (18, 6), "Helper Hand Shop": (3, 1)}    # points, copies
SHOP_POWER.update({name: (3, 1) for name in DICE_SHOPS[1:]})
# ...unless they are items themselves. Then the first few of each kind count, and the rest are a bonus.
KEY_DICE, KEY_HANDS = 10, 20
ITEM_POWER: dict[str, tuple[int, int]] = {name: (18, 7 * KEY_DICE) for name in DIE_ITEMS}
ITEM_POWER[HAND_ITEM] = (3, KEY_HANDS)
POWER_SCALE = 60
COST_TIERS: tuple[tuple[float, int], ...] = (
    (1000, 0), (2500, 2), (5000, 4), (9000, 6), (16000, 9), (30000, 12), (60000, 15), (100000, 18), (float("inf"), 21))


def power_for_cost(cost: float) -> int:
    return next(power for limit, power in COST_TIERS if cost <= limit)


def item_power(name: str, checks_per_node: int, shop_checks: bool) -> int:
    """Power of a single copy, in 1/POWER_SCALE points."""
    if name in POWER_WEIGHTS:
        return POWER_WEIGHTS[name] * POWER_SCALE // ITEMS[name].copies(checks_per_node)
    points, copies = (ITEM_POWER if shop_checks else SHOP_POWER).get(name, (0, 1))
    return points * POWER_SCALE // copies


# Finding these moves the game forward, so they are only placed where the player can see them: see set_rules.
KEY_ITEMS = frozenset({*DICE_SHOPS[1:], PROGRESSIVE_DICE, "Helper Hand Shop", "Cursor Area", "Idle Mode"})
# Logic only opens these branches (and later ones) with these items, so they are never found near the very end.
BRANCH_KEYS: dict[int, tuple[str, ...]] = {3: ("Helper Hand Shop", "Cursor Area"), 4: ("Idle Mode",)}
DICE_SHOP_POWER = (0, 4, 7, 11, 15, 18, 21)
