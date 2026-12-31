from math import ceil
from typing import Any, ClassVar

import settings
from BaseClasses import CollectionState, Item, ItemClassification, Location, Region, Tutorial
from worlds.AutoWorld import WebWorld, World
from worlds.LauncherComponents import Component, Type, components, launch as launch_component

from .data import (AREA_ITEM, BRANCH_KEYS, DARK_MATTER_ITEM, DARK_MATTER_LOCATION, DICE, DICE_SHOPS, DICE_SHOP_POWER,
                   DIE_ITEMS, FILLER, GAME, HAND_ITEM, ITEMS, ITEM_IDS, ITEM_POWER, KEY_DICE, KEY_HANDS, KEY_ITEMS,
                   LOCATION_IDS, NODE_NAMES, POWER_SCALE, POWER_WEIGHTS, PROGRESSIVE_DICE, SHOP_ITEMS,
                   SHOP_LOCATIONS, SHOP_POWER, UPGRADE_ITEMS, UPGRADE_LOCATIONS, ShopLocation, branch, item_power,
                   node_cost, node_location, power_for_cost)
from .nodes import NODES
from .options import IncredicerOptions, option_groups


def launch_client(*args: str) -> None:
    from .client import launch
    launch_component(launch, name="IncredicerClient", args=args)


components.append(Component("Incredicer Client", func=launch_client, component_type=Type.CLIENT, game_name=GAME,
                            supports_uri=True))


class IncredicerSettings(settings.Group):
    class GameExe(settings.UserFilePath):
        """Location of Incredicer.exe. Leave as is to let the client look for your Steam installation."""
        is_exe = True
        required = False
        description = "Incredicer.exe"

    class AutoLaunch(settings.Bool):
        """Start the game as soon as the client has connected to a room."""

    game_exe: GameExe = GameExe("Incredicer.exe")
    auto_launch: AutoLaunch | bool = True


class IncredicerItem(Item):
    game = GAME


class IncredicerLocation(Location):
    game = GAME


class IncredicerWeb(WebWorld):
    theme = "stone"
    option_groups = option_groups
    tutorials = [Tutorial(
        "Multiworld Setup Guide", "A guide to playing Incredicer with Archipelago.", "English", "setup_en.md",
        "setup/en", ["SeraphinEveles"])]


