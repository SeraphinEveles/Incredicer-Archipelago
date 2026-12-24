# Technical reference

What is known about how Incredicer works, and how the client hooks into it. Everything here is for version 1.0.4 of the 64-bit
Windows version from Steam. Code and global addresses are offsets from the start of `Incredicer.exe`, which Windows loads at a
different place each time.

## The game

Incredicer is a small native program with its own engine. All of its state is in two blocks of memory that it allocates at
startup:

| Offset in the exe | Value |
|---|---|
| 0xCA278 | Pointer to the **state block** (0x3B9310 bytes) |
| 0xCA280 | Pointer to the **save block** (0x33E0 bytes), written to disk as it is |
| 0xCA298 | Pointer to the application data. The first field is the current time (double) |
| 0xCA560 | The game has been set up (byte) |

The memory comes from one 256 MB arena. The application data holds a pointer to it at +0x50: start, size and used size.

## Save file

The game looks for `save/game.save` in its working directory first, and only uses
`AppData/LocalLow/pochi/Incredicer` if there is none. The client starts the game in a folder of its own for each slot, with a
link to the game's `data` folder and an empty save. Because Steam doesn't start the game, its Steam features stay off.

| Offset | Value |
|---|---|
| 0x0100 | The client's notes: `APINCRED`, seed ID (16 characters), filler items handed out, best money and dark matter per second |
| 0x1774 | Save version (1) |
| 0x1778 | Size of the save, 0x33E0 (8 bytes). The game refuses saves where it is wrong |
| 0x1781 | Kind of each die on the table (2000 bytes) |
| 0x1F58 / 0x1F60 | Money / dark matter |
| 0x1F68 / 0x1F6C | Dice / helper hands on the table |
| 0x1F70 | Shop: bought and maximum, for 7 dice and helper hands |
| 0x1FB0 | Upgrade levels, 8 bytes apart |
| 0x1FE8 | Area increase: bought and maximum |
| 0x1FF0 / 0x1FF4 / 0x1FF8 | Purchases counted for the ending: tree (1373), shop (899), upgrades (140) |
| 0x1FFC | Dark matter unlocked (byte) |
| 0x2000 | Levels of the skill nodes |
| 0x2C50 | Stats per die, 7 blocks of 0xB4 bytes (see below) |
| 0x313C | General multiplier, general income, hand speed, hand recovery |
| 0x314C | Cursor area size: 32, plus 1.6 per area increase |
| 0x3150 | The ending has been shown (byte) |
| 0x3174 | Idle mode: speed, duration, recovery |

The first 0x1774 bytes are never used by the game, but are loaded and saved with the rest. That is why the client's notes are
there. A running game is only touched if the notes have the seed ID of the connected slot.

## State block

| Offset | Value |
|---|---|
| 0x000 | Money (8 bytes) |
| 0x108 / 0x110 | Dark matter / dark matter shown on screen (8 bytes each) |
| 0x244 | Position of the dark matter blob |
| 0x25C | Dice on the table |
| 0x21D74 | Kind of each die (bytes) |
| 0x23038 | Helper hands on the table |
| 0x2D3E8 / 0x2F32C | Dice / helper hands still flying in from the shop |
| 0x3AED08 | Shop entries: 7 dice, then helper hands |
| 0x3AEE08 | Upgrade entries: 7 dice, then area increase |
| 0x3AF201 / 0x3AF204 | Show the ending / its timer |
| 0x3B0AD0 | Skill nodes: 463 slots, of which 272 are used |
| 0x3B5080 | Dark matter bought (byte) |
| 0x3B5081 | Unused by the game. The client keeps "dark matter received" here |
| 0x3B5088 / 0x3B508C | The dark matter blob is flying / since when |
| 0x3B5188 / 0x3B5198 | Money / dark matter earned in the last second |

**Shop entry** (0x20 bytes): base price (8), price (8), price growth (float), bought, maximum.

**Skill node** (0x28 bytes):

| Offset | Value |
|---|---|
| +0x00 | Pointer to the parent node |
| +0x08 | Position |
| +0x10 / +0x14 | Base price / price of the next level |
| +0x18 | Price growth (float) |
| +0x1C / +0x20 | Level / maximum level |
| +0x24 | Node number |

A node is shown once its parent has been bought. `incredicer/nodes.py` lists every node with its effect number, price, growth,
maximum and parent.

## Stats per die

Offsets within a block. The effects and their sizes are in `incredicer/effects.py`.

| Offset | Value |
|---|---|
| +0x00 to +0x10 | Income, multiplier, roll time, dark matter, luck |
| +0x14 / +0x2C | Income / multiplier for each face (6 each) |
| +0x44 to +0x54 | Chances: double income, random roll, roll again, collide roll, collide reroll |
| +0x58 to +0x64 | Projectile: on, chance, pierce chance, count |
| +0x68 to +0x7C | Same combo: on, growth, base, time, auto roll chance, repeat chance |
| +0x80 to +0x88 | Wave: on, chance, size |
| +0x8C to +0x98 | Area projectile: on, chance, size, distance |
| +0x9C to +0xB0 | Rising combo, laid out like the same combo |

One roll gives 1 dark matter plus the die's dark matter level, whatever the kind of die.

The client always writes finished values, worked out from everything received so far. It never adds to a stat, so nothing can be
counted twice.

## Patches

All patches are made in memory, after comparing the code with what is expected. If anything differs, nothing is changed.

| Offset | Change |
|---|---|
| 0x69256, 0x6A016 | Buying a node skips its effect |
| 0x690D0, 0x69E88 | The tooltip text comes from the client's list |
| 0x68D71, 0x69B31 | Node color: blue or purple for marked nodes |
| 0x68F31, 0x69CF1 | No dark film over marked nodes |
| 30 places, `UNLOCK_READS` | Dice shops, hand shop, cursor area and idle mode ask the client, not the node |

With `shop_checks` on:

| Offset | Change |
|---|---|
| 0x63274 to 0x633BA (7 calls), 0x6322E | Buying dice and hands goes to the routine for buying upgrades, which takes the money and counts, but adds nothing to the table |
| 0x60C0E | Once per frame, received dice and hands are added by the game's own routines (0x548E0, 0x54BD0) |
| 7 places, `MATTER_READS` | Dark matter is collected and shown once it is received, not once it is bought |
| 0x635BE | Buying dark matter doesn't start the blob's flight |

- **The unlock flags** are kept in the base price of the matching nodes, which the game doesn't need after startup.
- **Added code** is in the unused space at the end of the code section: 0xAA700 (tooltip), 0xAA800 (delivery), 0xAA900
  (color) and 0xAAA00 (film). `tools/build_stubs.py` has the assembly source of the last three. The tooltip code is written out
  in `game.py`.
- **Added data** is at the very end of the arena: a slot of 512 bytes for each node (text, and its color in the last 2 bytes),
  then the delivery mailbox.
- **Delivery mailbox:** 8 counters (7 dice, then hands), a free shop entry at +0x20, and where each kind flies in from at +0x40.
  The client only fills it when it is empty, with the difference between what was received and what is on the table.
