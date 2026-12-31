# Incredicer

## What does randomization do to this game?

Whatever you buy no longer gives you anything by itself. It sends a check instead, and what it would have given you is
shuffled into the multiworld:

* **Skill nodes** hold random items. Hover over a node to see which item it holds and who it belongs to.
* **Dice and helper hands** you buy in the shop are checks. The dice and hands themselves are items, and land on your
  table when you receive them.
* **Upgrades** in the upgrade tab work the same way.
* **Unlocking dark matter** is a check too. You cannot collect dark matter, and so cannot use the skill tree, until you
  receive `Dark Matter Unlock`. The generator tries to place it among the first checks.

You start with one Just Die. Dice you receive always work, even if the shop does not sell that kind yet.

"Dice Shop" and "Helper Hand Shop" items let you buy (and so check) more in the shop. The cursor area and idle mode
also have to be received. Buying the matching skill node still opens the rest of its branch.

All items together add up to exactly the full game, no matter how many checks per node you choose.

## What are the checks?

* Every skill node (272), or several levels of each node if you raise Checks Per Node (up to 1373)
* Unlocking dark matter
* Every die and helper hand you buy (899), unless Shop Checks is off
* Every purchase in the upgrade tab (140), unless Upgrade Checks is off

## What is the goal?

One of: buy your first diamond die, buy a chosen part of the skill tree, or buy absolutely everything.

## How do I find the shops, the cursor area and idle mode?

In your own world, these items are only ever on the **first level of a skill node**, so you can find them by hovering over
nodes. Nodes that hold one are drawn in blue instead of green or red: bright blue if you can afford them, dark blue if you
cannot.

* The first dice shop is in the Just or Bronze branch, the second one in Silver or before, and so on.
* The helper hand shop and the cursor area are in the Silver branch or before.
* Idle mode is in the Gold branch or before.

In a multiworld they can also be in another player's game.

## What do the node colors mean?

* **Green / red:** you can / cannot afford it
* **Bright / dark blue:** the next purchase opens a shop, the cursor area or idle mode
* **Bright / darker purple:** someone has a hint for an item in this node. If it is not the next purchase, the text says
  at which level it is.
* **Gold:** nothing left to buy

## What does logic expect?

Nothing in an incremental game is truly out of reach, so logic only protects you from a miserable grind. The first few
dice and helper hands, dark matter, roll speed, the cursor area and idle mode make expensive checks count as reachable.
You can always buy things earlier than logic expects.