class IncredicerWorld(World):
    """
    Incredicer is a short incremental game about rolling dice. Earn money, buy more dice and helper hands,
    and spend dark matter in a huge skill tree.
    """
    game = GAME
    web = IncredicerWeb()
    settings: ClassVar[IncredicerSettings]
    options_dataclass = IncredicerOptions
    options: IncredicerOptions
    item_name_to_id = ITEM_IDS
    location_name_to_id = LOCATION_IDS
    item_name_groups = {
        "Dice": set(DIE_ITEMS),
        "Dice Shops": {*DICE_SHOPS[1:], PROGRESSIVE_DICE},
        **{f"{name} Dice Upgrades": {item for item in ITEMS if item.startswith(f"{name} Dice ")} for name in DICE},
        "Helper Hands": {item for item in ITEMS if item.startswith("Helper Hand")} | {HAND_ITEM},
        "Cursor": {item for item in ITEMS if item.startswith("Cursor Area")} | {AREA_ITEM},
        "Idle": {item for item in ITEMS if item.startswith("Idle Mode")},
    }
    location_name_groups = {
        "Shop": {loc.name for loc in SHOP_LOCATIONS} | {DARK_MATTER_LOCATION},
        "Upgrades": {loc.name for loc in UPGRADE_LOCATIONS},
    }

    # ---- creation ----
    def generate_early(self) -> None:
        if self.options.shop_checks:    # the whole skill tree waits for it
            self.multiworld.early_items[self.player][DARK_MATTER_ITEM] = 1

    @property
    def checks_per_node(self) -> int:
        return self.options.checks_per_node.value

    def limits_matter(self) -> bool:
        return bool(self.options.shop_checks) or self.options.goal == "everything"

    def classify(self, name: str) -> ItemClassification:
        if name in FILLER:
            return ItemClassification.filler
        if name in POWER_WEIGHTS or name in SHOP_POWER or name == DARK_MATTER_ITEM:
            return ItemClassification.progression
        if name in ITEM_POWER:      # the first few of each kind, see create_items
            return ItemClassification.progression if self.options.shop_checks else ItemClassification.filler
        if name == "Cursor Area Limit" and (self.options.upgrade_checks or self.limits_matter()):
            return ItemClassification.progression
        if name.endswith("Limit"):
            return ItemClassification.progression if self.limits_matter() else ItemClassification.useful
        if " on " in name:
            return ItemClassification.filler
        return ItemClassification.useful

    def create_item(self, name: str) -> IncredicerItem:
        return IncredicerItem(name, self.classify(name), self.item_name_to_id[name], self.player)

    def get_filler_item_name(self) -> str:
        return self.random.choices(FILLER, (4, 4, 1, 1))[0]

    def create_items(self) -> None:
        pool: list[Item] = []
        for name, info in ITEMS.items():
            if self.options.progressive_dice and name in DICE_SHOPS:
                name = PROGRESSIVE_DICE
            pool += [self.create_item(name) for _ in range(info.copies(self.checks_per_node))]
        if self.options.upgrade_checks:
            pool += [self.create_item(name) for name, count in UPGRADE_ITEMS.items() for _ in range(count)]
        if self.options.shop_checks:
            pool.append(self.create_item(DARK_MATTER_ITEM))
            for name, count in SHOP_ITEMS.items():
                key = KEY_HANDS if name == HAND_ITEM else KEY_DICE
                pool += [self.create_item(name) for _ in range(key)]
                pool += [IncredicerItem(name, ItemClassification.filler, self.item_name_to_id[name], self.player)
                         for _ in range(count - key)]
        open_locations = len(self.multiworld.get_unfilled_locations(self.player))
        pool += [self.create_filler() for _ in range(open_locations - len(pool))]
        self.multiworld.itempool += pool

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        self.multiworld.regions.append(menu)
        names: list[str] = [DARK_MATTER_LOCATION]
        names += [node_location(index, level) for index, node in enumerate(NODES)
                  for level in range(1, min(self.checks_per_node, node.max_level) + 1)]
        if self.options.upgrade_checks:
            names += [loc.name for loc in UPGRADE_LOCATIONS]
        if self.options.shop_checks:
            names += [loc.name for loc in SHOP_LOCATIONS]
        menu.add_locations({name: self.location_name_to_id[name] for name in names}, IncredicerLocation)
        if not self.options.shop_checks:    # the shop works normally, and there may be nothing else to check before it
            self.get_location(DARK_MATTER_LOCATION).place_locked_item(self.create_item(DARK_MATTER_ITEM))
        goal = IncredicerLocation(self.player, "Goal", None, menu)
        goal.place_locked_item(IncredicerItem("Victory", ItemClassification.progression, None, self.player))
        menu.locations.append(goal)

    # ---- logic ----
    def power_of(self, item: Item) -> int:
        return item_power(item.name, self.checks_per_node, bool(self.options.shop_checks))

    def collect(self, state: CollectionState, item: Item) -> bool:
        changed = super().collect(state, item)
        if changed:
            state.prog_items[self.player]["Power"] += self.power_of(item)
        return changed

    def remove(self, state: CollectionState, item: Item) -> bool:
        changed = super().remove(state, item)
        if changed:
            state.prog_items[self.player]["Power"] -= self.power_of(item)
        return changed

    def has_power(self, state: CollectionState, points: int) -> bool:
        # Uneven splits round down, so allow for the lost fractions.
        return state.prog_items[self.player]["Power"] >= points * POWER_SCALE - POWER_SCALE // 2

    def has_tree(self, state: CollectionState, points: int, die: int = 0) -> bool:
        """A branch counts as reachable once the shop sells the die before it. That way the next shop is never hidden
        somewhere far out in the tree."""
        return (state.has(DARK_MATTER_ITEM, self.player) and self.has_power(state, points)
                and self.has_die(state, die - 1)
                and all(state.has_all(items, self.player) for first, items in BRANCH_KEYS.items() if die >= first))

    def has_die(self, state: CollectionState, die: int) -> bool:
        if die <= 0:
            return True
        if self.options.progressive_dice:
            return state.has(PROGRESSIVE_DICE, self.player, die)
        return state.has(DICE_SHOPS[die], self.player)

    def has_levels(self, state: CollectionState, item: str, levels: int) -> bool:
        return ITEMS[item].level_for(state.count(item, self.player), self.checks_per_node) >= levels

    def shop_requirements(self, loc: ShopLocation) -> tuple[int, int, str | None, int, str | None]:
        """(power, die, needed item, needed level, second needed item)"""
        if loc.kind == "dice":
            extra = max(0, loc.amount - 50)
            return (min(24, DICE_SHOP_POWER[loc.die] + loc.amount // 20), loc.die,
                    f"{DICE[loc.die]} Dice Max Limit" if extra else None, ceil(extra / 5), None)
        if loc.kind == "hand":
            extra = max(0, loc.amount - 50)
            return (min(24, 3 + loc.amount // 10), 0, "Helper Hand Limit" if extra else None, ceil(extra / 5),
                    "Helper Hand Shop")
        if loc.kind == "upgrade":
            return min(25, DICE_SHOP_POWER[loc.die] + loc.amount // 2), loc.die, None, 0, None
        extra = max(0, loc.amount - 10)
        return (min(24, 1 + loc.amount // 3), 0, "Cursor Area Limit" if extra else None, ceil(extra / 5),
                "Cursor Area")

    def set_shop_rule(self, loc: ShopLocation) -> None:
        power, die, item, levels, base_item = self.shop_requirements(loc)

        def rule(state: CollectionState) -> bool:
            return (self.has_power(state, power) and self.has_die(state, die)
                    and (item is None or self.has_levels(state, item, levels))
                    and (base_item is None or state.has(base_item, self.player)))
        self.get_location(loc.name).access_rule = rule

    def set_rules(self) -> None:
        percent = self.options.skill_cost_percent.value / 100
        # A node needs its whole chain of parents bought first, so the most expensive one decides.
        chain_cost: dict[int, float] = {}

        def cost_to_open(index: int) -> float:
            if index < 0:
                return 0
            if index not in chain_cost:
                node = NODES[index]
                chain_cost[index] = max(node.cost, cost_to_open(node.parent), *(
                    cost_to_open(i) for i in extra_parents(index)))
            return chain_cost[index]

        def extra_parents(index: int) -> list[int]:
            """The game hides the limit nodes until the matching unlock node is bought."""
            node = NODES[index]
            if node.effect == 0x06 and node.die == 7:
                return [NODE_NAMES.index("Helper Hand: Unlock")]
            if node.effect == 0x06 and node.die == 8:
                return [NODE_NAMES.index("Cursor Area: Unlock")]
            return [-1]

        hardest = 0
        for index, node in enumerate(NODES):
            for level in range(1, min(self.checks_per_node, node.max_level) + 1):
                power = power_for_cost(max(cost_to_open(index), node_cost(index, level)) * percent)
                hardest = max(hardest, power)
                self.get_location(node_location(index, level)).access_rule = \
                    lambda state, power=power, die=branch(index): self.has_tree(state, power, die)
        if self.options.upgrade_checks:
            for loc in UPGRADE_LOCATIONS:
                self.set_shop_rule(loc)
        if self.options.shop_checks:
            for loc in SHOP_LOCATIONS:
                self.set_shop_rule(loc)

        # Hovering over a node shows the item of its next level, and nothing in the shop shows its item. So the first level
        # of a node is the only place where a key item can be spotted.
        first_levels = set(NODE_NAMES)
        for location in self.get_locations():
            if location.address is not None and location.name not in first_levels:
                location.item_rule = lambda item: item.game != GAME or item.name not in KEY_ITEMS

        goal = self.get_location("Goal")
        if self.options.goal == "diamond_dice":
            goal.access_rule = lambda state: self.has_die(state, 6) and self.has_power(state, DICE_SHOP_POWER[6])
        elif self.options.goal == "skill_tree":
            goal.access_rule = lambda state: self.has_tree(state, hardest, 6)
        else:
            limits = [name for name in ITEMS if name.endswith("Limit")]
            goal.access_rule = lambda state: (
                self.has_tree(state, 25) and all(self.has_die(state, die) for die in range(1, 7))
                and state.has_all(("Helper Hand Shop", "Cursor Area"), self.player)
                and all(self.has_levels(state, name, ITEMS[name].levels) for name in limits))
        self.multiworld.completion_condition[self.player] = lambda state: state.has("Victory", self.player)

    def fill_slot_data(self) -> dict[str, Any]:
        return {
            "version": 4,
            "seed_id": f"{self.random.getrandbits(64):016x}",
            **self.options.as_dict("goal", "skill_tree_goal_percent", "checks_per_node", "upgrade_checks",
                                   "shop_checks", "progressive_dice", "skill_cost_percent", "money_multiplier"),
        }
