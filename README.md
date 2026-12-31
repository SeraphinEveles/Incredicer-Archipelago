# Incredicer - Archipelago world

An [Archipelago](https://archipelago.gg) multiworld implementation for **Incredicer** (Steam, Windows), a short incremental
game about rolling dice. The client starts the game and changes it in memory while it runs, so no game files are edited and
nothing is installed into the game. Every slot gets its own save, and your normal save is not touched.

**Version 1.1.** Please report any problems as issues.
Tested with Archipelago 0.6.8 and version 1.0.4 of the game from Steam.

## What is randomized

Whatever you buy sends a check instead of giving you anything. What it would have given you is in the item pool.

**Checks** (1312 with the default options)

- **Skill nodes:** 272, or up to 1373 if you count more levels of each node.
- **Dice and helper hands** bought in the shop: 899.
- **Upgrade tab:** 140.
- **Unlocking dark matter.**

**Items**

- **Every skill in the tree.** All copies together add up to the full effect, however many checks per node you choose.
- **Dice and helper hands.** They land on your table when you receive them, and work even if the shop doesn't sell them yet.
- **Income upgrades and area increases.**
- **Progressive Dice Shop** (6) and **Helper Hand Shop:** let you buy, and so check, more in the shop.
- **Dark Matter Unlock, Cursor Area and Idle Mode.** Without dark matter the skill tree is out of reach, so that item is
  placed early.

**Goals:** buy your first diamond die, buy a chosen part of the skill tree, or buy everything.

## In the skill tree

Hover over a node to see which item it holds and who it is for. The colors tell you more:

| Color | Meaning |
|---|---|
| Green / red | You can / cannot afford it |
| Bright / dark blue | It opens a shop, the cursor area or idle mode, and you can / cannot afford it |
| Bright / darker purple | Someone has a hint for an item in it, and you can / cannot afford it |
| Gold | Nothing left to buy |

In your own world, the items behind blue nodes are only ever on the first level of a skill node, so you can always spot them.
They are also never far ahead of where you are in the tree.

## Options

| Option | What it does | Default |
|---|---|---|
| `goal` | First diamond die, skill tree, or everything | Skill tree |
| `skill_tree_goal_percent` | How much of the tree the skill tree goal needs, 50 to 100 | 100 |
| `checks_per_node` | Levels of each node that are checks, 1 to 25 | 1 |
| `upgrade_checks` | Upgrade tab purchases are checks | On |
| `shop_checks` | Dice, helper hands and dark matter are checks and items | On |
| `progressive_dice` | Dice go on sale in order | On |
| `skill_cost_percent` | Price of skill nodes, 10 to 200 percent of normal | 100 |
| `money_multiplier` | Multiplies money from dice, 1 to 10 | 1 |

The YAML is in `examples/Incredicer.yaml`, and a player guide is in `incredicer/docs/`.

## Requirements

- Archipelago 0.6.4 or newer.
- Incredicer 1.0.4 from Steam, on Windows. The client checks the game's code and stops if it isn't the version it knows.

This project contains no game files.

## Install

1. Download `incredicer.apworld` from the Releases page, or build it (see below). Put it in the `custom_worlds` folder of
   your Archipelago install, or double-click it to install it. Then restart the Launcher.
2. Copy `examples/Incredicer.yaml` to your `Players` folder and edit it.
3. Generate a game as usual.

Don't update the apworld in the middle of a multiworld. Finish it on the version it was generated with.

## Play

1. Open the Archipelago Launcher, start **Incredicer Client**, and connect to the server.
2. The client finds the game in your Steam library and starts it. Always start the game this way, not from Steam: a game
   started from Steam uses your normal save, and the client leaves it alone.
3. Keep the client open while you play.

Client commands: `/play` starts the game again after you close it, and `/progress` shows how much of the tree you have.

The saves are in the `Incredicer` folder of your Archipelago folder. Steam achievements are not earned in these games.

If the client can't find the game, set `game_exe` under `incredicer_options` in `host.yaml`. If it can't attach to the game,
your antivirus may be blocking it, because it changes the memory of another program.

## Build the .apworld

Put the `incredicer` folder in the `worlds/` folder of an Archipelago source install and use the Launcher's "Build APWorlds"
tool.

How it all works, with every address used, is in [TECHNICAL_REFERENCE.md](TECHNICAL_REFERENCE.md). The assembly source of
the code added to the running game is in `tools/build_stubs.py`.

## Changelog

See the `changelog/` folder.

## AI disclosure

This project was made with the help of AI. The Claude AI assistant by Anthropic helped analyze the game and write the world,
the client, the documentation and the changelogs. The work was directed, tested in the game and approved by the project
owner. Not every option has been tested on every setup, so please report problems as issues.

## License

The code and documentation in this repository are released under the [MIT License](LICENSE). The license covers only the work
in this repository. It does not cover the game or anything from it, and none of that is included: Incredicer belongs to pochi.

## Notes

This is a fan project. It is not made by, affiliated with or endorsed by pochi or the Archipelago project. Archipelago is
open source; see [archipelago.gg](https://archipelago.gg).
