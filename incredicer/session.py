"""Keeps one running game and one Archipelago slot in agreement. Knows nothing about networking or windows."""
import logging
from collections import Counter
from collections.abc import Callable
from math import ceil

from .data import (AREA_ITEM, DARK_MATTER_ITEM, DARK_MATTER_LOCATION_ID, DIE_ITEMS, FILLER, HAND_ITEM, INCOME_ITEMS,
                   ITEM_IDS, SHOP_LOCATIONS, UPGRADE_LOCATIONS, levels_from_received, node_location_id)
from .game import COLOR_HINTED, COLOR_PLAIN, COLOR_SHOP, Game, Memory, Notes, Snapshot
from .nodes import NODES

logger = logging.getLogger("Client")
ITEM_NAMES = {item_id: name for name, item_id in ITEM_IDS.items()}
# seconds of your best income, and the least it can be worth
FILLER_VALUES = {"Money Pouch": (60, 100), "Money Vault": (300, 1000),
                 "Dark Matter Vial": (60, 50), "Dark Matter Canister": (300, 300)}
AVERAGE_WEIGHT = 0.01       # of each quarter-second sample, so roughly the last 25 seconds


class Session:
    def __init__(self, memory: Memory, slot_data: dict, describe: Callable[[int], tuple[str, bool]],
                 hinted: Callable[[], set[int]] = set) -> None:
        self.game = Game(memory)
        self.slot_data = slot_data
        self.describe = describe      # location -> what it holds, and whether that opens a shop
        self.hinted = hinted          # locations with an open hint
        self.seed_id: str = slot_data["seed_id"]
        self.per_node: int = slot_data["checks_per_node"]
        self.shop_checks = bool(slot_data["shop_checks"])
        self.upgrade_checks = bool(slot_data["upgrade_checks"])
        self.game.patch(self.shop_checks)
        self.game.set_costs(self.game.snapshot().node_levels, self.per_node, slot_data["skill_cost_percent"])
        self.checked: set[int] = set()
        self.goal_reached = False
        self.money_average = self.matter_average = 0.0

    def tick(self, received: list[int]) -> Snapshot:
        """`received` is every item id the server has sent, in order."""
        snapshot = self.game.snapshot()
        names = [ITEM_NAMES[item] for item in received if item in ITEM_NAMES]
        counts = Counter(names)
        levels = levels_from_received(counts, self.per_node)
        upgrades, area = snapshot.upgrades, snapshot.area_upgrades
        if self.upgrade_checks:
            upgrades = tuple(min(10, counts[name]) for name in INCOME_ITEMS)
            area = min(70, counts[AREA_ITEM])
        self.game.apply(levels, upgrades, area, self.slot_data["money_multiplier"])
        if self.shop_checks:
            self.game.grant([counts[name] + (die == 0) for die, name in enumerate(DIE_ITEMS)], counts[HAND_ITEM])
            self.game.set_dark_matter(counts[DARK_MATTER_ITEM] > 0, snapshot.matter_bought)
            self.game.hide_vanilla_ending()
        self._hand_out_filler([name for name in names if name in FILLER], snapshot)
        self.checked = self._find_checked(snapshot)
        self._update_nodes(snapshot)
        if self._is_goal(snapshot, levels) and not self.goal_reached:
            self.goal_reached = True
            self.game.show_ending()
        return snapshot

    def _hand_out_filler(self, filler: list[str], snapshot: Snapshot) -> None:
        notes = self.game.read_notes()
        if notes is None:       # the player used "reset save" in the game's settings
            notes = Notes(self.seed_id)
        before = notes.pack()
        # best running average rather than best second, so one lucky roll does not decide what filler is worth
        self.money_average += (snapshot.money_rate - self.money_average) * AVERAGE_WEIGHT
        self.matter_average += (snapshot.matter_rate - self.matter_average) * AVERAGE_WEIGHT
        notes.money_rate = max(notes.money_rate, self.money_average)
        notes.dark_matter_rate = max(notes.dark_matter_rate, self.matter_average)
        money = matter = 0
        for name in filler[notes.filler_done:]:
            seconds, least = FILLER_VALUES[name]
            if name.startswith("Money"):
                money += max(least, int(notes.money_rate * seconds))
            else:
                matter += max(least, int(notes.dark_matter_rate * seconds))
        notes.filler_done = max(notes.filler_done, len(filler))
        if money or matter:
            self.game.add(money, matter)
            logger.info("Received %s.", " and ".join(
                text for text in (f"${money:,}" * bool(money), f"{matter:,} dark matter" * bool(matter)) if text))
        if notes.pack() != before:
            self.game.write_notes(notes)

    def _find_checked(self, snapshot: Snapshot) -> set[int]:
        found = {node_location_id(index, level) for index, bought in enumerate(snapshot.node_levels)
                 for level in range(1, min(bought, self.per_node, NODES[index].max_level) + 1)}
        if snapshot.matter_bought:
            found.add(DARK_MATTER_LOCATION_ID)
        progress = {"dice": snapshot.dice_bought, "hand": (snapshot.hands_bought,), "upgrade": snapshot.upgrades,
                    "cursor": (snapshot.area_upgrades,)}
        found |= {loc.id for loc in SHOP_LOCATIONS + UPGRADE_LOCATIONS if progress[loc.kind][loc.die] >= loc.amount}
        return found

    def _update_nodes(self, snapshot: Snapshot) -> None:
        hinted = self.hinted()
        for index, bought in enumerate(snapshot.node_levels):
            last = min(self.per_node, NODES[index].max_level)
            level = min(bought + 1, last)
            text, opens_shop = self.describe(node_location_id(index, level))
            color = COLOR_PLAIN
            if bought >= last:
                text = text and f"found {text}"
            else:
                color = COLOR_SHOP if opens_shop else COLOR_PLAIN
                hints = [lv for lv in range(level, last + 1) if node_location_id(index, lv) in hinted]
                if hints:
                    color = COLOR_HINTED
                    text += f" - hinted at level {hints[0]}: {self.describe(node_location_id(index, hints[0]))[0]}" \
                        if hints[0] > level else " - hinted"
            self.game.set_node(index, text, color)

    def tree_progress(self, snapshot: Snapshot) -> tuple[int, int]:
        limits = [min(self.per_node, node.max_level) for node in NODES]
        return sum(min(a, b) for a, b in zip(snapshot.node_levels, limits)), sum(limits)

    def _is_goal(self, snapshot: Snapshot, levels: dict[str, int]) -> bool:
        goal = self.slot_data["goal"]
        if goal == 0:
            return bool(levels["Diamond Dice Shop"]) and snapshot.dice_bought[6] >= 1
        bought, total = self.tree_progress(snapshot)
        if goal == 1:
            return bought >= ceil(total * self.slot_data["skill_tree_goal_percent"] / 100)
        return (bought >= total and all(count >= 100 for count in snapshot.dice_bought) and snapshot.hands_bought >= 200
                and all(level >= 10 for level in snapshot.upgrades) and snapshot.area_upgrades >= 70)
