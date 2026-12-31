from collections import Counter

from test.bases import WorldTestBase

from .. import effects
from ..data import FILLER, ITEMS, levels_from_received
from ..game import _tooltip_stub, Notes, new_save, MARKER, SAVE_SIZE


class IncredicerTestBase(WorldTestBase):
    game = "Incredicer"


class TestDefault(IncredicerTestBase):
    def test_pool_matches_locations(self) -> None:
        self.assertEqual(len(self.multiworld.get_locations(self.player)) - 1, len(self.multiworld.itempool))

    def test_shop_pool_is_complete(self) -> None:
        names = Counter(item.name for item in self.multiworld.itempool)
        self.assertEqual((names["Just Die"], names["Diamond Die"], names["Extra Helper Hand"]), (99, 100, 200))
        self.assertEqual(sum(names[name] for name in FILLER), 0)

    def test_early_game_is_open(self) -> None:
        self.assertGreater(len(self.multiworld.get_reachable_locations(self.multiworld.state, self.player)), 15)

    def test_shops_are_visible(self) -> None:
        for name in ("Progressive Dice Shop", "Helper Hand Shop", "Cursor Area", "Idle Mode"):
            item = self.world.create_item(name)
            self.assertTrue(self.world.get_location("Bronze Dice: Income").item_rule(item), name)
            self.assertFalse(self.world.get_location("Shop: Just Dice 2").item_rule(item), name)

    def test_later_branches_wait_for_key_items(self) -> None:
        self.collect_all_but(["Cursor Area"])
        self.assertTrue(self.can_reach_location("Silver Dice: Income"))
        self.assertFalse(self.can_reach_location("Gold Dice: Income"))
        self.collect_by_name("Cursor Area")
        self.assertTrue(self.can_reach_location("Diamond Dice: Income"))

    def test_power_is_removed_again(self) -> None:
        item = self.world.create_item("Bronze Die")
        self.multiworld.state.collect(item, True)
        self.multiworld.state.remove(item)
        self.assertEqual(self.multiworld.state.prog_items[self.player]["Power"], 0)


class TestEverything(IncredicerTestBase):
    options = {"goal": "everything", "checks_per_node": 25, "progressive_dice": False}


class TestMiddle(IncredicerTestBase):
    options = {"checks_per_node": 7, "shop_checks": False}


class TestShort(IncredicerTestBase):
    options = {"goal": "diamond_dice", "upgrade_checks": False, "shop_checks": False, "skill_cost_percent": 200}


class TestEffects(IncredicerTestBase):
    auto_construct = False

    def test_all_copies_give_the_full_effect(self) -> None:
        full = {name: info.levels for name, info in ITEMS.items()}
        for per_node in range(1, 26):
            received = Counter({name: info.copies(per_node) for name, info in ITEMS.items()})
            self.assertEqual(levels_from_received(received, per_node), full)

    def test_every_copy_does_something(self) -> None:
        for per_node in range(1, 26):
            for info in ITEMS.values():
                values = [info.level_for(count, per_node) for count in range(info.copies(per_node) + 1)]
                self.assertEqual(len(set(values)), len(values), info.name)

    def test_blocks_have_the_right_size(self) -> None:
        for _, data in effects.stat_writes(levels_from_received(Counter(), 1), (0,) * 7, 0, 1):
            self.assertIn(len(data), (effects.DIE_BLOCK_SIZE, 16, 12, 4))

    def test_save_is_marked(self) -> None:
        save = new_save("0123456789abcdef")
        self.assertEqual(len(save), SAVE_SIZE)
        self.assertEqual(Notes.unpack(save[MARKER:MARKER + 48][:len(Notes("").pack())]).seed_id, "0123456789abcdef")


class FakeMemory:
    """Just enough of a game process: a flat block of memory that remembers where it was written to."""
    base = 0
    STATE, SAVE = 0x100000, 0x600000

    def __init__(self) -> None:
        self.data = bytearray(0x700000)
        self.written: list[int] = []
        self.data[0xCA278:0xCA280] = self.STATE.to_bytes(8, "little")
        self.data[0xCA280:0xCA288] = self.SAVE.to_bytes(8, "little")

    def read(self, address: int, size: int) -> bytes:
        return bytes(self.data[address:address + size])

    def write(self, address: int, data: bytes) -> None:
        self.written.append(address)
        self.data[address:address + len(data)] = data

    write_code = write


class TestAddresses(IncredicerTestBase):
    auto_construct = False

    def test_no_name_is_used_twice(self) -> None:
        import ast
        import inspect
        from .. import data, effects as effects_module, game, session
        for module in (data, effects_module, game, session):
            names = Counter(target.id for node in ast.parse(inspect.getsource(module)).body
                            if isinstance(node, (ast.Assign, ast.AnnAssign))
                            for top in (node.targets if isinstance(node, ast.Assign) else [node.target])
                            for target in ast.walk(top)
                            if isinstance(target, ast.Name) and isinstance(target.ctx, ast.Store)
                            and target.id.isupper())
            self.assertEqual([name for name, count in names.items() if count > 1], [], module.__name__)

    def test_shop_is_read_and_written_in_the_right_place(self) -> None:
        from ..game import Game
        memory = FakeMemory()
        for entry in range(8):
            memory.write(memory.STATE + 0x3AED1C + entry * 32, bytes([entry + 1, 0, 0, 0]))
            memory.write(memory.STATE + 0x3AEE1C + entry * 32, bytes([entry + 11, 0, 0, 0]))
        game = Game(memory)
        snapshot = game.snapshot()
        self.assertEqual((*snapshot.dice_bought, snapshot.hands_bought), tuple(range(1, 9)))
        self.assertEqual((*snapshot.upgrades, snapshot.area_upgrades), tuple(range(11, 19)))
        memory.written.clear()
        game.apply(levels_from_received(Counter(), 1), (0,) * 7, 0, 1)
        self.assertEqual(memory.read(memory.STATE + 0x3AED20, 4), (50).to_bytes(4, "little"))
        shop_and_tree = range(memory.STATE + 0x3AED08, memory.STATE + 0x3B5084)
        self.assertEqual([hex(a) for a in memory.written if a < memory.SAVE and a not in shop_and_tree], [])
